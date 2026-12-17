"""Small same-origin Coze application with a requests streaming transport."""
from contextlib import closing
import hashlib
import base64
import hmac
import json
import os
import re
import secrets
import socket
import sqlite3
import time
import threading
import requests
from datetime import datetime, timezone, timedelta
from http.cookies import SimpleCookie
from http.client import HTTPException
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.parse import urlsplit
from urllib.request import Request, urlopen

ROOT = Path(__file__).resolve().parent


class AppError(Exception):
    def __init__(self, message, status=502):
        super().__init__(message)
        self.status = status


def load_config():
    path = ROOT / '.env'
    if path.exists():
        for line in path.read_text(encoding='utf-8-sig').splitlines():
            if '=' in line and not line.lstrip().startswith('#'):
                key, value = line.split('=', 1)
                os.environ.setdefault(key.strip(), value.strip())
    return os.environ


def sign_value(value, secret):
    return value + '.' + hmac.new(secret.encode(), value.encode(), hashlib.sha256).hexdigest()


def verify_value(token, secret, max_length=256):
    if not isinstance(token, str) or '.' not in token or len(token) > max_length:
        return None
    value, _ = token.rsplit('.', 1)
    return value if hmac.compare_digest(token, sign_value(value, secret)) else None


def conversation_name(visitor, conversation):
    return 'web_' + hashlib.sha256((visitor + ':' + conversation).encode()).hexdigest()[:40]


def valid_visitor(value):
    return isinstance(value, str) and re.fullmatch(r'[a-f0-9]{48}', value) is not None


def csrf_token(visitor, secret):
    return hmac.new(secret.encode(), ('csrf:' + visitor).encode(), hashlib.sha256).hexdigest()


def make_resume(interrupt, visitor, conversation, secret):
    value = {'visitor':visitor,'conversation':conversation,'event_id':interrupt['event_id'],'type':interrupt['type'],'expires':time.time()+3600}
    encoded = base64.urlsafe_b64encode(json.dumps(value).encode()).decode()
    return sign_value(encoded, 'resume:' + secret)


def read_resume(token, visitor, conversation, secret):
    encoded = verify_value(token, 'resume:' + secret, 4096)
    try:
        value = json.loads(base64.urlsafe_b64decode(encoded))
        if value['visitor'] != visitor or value['conversation'] != conversation or value['expires'] < time.time() or value['type'] != 2: raise ValueError()
        return value
    except (TypeError, ValueError, KeyError):
        raise AppError('这段追问已过期或不可用，请新建对话重新咨询。', 400)


def parse_result(result):
    if not isinstance(result, dict) or result.get('code') != 0:
        raise AppError('入职小伴暂时没有完成回答，请稍后重试。')
    data = result.get('data')
    for _ in range(5):
        if isinstance(data, str):
            try:
                data = json.loads(data)
            except (ValueError, TypeError):
                raise AppError('回答格式暂时无法识别，请稍后重试。')
        elif isinstance(data, dict) and isinstance(data.get('answer'), str) and data['answer'].strip():
            return {'answer': data['answer'].strip()}
        elif isinstance(data, dict) and 'output' in data:
            data = data['output']
        else:
            break
    raise AppError('工作流没有返回有效回答，请稍后重试。')


def date_key():
    return datetime.now(timezone(timedelta(hours=8))).strftime('%Y-%m-%d')


