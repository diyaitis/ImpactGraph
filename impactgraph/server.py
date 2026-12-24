"""Dependency-free local HTTP API and static web client."""
import json
import mimetypes
import os
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from .engine import analyze
from .ai import explain

ROOT=Path(__file__).resolve().parent.parent
MAX_BODY=1_500_000
class Handler(BaseHTTPRequestHandler):
    def send(self,status,data,kind):
        self.send_response(status)
        self.send_header("Content-Type",kind)
        self.send_header("Content-Length",str(len(data)))
        self.send_header("X-Content-Type-Options","nosniff")
        self.send_header("Content-Security-Policy","default-src 'self'; style-src 'self' 'unsafe-inline'; script-src 'self'; object-src 'none'; base-uri 'none'; frame-ancestors 'none'")
        self.send_header("Cache-Control","no-store")
        self.end_headers()
        self.wfile.write(data)
    def json(self,status,data):
        self.send(status,json.dumps(data).encode(),"application/json")
    def do_GET(self):
        route=self.path.split("?")[0]
        if route=="/api/health":
            return self.json(200,{"status":"ok","ai_configured":bool(os.getenv("OPENAI_API_KEY"))})
        if route=="/api/demo":
            return self.json(200,json.loads((ROOT/"examples/demo.json").read_text()))
        files={"/":"index.html","/app.js":"app.js","/styles.css":"styles.css"}
        if route not in files:
            return self.json(404,{"error":"Not found"})
        f=ROOT/"static"/files[route]
        self.send(200,f.read_bytes(),mimetypes.guess_type(f.name)[0] or "application/octet-stream")
    def do_POST(self):
        if self.path!="/api/analyze":
            return self.json(404,{"error":"Not found"})
        try:
            size=int(self.headers.get("Content-Length","0"))
            if not 0<size<=MAX_BODY:
                return self.json(413,{"error":"Request exceeds size limit or is empty."})
            obj=json.loads(self.rfile.read(size))
            if not isinstance(obj,dict): raise ValueError("Request must be an object.")
            if not isinstance(obj.get("use_ai",False),bool): raise ValueError("use_ai must be a boolean.")
            report=analyze(obj.get("manifest"),obj.get("diff"))
            report["explanation"]=explain(report,obj.get("use_ai",False))
            self.json(200,report)
        except (UnicodeError,ValueError,TypeError) as exc:
            self.json(400,{"error":str(exc)})
def main():
    host=os.getenv("HOST","127.0.0.1")
    port=int(os.getenv("PORT","8080"))
    print(f"ImpactGraph running at http://{host}:{port}",flush=True)
    ThreadingHTTPServer((host,port),Handler).serve_forever()
if __name__=="__main__":
    main()
