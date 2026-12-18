"""Run a loopback-only NEXORA instance with Python 3.11+."""
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlsplit, unquote
import json, mimetypes, os, re
from .core import App

ROOT=Path(__file__).resolve().parents[1]
STATIC=ROOT/"frontend"
POLICY="default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data:; media-src 'self'; font-src 'self'; connect-src 'self'; frame-ancestors 'none'; base-uri 'none'; form-action 'self'; object-src 'none'"
SESSION_RE=re.compile(r"/api/sessions/([a-f0-9]{32})(?:/(cancel|retry|export))?$")

def markdown(session):
    def line(s):
        return str(s).replace("&","&amp;").replace("<","&lt;").replace(">","&gt;").replace("[","\\[").replace("]","\\]").replace("\n"," ").replace("\r"," ")
    out=["# NEXORA research report","",f"Objective: {line(session['query'])}",f"Run mode: {session['mode']}; state: {session['status']}.","Human review required. No external action was taken.",""]
    inference=session.get("inference_details") or {}
    stats=session.get("research_stats") or {}
    out += [f"Inference: {line(session.get('inference') or 'not recorded')}.",f"Provider/model: {line(inference.get('provider') or 'unknown')} / {line(inference.get('model') or 'none')}.",f"Live official pages retrieved: {stats.get('retrieved_count',0)}. Elapsed: {session.get('elapsed_ms',0)} ms.", ""]
    outcome=session.get("research_outcome") or {}
    if outcome: out.extend([f"Research outcome: {line(outcome.get('label',''))}.",line(outcome.get("detail","")),""])
    if stats.get("fixture"): out.extend(["Controlled fixture; no live retrieval.",""])
    out.extend(["## Research results",""])
    for item in [*session.get("results",[]),*session.get("uncertain_results",[])]:
        out += [f"## {item['title']}","",f"- {item['recommendation']} · fit {item['score']}/100 (not an acceptance probability) · {item['eligibility']}",f"- Deadline: {item['deadline'] or 'unknown'} ({item.get('availability','not established')} availability)","", "### Claims and evidence"]
        for c in item["claims"]:
            out.append(f"- {line(c['text'])} ([{c['kind']} source]({c['url']}), {c['provenance']}; {c['observed_on']})")
        out += ["","### Risks"]+[f"- {line(r)}" for r in item["risks"]]+["","### Next steps"]+[f"- {line(r)}" for r in item["actions"]]+[""]
    if session.get("source_status"):
        out += ["","## Retrieved source excerpts (unreviewed)",line(session.get("verification_notice",""))]
        for c in session["evidence"]:
            if c["field"]=="source excerpt":
                out.append(f"- {line(c['text'])} ([source]({c['url']}); {c['provenance']}; {c['observed_on']})")
    return "\n".join(out)+"\n"

class Server(ThreadingHTTPServer):
    daemon_threads=True