def parse_stream(response, deadline=None):
    """Only return complete output after Done; never show preliminary status as answer."""
    deadline = time.monotonic() + 120 if deadline is None else deadline
    expected_id, total = 0, 0
    event, event_id, lines, nodes = '', None, [], {}
    while True:
        if time.monotonic() >= deadline: raise TimeoutError()
        raw = response.readline(65537)
        total += len(raw)
        if len(raw) > 65536 or total > 1024 * 1024: raise AppError('回答内容过长，请缩小问题范围后重试。')
        if not raw: break
        line = raw.decode('utf-8').rstrip('\r\n')
        if line:
            if line.startswith('event:'): event = line[6:].strip()
            elif line.startswith('id:'): event_id = int(line[3:].strip())
            elif line.startswith('data:'): lines.append(line[5:].lstrip())
            continue
        if not event: continue
        if event == 'PING':
            event, event_id, lines = '', None, []
            continue
        if event_id != expected_id: raise AppError('回答传输不完整，请稍后重试。')
        expected_id += 1
        data = json.loads('\n'.join(lines) or '{}')
        if event == 'Error': raise AppError('工作流暂时无法完成回答，请稍后重试。')
        if event == 'Interrupt':
            interrupt = data.get('interrupt_data', {})
            if interrupt.get('type') != 2 or not isinstance(interrupt.get('event_id'), str):
                raise AppError('工作流需要暂不支持的交互，请新建对话。')
            question = json.loads(interrupt.get('data', '{}')).get('content')
            if not isinstance(question, str) or not question.strip(): raise AppError('工作流未返回有效追问。')
            if any(not n['finished'] for n in nodes.values()): raise AppError('追问传输不完整，请稍后重试。')
            return {'answer':question, 'interrupt':{'event_id':interrupt['event_id'],'type':2}}
        if event == 'Message':
            key = (data.get('node_id'), data.get('node_execute_uuid', ''))
            node = nodes.setdefault(key, {'content':'', 'seq':0, 'finished':False})
            if int(data.get('node_seq_id', -1)) != node['seq']: raise AppError('回答传输不完整，请稍后重试。')
            node['seq'] += 1
            node['content'] += data.get('content', '')
            node['finished'] = data.get('node_is_finish') is True
        if event == 'Done':
            answers = []
            for (node_id, _), node in nodes.items():
                if not node['finished']: raise AppError('回答传输不完整，请稍后重试。')
                allowed = os.environ.get('COZE_ANSWER_NODE_IDS', '').split(',')
                if node_id in allowed and node['content'].strip():
                    content = node['content'].strip()
                    if content.startswith(('{', '[')):
                        content = parse_result({'code': 0, 'data': content})['answer']
                    answers.append(content)
            if not answers: raise AppError('工作流没有返回有效回答，请稍后重试。')
            return {'answer': '\n\n'.join(answers)}
        event, event_id, lines = '', None, []
    raise AppError('回答连接提前结束，请稍后重试。')


def quota_error(code):
    messages = {1: '上一条消息还在处理中，请稍等片刻。', 2: '发送得有点快，请稍等几秒再试。', 3: '你今天的体验次数已用完，明天再来聊聊吧。', 4: '今天的演示额度已用完，明天再来体验吧。'}
    raise AppError(messages.get(code, '服务暂时繁忙，请稍后重试。'), 429)


class LocalLimiter:
    """SQLite transactions for development, never used for production."""
    def __init__(self, path, daily=20, global_daily=100, interval=8):
        self.path, self.daily, self.global_daily, self.interval = path, daily, global_daily, interval
        with closing(sqlite3.connect(path)) as db, db:
            db.execute('CREATE TABLE IF NOT EXISTS quotas (key TEXT PRIMARY KEY, count INTEGER, last REAL, owner TEXT, expires REAL)')

    def acquire(self, visitor):
        now, owner = time.time(), secrets.token_hex(12)
        day = date_key()
        with closing(sqlite3.connect(self.path, timeout=10)) as db, db:
            db.execute('BEGIN IMMEDIATE')
            rows = {}
            for key in [visitor, day + ':' + visitor, day + ':global']:
                rows[key] = db.execute('SELECT count,last,owner,expires FROM quotas WHERE key=?', (key,)).fetchone() or (0, 0, '', 0)
            lock, count, total = rows[visitor], rows[day + ':' + visitor][0], rows[day + ':global'][0]
            if lock[3] > now: quota_error(1)
            if now - lock[1] < self.interval: quota_error(2)
            if count >= self.daily: quota_error(3)
            if total >= self.global_daily: quota_error(4)
            db.execute('INSERT OR REPLACE INTO quotas VALUES(?,?,?,?,?)', (visitor, 0, now, owner, now + 180))
            for key, value in [(day + ':' + visitor, count + 1), (day + ':global', total + 1)]:
                db.execute('INSERT OR REPLACE INTO quotas VALUES(?,?,?,?,?)', (key, value, now, '', 0))
            db.execute('DELETE FROM quotas WHERE last < ?', (now - 172800,))
        return owner

    def release(self, visitor, owner):
        with closing(sqlite3.connect(self.path, timeout=10)) as db, db:
            db.execute('UPDATE quotas SET expires=0 WHERE key=? AND owner=?', (visitor, owner))


