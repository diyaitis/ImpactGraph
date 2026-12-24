import json
import threading
import unittest
import urllib.request
import urllib.error
from http.server import ThreadingHTTPServer
from impactgraph.server import Handler

class APITests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.server=ThreadingHTTPServer(("127.0.0.1",0),Handler)
        cls.url=f"http://127.0.0.1:{cls.server.server_port}"
        cls.thread=threading.Thread(target=cls.server.serve_forever,daemon=True)
        cls.thread.start()
    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.server.server_close()
        cls.thread.join()
    def get(self,path):
        return urllib.request.urlopen(self.url+path,timeout=3)
    def post(self,obj):
        return urllib.request.urlopen(urllib.request.Request(self.url+"/api/analyze",data=json.dumps(obj).encode(),headers={"Content-Type":"application/json"}),timeout=3)
    def test_pages(self):
        for route in ["/","/styles.css","/app.js","/api/health"]:
            with self.get(route) as res:
                self.assertEqual(res.status,200)
                self.assertEqual(res.headers["X-Content-Type-Options"],"nosniff")
    def test_analysis_roundtrip(self):
        with self.get("/api/demo") as res: data=json.load(res)
        with self.post(data) as res:
            report=json.load(res)
            self.assertEqual(report["summary"]["affected"],8)
            self.assertEqual(report["explanation"]["mode"],"local")
    def test_invalid_payload(self):
        with self.assertRaises(urllib.error.HTTPError) as e:self.post({"manifest":{},"diff":""})
        self.assertEqual(e.exception.code,400)
    def test_unknown_route(self):
        with self.assertRaises(urllib.error.HTTPError) as e:self.get("/../README.md")
        self.assertEqual(e.exception.code,404)