class Handler(BaseHTTPRequestHandler):
    server_version="NEXORA"
    sys_version=""
    def log_message(self, *args): pass
    @property
    def app(self): return self.server.app
    def send(self,code,b,ct,attachment=None):
        self.send_response(code)
        self.send_header("Content-Type",ct); self.send_header("Content-Length",str(len(b)))
        self.send_header("Cache-Control","no-store")
        self.send_header("X-Content-Type-Options","nosniff")
        self.send_header("X-Frame-Options","DENY")
        self.send_header("Referrer-Policy","no-referrer")
        self.send_header("Content-Security-Policy",POLICY)
        if attachment: self.send_header("Content-Disposition",f'attachment; filename="{attachment}"')
        self.end_headers()
        try: self.wfile.write(b)
        except (BrokenPipeError,ConnectionResetError): pass
    def json(self,code,data):
        self.send(code,json.dumps(data,ensure_ascii=False).encode(),"application/json; charset=utf-8")
    def error(self,code,msg): self.json(code,{"error":msg})
    def local(self,write=False):
        port=self.server.server_port
        hosts={f"127.0.0.1:{port}",f"localhost:{port}"}
        if port==80: hosts |= {"127.0.0.1","localhost"}
        host=self.headers.get("Host")
        origin=self.headers.get("Origin")
        if host not in hosts or (origin is not None and origin!=f"http://{host}") or self.headers.get("Sec-Fetch-Site")=="cross-site":
            self.error(403,"Use the same-origin loopback app."); return False
        if write and self.headers.get_content_type()!="application/json":
            self.error(415,"Send application/json."); return False
        return True
    def body(self):
        try: n=int(self.headers.get("Content-Length","0"))
        except ValueError: raise ValueError("Invalid request length.") from None
        if not 2<=n<=24_000: raise ValueError("Request body must be between 2 and 24,000 bytes.")
        self.connection.settimeout(5)
        try: params=json.loads(self.rfile.read(n))
        except (UnicodeError,json.JSONDecodeError,TimeoutError,RecursionError): raise ValueError("Invalid JSON request.") from None
        if not isinstance(params,dict): raise ValueError("JSON object required.")
        return params
    def do_GET(self):
        if not self.local(): return
        try: path=urlsplit(self.path).path
        except ValueError: return self.error(400,"Invalid URL.")
        if path=="/api/state": return self.json(200,self.app.state())
        if path=="/api/profile": return self.json(200,self.app.profile())
        if path=="/api/health": return self.json(200,{"ok":True,"version":"1.0.3","environment":"local","network":"bounded read-only official organizer discovery"})
        if path.startswith("/api/opportunities/"):
            data=self.app.opportunity(path.rsplit("/",1)[-1]); return self.json(200,data) if data else self.error(404,"Opportunity not found.")
        m=SESSION_RE.fullmatch(path)
        if m and m[2] in {None,"export"}:
            hit=self.app.db.get("session",m[1])
            if not hit: return self.error(404,"Research run not found.")
            if m[2]=="export": return self.send(200,markdown(hit).encode(),"text/markdown; charset=utf-8",f"nexora-{m[1][:8]}.md")
            return self.json(200,hit)
        if path.startswith("/api/"): return self.error(404,"API route not found.")
        name=unquote(path).lstrip("/")
        if name in {"","command","command-center","workspace","agent","opportunities","decision","decisions","knowledge","history","plans","app"}: name="index.html"
        base=STATIC.resolve()
        target=(base/name).resolve()
        if not target.is_relative_to(base) or not target.is_file() or target.suffix.lower() not in {".html",".css",".js",".mjs",".webp",".png",".jpg",".jpeg",".svg",".woff2",".ico",".json",".webm"}:
            return self.error(404,"Page not found.")
        typ={".js":"text/javascript",".mjs":"text/javascript"}.get(target.suffix,mimetypes.guess_type(target.name)[0] or "application/octet-stream")
        return self.send(200,target.read_bytes(),typ)
    def do_POST(self):
        if not self.local(write=True): return
        try:
            path=urlsplit(self.path).path
            data=self.body()
            if path=="/api/research": return self.json(202,self.app.launch(data))
            if path=="/api/profile": return self.json(200,self.app.profile_write(data))
            if path=="/api/decisions": return self.json(201,self.app.decide(data))
            if path=="/api/knowledge": return self.json(201,self.app.add_knowledge(data))
            m=SESSION_RE.fullmatch(path)
            if m and m[2] in {"cancel","retry"}:
                hit=self.app.stop(m[1]) if m[2]=="cancel" else self.app.retry(m[1])
                if hit: return self.json(202,hit)
            return self.error(404,"API route not found.")
        except (ValueError,TypeError) as e:
            return self.error(400,str(e))

def make_server(db,port=0,**kwargs):
    server=Server(("127.0.0.1",port),Handler)
    server.app=App(db,**kwargs)
    return server

if __name__=="__main__":
    os.umask(0o077)
    server=make_server(os.environ.get("NEXORA_DB",str(Path.home()/".nexora"/"nexora.sqlite3")),int(os.environ.get("PORT","8765")))
    print(f"NEXORA at http://127.0.0.1:{server.server_port}",flush=True)
    try: server.serve_forever()
    except KeyboardInterrupt: pass
    finally: server.server_close()