ACQUIRE_LUA = '''
if redis.call('EXISTS',KEYS[1]) == 1 then return 1 end
if redis.call('EXISTS',KEYS[2]) == 1 then return 2 end
if tonumber(redis.call('GET',KEYS[3]) or '0') >= tonumber(ARGV[2]) then return 3 end
if tonumber(redis.call('GET',KEYS[4]) or '0') >= tonumber(ARGV[3]) then return 4 end
redis.call('SET',KEYS[1],ARGV[1],'EX',180)
if tonumber(ARGV[4]) > 0 then redis.call('SET',KEYS[2],'1','EX',ARGV[4]) end
redis.call('INCR',KEYS[3]); redis.call('EXPIRE',KEYS[3],172800)
redis.call('INCR',KEYS[4]); redis.call('EXPIRE',KEYS[4],172800)
return 0
'''
RELEASE_LUA = "if redis.call('GET',KEYS[1]) == ARGV[1] then return redis.call('DEL',KEYS[1]) end return 0"


class RedisLimiter:
    def __init__(self, url, token, daily, global_daily, interval):
        if not url.startswith('https://'):
            raise RuntimeError('Redis REST URL must use HTTPS')
        self.url, self.token = url.rstrip('/'), token
        self.daily, self.global_daily, self.interval = daily, global_daily, interval

    def command(self, command):
        try:
            req = Request(self.url, data=json.dumps(command).encode(), headers={'Authorization': 'Bearer ' + self.token, 'Content-Type': 'application/json'})
            with urlopen(req, timeout=10) as response:
                data = json.load(response)
            if 'error' in data or 'result' not in data: raise ValueError()
            return data['result']
        except Exception:
            raise AppError('体验额度服务暂时不可用，请稍后重试。', 503)

    def acquire(self, visitor):
        owner = secrets.token_hex(12)
        prefix = 'onboarding:'
        day = date_key()
        keys = [prefix + 'lock:' + visitor, prefix + 'pace:' + visitor, prefix + day + ':' + visitor, prefix + day + ':global']
        code = self.command(['EVAL', ACQUIRE_LUA, '4', *keys, owner, str(self.daily), str(self.global_daily), str(self.interval)])
        if code != 0: quota_error(code)
        return owner

    def release(self, visitor, owner):
        self.command(['EVAL', RELEASE_LUA, '1', 'onboarding:lock:' + visitor, owner])


