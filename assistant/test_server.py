import json
import tempfile
import unittest
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
from server import parse_result, parse_stream, sign_value, verify_value, conversation_name, LocalLimiter, AppError, valid_visitor, csrf_token
from io import BytesIO
from server import make_resume, read_resume


import os
from unittest.mock import patch

@patch.dict(os.environ, COZE_ANSWER_NODE_IDS='101,102,103')
class CoreTests(unittest.TestCase):
    def test_question_interrupt_and_resume_bound_to_owner(self):
        data = {'interrupt_data':{'event_id':'123/456','type':2,'data':json.dumps({'content':'请补充城市'})}}
        raw = f'id: 0\nevent: Interrupt\ndata: {json.dumps(data)}\n\n'.encode()
        result = parse_stream(BytesIO(raw))
        self.assertEqual(result['answer'], '请补充城市')
        token = make_resume(result['interrupt'],'visitor-a','conv-a','s'*32)
        self.assertEqual(read_resume(token,'visitor-a','conv-a','s'*32)['event_id'],'123/456')
        for visitor, conversation in [('visitor-b','conv-a'),('visitor-a','conv-b')]:
            with self.assertRaises(AppError): read_resume(token,visitor,conversation,'s'*32)
        with self.assertRaises(AppError): read_resume(token+'x','visitor-a','conv-a','s'*32)
    def test_stream_final_message_and_completion(self):
        events = [(0, 'Message', {'node_id':'104','content':'正在查询','node_seq_id':'0','node_is_finish':True}), (1, 'Message', {'node_id':'101','content':'你好','node_seq_id':'0','node_is_finish':False}), (2, 'Message', {'node_id':'101','content':'，欢迎','node_seq_id':'1','node_is_finish':True}), (3, 'Done', {})]
        raw = ''.join(f'id: {i}\nevent: {event}\ndata: {json.dumps(data)}\n\n' for i,event,data in events).encode()
        self.assertEqual(parse_stream(BytesIO(raw))['answer'], '你好，欢迎')
        with self.assertRaises(AppError): parse_stream(BytesIO(raw.split(b'id: 3')[0]))
        with self.assertRaises(AppError): parse_stream(BytesIO(raw.replace(b'id: 2',b'id: 4')))

    def test_coze_json_and_nested_output(self):
        for data in [{'answer': '你好', 'status': 'ok'}, {'output': json.dumps({'answer': '你好'})}]:
            self.assertEqual(parse_result({'code': 0, 'data': json.dumps(data)})['answer'], '你好')

    def test_coze_errors_are_not_success(self):
        for result in [{'code': 1, 'msg': 'secret'}, {'code': 0, 'data': {}}, {'code': 0, 'data': '{broken'}]:
            with self.assertRaises(AppError):
                parse_result(result)

    def test_signed_identity(self):
        token = sign_value('visitor', 's' * 32)
        self.assertEqual(verify_value(token, 's' * 32), 'visitor')
        self.assertIsNone(verify_value(token + 'x', 's' * 32))
        self.assertIsNone(verify_value(token, 'x' * 32))

    def test_identity_and_csrf_cannot_be_interchanged(self):
        visitor = 'a' * 48
        self.assertTrue(valid_visitor(visitor))
        self.assertFalse(valid_visitor('csrf:' + visitor))
        self.assertIsNone(verify_value(csrf_token(visitor, 's' * 32), 's' * 32))

    def test_unknown_stream_node_not_exposed(self):
        data = {'node_id':'unknown','content':'internal details','node_seq_id':'0','node_is_finish':True}
        raw = f'id: 0\nevent: Message\ndata: {json.dumps(data)}\n\nid: 1\nevent: Done\ndata: {{}}\n\n'.encode()
        with self.assertRaises(AppError): parse_stream(BytesIO(raw))

    def test_verified_reply_branches(self):
        for node_id in ['101','102','103']:
            data = {'node_id':node_id,'content':'请联系 HR','node_seq_id':'0','node_is_finish':True}
            raw = f'id: 0\nevent: Message\ndata: {json.dumps(data)}\n\nid: 1\nevent: Done\ndata: {{}}\n\n'.encode()
            self.assertEqual(parse_stream(BytesIO(raw))['answer'],'请联系 HR')

    def test_stream_deadline(self):
        with self.assertRaises(TimeoutError): parse_stream(BytesIO(b''), deadline=0)

    def test_conversations_are_visitor_scoped(self):
        self.assertNotEqual(conversation_name('a', 'same'), conversation_name('b', 'same'))
        self.assertEqual(conversation_name('a', 'same'), conversation_name('a', 'same'))

    def test_limits_atomic_and_lock_release(self):
        with tempfile.TemporaryDirectory(dir=Path(__file__).parent) as tmp:
            limiter = LocalLimiter(Path(tmp) / 'quota.sqlite3', daily=2, global_daily=3, interval=0)
            def attempt(_):
                try:
                    return limiter.acquire('v')
                except AppError:
                    return None
            with ThreadPoolExecutor(max_workers=5) as pool:
                results = list(pool.map(attempt, range(5)))
            self.assertEqual(sum(r is not None for r in results), 1)
            owner = next(r for r in results if r)
            limiter.release('v', 'wrong-owner')
            with self.assertRaises(AppError): limiter.acquire('v')
            limiter.release('v', owner)
            owner = limiter.acquire('v')
            limiter.release('v', owner)
            with self.assertRaises(AppError): limiter.acquire('v')
            limiter.acquire('other')
            with self.assertRaises(AppError): limiter.acquire('third')

if __name__ == '__main__':
    unittest.main()
