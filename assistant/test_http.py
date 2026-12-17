"""HTTP boundary tests using a local fake upstream, never invoking Coze."""
import http.client
import json
import threading
import unittest
from server import LimitedHTTPServer, Handler


class FakeApp:
    secret = 'test-secret-' * 4
    production = False
    def run(self, visitor, conversation, message, resume=None):
        return {'answer': message}


class HTTPTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.server = LimitedHTTPServer(('127.0.0.1',0), Handler)
        cls.server.app = FakeApp()
        cls.thread = threading.Thread(target=cls.server.serve_forever,daemon=True)
        cls.thread.start()

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown(); cls.server.server_close(); cls.thread.join()

    def request(self, path, method='GET', body=None, headers=None):
        conn = http.client.HTTPConnection('127.0.0.1', self.server.server_port)
        conn.request(method,path,body=body,headers=headers or {})
        response = conn.getresponse()
        result = response.status,dict(response.getheaders()),response.read()
        conn.close()
        return result

    def test_secrets_and_paths_not_served(self):
        for path in ['/.env','/server.py','/../.env','/%2e%2e/.env','/quota.sqlite3']:
            self.assertEqual(self.request(path)[0],404)
        self.assertEqual(self.request('/')[0],200)

    def test_session_csrf_origin_and_input(self):
        status,headers,body = self.request('/api/session')
        data=json.loads(body)
        self.assertEqual(status,200)
        self.assertIn('HttpOnly',headers['Set-Cookie'])
        payload=json.dumps({'conversation_id':'test_conv_123','message':'hello'})
        self.assertEqual(self.request('/api/chat','POST',payload,{'Content-Type':'application/json'})[0],403)
        auth={'Cookie':headers['Set-Cookie'].split(';')[0],'X-CSRF-Token':data['csrf'],'Content-Type':'application/json'}
        self.assertEqual(self.request('/api/chat','POST',payload,auth)[0],200)
        self.assertEqual(self.request('/api/chat','POST',payload,{**auth,'Origin':'https://evil.example'})[0],403)
        self.assertEqual(self.request('/api/chat','POST','[]',auth)[0],400)
        self.assertEqual(self.request('/api/chat','POST',json.dumps({'conversation_id':'short','message':'hello'}),auth)[0],400)
        self.assertEqual(self.request('/api/chat','POST',payload,{**auth,'X-CSRF-Token':'bad'})[0],403)
        another=json.loads(self.request('/api/session')[2])
        self.assertNotEqual(another['visitor'],data['visitor'])

if __name__ == '__main__': unittest.main()