class App:
    def __init__(self):
        config = load_config()
        self.production = config.get('APP_ENV') == 'production'
        self.secret = config.get('SESSION_SECRET', '')
        self.token = config.get('COZE_API_TOKEN', '')
        self.workflow = config.get('WORKFLOW_ID', '')
        if not self.workflow or not config.get('COZE_ANSWER_NODE_IDS', '').strip():
            raise RuntimeError('请配置 WORKFLOW_ID 和 COZE_ANSWER_NODE_IDS。')
        if len(self.secret) < 32 or not self.token:
            raise RuntimeError('请配置 COZE_API_TOKEN 和至少 32 字符的 SESSION_SECRET。')
        args = dict(daily=int(config.get('VISITOR_DAILY_LIMIT', 20)), global_daily=int(config.get('GLOBAL_DAILY_LIMIT', 100)), interval=int(config.get('MIN_INTERVAL_SECONDS', 8)))
        if args['daily'] < 1 or args['global_daily'] < 1 or args['interval'] < 0:
            raise RuntimeError('限额配置必须为正数，间隔不得为负数。')
        redis_url, redis_token = config.get('UPSTASH_REDIS_REST_URL'), config.get('UPSTASH_REDIS_REST_TOKEN')
        if redis_url and redis_token:
            self.limiter = RedisLimiter(redis_url, redis_token, **args)
        elif self.production:
            raise RuntimeError('公开部署必须配置 Redis REST 共享限额。')
        else:
            self.limiter = LocalLimiter(ROOT / 'quota.sqlite3', **args)

    def run(self, visitor, conversation, message, resume=None):
        continuation = read_resume(resume, visitor, conversation, self.secret) if resume else None
        owner = self.limiter.acquire(visitor)
        deadline = time.monotonic() + 120
        try:
            params = {'user_id': 'visitor_' + visitor, 'CONVERSATION_NAME': conversation_name(visitor, conversation), 'USER_INPUT': message}
            payload = {'workflow_id': self.workflow, 'parameters': params}
            endpoint = 'stream_run'
            if continuation:
                endpoint = 'stream_resume'
                payload = {'workflow_id':self.workflow,'event_id':continuation['event_id'],'interrupt_type':continuation['type'],'resume_data':message}
            with requests.post('https://api.coze.cn/v1/workflow/' + endpoint, json=payload, headers={'Authorization': 'Bearer ' + self.token}, stream=True, timeout=(15,90)) as response:
                response.raise_for_status()
                # Wall-clock deadline also handles a peer that trickles bytes.
                upstream_socket = response.raw._fp.fp.raw._sock
                def stop_reading():
                    try: upstream_socket.shutdown(socket.SHUT_RDWR)
                    except OSError: pass
                timer = threading.Timer(max(0, deadline - time.monotonic()), stop_reading)
                timer.daemon = True
                timer.start()
                try:
                    result = parse_stream(response.raw, deadline)
                    if 'interrupt' in result:
                        result['resume'] = make_resume(result.pop('interrupt'), visitor, conversation, self.secret)
                    return result
                finally:
                    timer.cancel()
        except (socket.timeout, TimeoutError, requests.exceptions.Timeout):
            raise AppError('这次回答等待超时，工作流可能仍在处理。请稍后再试，重试会重新调用。', 504)
        except HTTPError as exc:
            print('Coze HTTP status:', exc.code, flush=True)
            raise AppError('助手连接暂时不可用，请稍后重试。')
        except (URLError, ValueError, HTTPException, ConnectionError, requests.exceptions.RequestException):
            raise AppError('暂时无法连接入职助手，请稍后重试。')
        finally:
            try:
                self.limiter.release(visitor, owner)
            except Exception:
                print('Quota lock release failed; expires automatically.', flush=True)


