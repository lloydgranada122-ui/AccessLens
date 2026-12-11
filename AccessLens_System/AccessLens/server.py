"""Private local web server. Run python server.py."""
from http.server import ThreadingHTTPServer, BaseHTTPRequestHandler
from pathlib import Path
from urllib.parse import urlsplit
import json, threading, webbrowser, traceback, sys, csv
from analysis import analyze, classify, export_bundle
BASE = Path(__file__).resolve().parent
MAX = 100 * 1024 * 1024
STATE = {"result": None}
LOCK = threading.Lock()
class Handler(BaseHTTPRequestHandler):
    def send(self, data, mime, status=200, filename=None):
        self.send_response(status)
        self.send_header("Content-Type",mime)
        self.send_header("Content-Length",str(len(data)))
        self.send_header("Cache-Control","no-store")
        self.send_header("X-Content-Type-Options","nosniff")
        self.send_header("Content-Security-Policy","default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data:; connect-src 'self'; frame-ancestors 'none'")
        if filename: self.send_header("Content-Disposition",f'attachment; filename="{filename}"')
        self.end_headers()
        self.wfile.write(data)
    def reply(self, obj, status=200):
        self.send(json.dumps(obj,ensure_ascii=False,allow_nan=False).encode("utf-8"),"application/json; charset=utf-8",status)
    def local_request(self):
        host = self.headers.get("Host","").lower()
        origin = self.headers.get("Origin")
        allowed = host in {f"127.0.0.1:{self.server.server_port}", f"localhost:{self.server.server_port}"}
        return allowed and (origin is None or origin == "http://"+host)
    def do_GET(self):
        if not self.local_request(): return self.reply({"error":"Local access only."},403)
        path = urlsplit(self.path).path
        static = {"/":("index.html","text/html"),"/style.css":("style.css","text/css"),"/app.js":("app.js","application/javascript"),"/sample.csv":("sample.csv","text/csv"),"/stop_words.txt":("stop_words.txt","text/plain")}
        if path in static:
            name,mime = static[path]
            return self.send((BASE/"static"/name).read_bytes(),mime+"; charset=utf-8")
        if path == "/api/export":
            with LOCK: result = STATE["result"]
            if result is None: return self.reply({"error":"Run an analysis first."},400)
            return self.send(export_bundle(result),"application/zip",filename="AccessLens_Analysis_Results.zip")
        if path == "/api/health": return self.reply({"status":"ok"})
        self.reply({"error":"Not found."},404)
    def do_POST(self):
        if not self.local_request(): return self.reply({"error":"Local access only."},403)
        try:
            length = int(self.headers.get("Content-Length","0"))
            if not 0 < length <= MAX: return self.reply({"error":"Input size must be between 1 byte and 100 MB."},413)
            if self.headers.get_content_type() != "application/json": return self.reply({"error":"Expected JSON."},415)
            payload = json.loads(self.rfile.read(length))
            if self.path == "/api/analyze":
                result = analyze(payload.get("files",[]),payload.get("method","vader_raw"),payload.get("threshold",.05),payload.get("target",1000))
                with LOCK: STATE["result"] = result
                return self.reply(result)
            if self.path == "/api/predict":
                text = str(payload.get("text","")).strip()
                if not text: raise ValueError("Enter a review first.")
                if len(text)>20000: raise ValueError("Review is limited to 20,000 characters.")
                score,label=classify(text,payload.get("method","vader_raw"),payload.get("threshold",.05))
                from analysis import KEYWORDS,TOPICS
                matches=[k for k in KEYWORDS if k in text.lower()]
                topics=[k for k,words in TOPICS.items() if any(w in text.lower() for w in words)] if matches else []
                return self.reply({"score":score,"sentiment":label,"keywords":matches,"topics":topics})
            return self.reply({"error":"Not found."},404)
        except (ValueError,TypeError,KeyError,AttributeError,csv.Error) as exc:
            self.reply({"error":str(exc)},400)
        except Exception:
            traceback.print_exc()
            self.reply({"error":"Analysis could not finish. Check the terminal for diagnostics."},500)

if __name__=="__main__":
    port = 8765
    try: server=ThreadingHTTPServer(("127.0.0.1",port),Handler)
    except OSError:
        server=ThreadingHTTPServer(("127.0.0.1",0),Handler)
    url=f"http://127.0.0.1:{server.server_port}/"
    print(f"AccessLens is running at {url}\nClose this terminal or press Ctrl+C to stop.",flush=True)
    if "--no-browser" not in sys.argv:
        threading.Timer(.4,lambda:webbrowser.open(url)).start()
    try: server.serve_forever()
    except KeyboardInterrupt: pass
    finally: server.server_close()