class Handler(BaseHTTPRequestHandler):
    server_version = 'Onboarding'

    def log_message(self, fmt, *args):
        # Never log user messages, cookies or query strings.
        pass

    def respond(self, status, body, content_type='application/json; charset=utf-8', cookie=None):
        data = json.dumps(body, ensure_ascii=False).encode() if not isinstance(body, bytes) else body
        self.send_response(status)
        self.send_header('Content-Type', content_type)
        self.send_header('Content-Length', str(len(data)))
        self.send_header('Cache-Control', 'no-store')
        self.send_header('X-Content-Type-Options', 'nosniff')
        self.send_header('Referrer-Policy', 'same-origin')
        self.send_header('Content-Security-Policy', "default-src 'self'; script-src 'self'; style-src 'self'; img-src 'self' data:; connect-src 'self'; frame-ancestors 'none'; base-uri 'none'; form-action 'self'")
        if cookie: self.send_header('Set-Cookie', cookie)
        self.end_headers()
        try: self.wfile.write(data)
        except (BrokenPipeError, ConnectionResetError): pass

    def visitor(self):
        try:
            cookies = SimpleCookie(self.headers.get('Cookie', ''))
            token = cookies['onboarding_visitor'].value if 'onboarding_visitor' in cookies else ''
            value = verify_value(token, self.server.app.secret)
            return value if valid_visitor(value) else None
        except Exception:
            return None

    def do_GET(self):
        path = urlsplit(self.path).path
        if path == '/api/health':
            return self.respond(200, {'ok': True})
        if path == '/api/session':
            visitor = self.visitor() or secrets.token_hex(24)
            app = self.server.app
            cookie = 'onboarding_visitor=' + sign_value(visitor, app.secret) + '; HttpOnly; SameSite=Strict; Path=/; Max-Age=2592000' + ('; Secure' if app.production else '')
            csrf = csrf_token(visitor, app.secret)
            return self.respond(200, {'csrf': csrf, 'visitor': hashlib.sha256(visitor.encode()).hexdigest()[:16]}, cookie=cookie)
        files = {'/': ('index.html', 'text/html; charset=utf-8'), '/styles.css': ('styles.css', 'text/css; charset=utf-8'), '/app.js': ('app.js', 'text/javascript; charset=utf-8')}
        files['/state.js'] = ('state.js', 'text/javascript; charset=utf-8')
        if path not in files: return self.respond(404, {'error': '页面不存在'})
        filename, kind = files[path]
        self.respond(200, (ROOT / 'public' / filename).read_bytes(), kind)

    def do_POST(self):
        if self.path != '/api/chat': return self.respond(404, {'error': '接口不存在'})
        try:
            visitor = self.visitor()
            if not visitor or not hmac.compare_digest(self.headers.get('X-CSRF-Token', ''), csrf_token(visitor, self.server.app.secret)):
                raise AppError('会话已过期，请刷新页面后重试。', 403)
            origin = self.headers.get('Origin')
            if origin and urlsplit(origin).netloc != self.headers.get('Host'):
                raise AppError('请求来源不匹配。', 403)
            if self.headers.get('Sec-Fetch-Site') == 'cross-site': raise AppError('请求来源不匹配。', 403)
            if self.headers.get('Content-Type', '').split(';')[0] != 'application/json': raise AppError('请求格式不正确。', 415)
            try: length = int(self.headers.get('Content-Length', '0'))
            except ValueError: raise AppError('请求长度不正确。', 400)
            if length <= 0 or length > 16384: raise AppError('消息过长，请精简后发送。', 413)
            self.connection.settimeout(15)
            try: data = json.loads(self.rfile.read(length))
            except (ValueError, UnicodeError): raise AppError('请求格式不正确。', 400)
            if not isinstance(data, dict): raise AppError('请求格式不正确。', 400)
            message, conversation = data.get('message'), data.get('conversation_id')
            if not isinstance(message, str) or not message.strip() or len(message) > 2000: raise AppError('请输入 1–2000 字的消息。', 400)
            if not isinstance(conversation, str) or not re.fullmatch(r'[a-zA-Z0-9_-]{8,64}', conversation): raise AppError('会话无效，请新建对话。', 400)
            resume = data.get('resume')
            if resume is not None and (not isinstance(resume, str) or len(resume) > 4096): raise AppError('会话无效，请新建对话。', 400)
            result = self.server.app.run(visitor, conversation, message.strip(), resume)
            self.respond(200, result)
        except AppError as exc:
            self.respond(exc.status, {'error': str(exc)})
        except Exception as exc:
            print('Request error:', type(exc).__name__, flush=True)
            self.respond(500, {'error': '服务暂时繁忙，请稍后重试。'})


class LimitedHTTPServer(ThreadingHTTPServer):
    daemon_threads = True
    def __init__(self, *args, **kwargs):
        self.slots = threading.BoundedSemaphore(32)
        super().__init__(*args, **kwargs)

    def get_request(self):
        connection, address = super().get_request()
        connection.settimeout(15)
        return connection, address

    def process_request(self, request, client_address):
        if not self.slots.acquire(blocking=False):
            self.shutdown_request(request)
            return
        try: super().process_request(request, client_address)
        except Exception:
            self.slots.release()
            raise

    def process_request_thread(self, request, client_address):
        try: super().process_request_thread(request, client_address)
        finally: self.slots.release()


def main():
    app = App()
    server = LimitedHTTPServer(('0.0.0.0' if app.production else '127.0.0.1', int(os.environ.get('PORT', 8080))), Handler)
    server.app = app
    print(f'Onboarding Assistant: http://localhost:{server.server_port}', flush=True)
    server.serve_forever()


if __name__ == '__main__':
    main()
