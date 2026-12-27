import argparse
import json
import logging
import mimetypes
import time
from contextlib import closing
from http import HTTPStatus
from http.cookies import SimpleCookie
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
from urllib.parse import urlsplit
from backend.api import *

class App(BaseHTTPRequestHandler):
    server_version="ResolveAI"
    def log_message(self,fmt,*args): pass
    def send(self,status,data,ctype="application/json",cookie=None):
        raw=json.dumps(data,allow_nan=False).encode() if ctype=="application/json" else data
        self.send_response(status)
        for k,v in {"Content-Type":ctype,"Content-Length":str(len(raw)),"Cache-Control":"no-store","X-Content-Type-Options":"nosniff","Referrer-Policy":"same-origin","X-Frame-Options":"DENY"}.items(): self.send_header(k,v)
        if cookie is not None:
            secure="; Secure" if os.getenv("COOKIE_SECURE")=="1" else ""
            self.send_header("Set-Cookie",f"resolve_session={cookie}; Path=/; HttpOnly; SameSite=Strict; Max-Age={86400 if cookie else 0}{secure}")
        self.end_headers()
        self.wfile.write(raw)
    def route(self,method):
        path=urlsplit(self.path).path
        try:
            with closing(db()) as c,c:
                cookies=SimpleCookie()
                cookies.load(self.headers.get("Cookie",""))
                tok=cookies['resolve_session'].value if 'resolve_session' in cookies else ''
                u=identity(c,tok)
                if method=="GET":
                    if path=="/lab.html": return self.send(200,(ROOT/"backend/views/lab.html").read_bytes(),"text/html; charset=utf-8")
                    if path=="/api/evaluation":
                        from backend.lab import published
                        return self.send(200,published())
                    if path=="/api/session": return self.send(200,{"user":{k:u[k] for k in ("name","email")} if u else None,"demo":not u})
                    if path in ("/api/health","/health"): return self.send(200,{"status":"ok","database":c.execute("SELECT 1").fetchone()[0]})
                    if path=="/api/workspace": return self.send(200,workspace(c,u))
                    if path=="/api/events":
                        p=u["project_id"] if u else 1
                        rev=c.execute("SELECT COALESCE(MAX(id),0) FROM history WHERE project_id=?",(p,)).fetchone()[0]
                        content=f"retry: 5000\n"+(f"id: {p}-{rev}\nevent: update\ndata: {{}}\n\n" if self.headers.get("Last-Event-ID")!=f"{p}-{rev}" else ": heartbeat\n\n")
                        return self.send(200,content.encode(),"text/event-stream")
                    if path.startswith("/api/"): raise Invalid("Route unavailable",404)
                    folder=(ROOT/"frontend").resolve()
                    target=(folder/(path.lstrip("/") or "index.html")).resolve()
                    if folder not in target.parents or not target.is_file(): raise Invalid("File unavailable",404)
                    return self.send(200,target.read_bytes(),mimetypes.guess_type(str(target))[0] or "application/octet-stream")
                origin=self.headers.get("Origin")
                if origin and urlsplit(origin).netloc!=self.headers.get("Host"): raise Invalid("Origin mismatch",403)
                if self.headers.get_content_type()!="application/json": raise Invalid("JSON required",415)
                length=int(self.headers.get("Content-Length","0"))
                if not 0<length<=1024*1024: raise Invalid("Invalid request size",413)
                b=json.loads(self.rfile.read(length))
                if not isinstance(b,dict): raise Invalid("JSON object required")
                action=path.removeprefix("/api/")
                cookie=None
                if action in ("login","signup"):
                    limited(c,"auth:"+self.client_address[0],40,300)
                    c.commit()
                    cookie=authenticate(c,action,b)
                    result={}
                elif action=="logout":
                    c.execute("DELETE FROM sessions WHERE token=?",(digest(tok),))
                    cookie=""
                    result={}
                elif path=="/v1/traces":
                    from integrations.otlp import convert
                    try: batch=convert(b)
                    except (KeyError,AttributeError,TypeError,ValueError,OverflowError): raise Invalid("Malformed OTLP trace batch")
                    ingest(c,"traces",self.headers.get("Authorization","").removeprefix("Bearer "),batch)
                    c.commit()
                    return self.send(200,{})
                elif path.startswith("/api/v1/ingest/"):
                    result=ingest(c,path.split("/")[-1],self.headers.get("Authorization","").removeprefix("Bearer "),b)
                elif action=="compare":
                    from backend.lab import compare
                    limited(c,"compare:"+self.client_address[0],60,60)
                    c.commit()
                    result={"modes":compare(c,u["project_id"] if u else 1,field(b,"question",1800))}
                elif action=="tool":
                    from backend.tools import query
                    key=c.execute("SELECT project_id FROM read_keys WHERE token=?",(digest(self.headers.get("Authorization","").removeprefix("Bearer ")),)).fetchone()
                    if not key: raise Invalid("Read-only key required",401)
                    args=b.get("arguments",{})
                    if not isinstance(args,dict): raise Invalid("Tool arguments must be an object")
                    result={"items":query(c,key[0],field(b,"name"),args)}
                elif action=="import-document":
                    import base64
                    from rag.ingestion import extract
                    if not u: raise Invalid("Sign in required",401)
                    filename=field(b,"filename")
                    body=extract(filename,base64.b64decode(field(b,"content",800000),validate=True))
                    result=mutation(c,u,"documents",dict(title=body["title"],text=body["text"]),tok)
                elif action=="analyze":
                    from ml.engine import analyze
                    vals=b.get("values")
                    if not isinstance(vals,list) or len(vals)>5000 or any(type(x) not in (float,int) or abs(x)>1e100 or not math.isfinite(x) for x in vals): raise Invalid("Invalid numeric series")
                    result={"result":analyze(vals)}
                else:
                    if action=="investigate":
                        limited(c,"investigate:"+self.client_address[0],60,60)
                        c.commit()
                    result=mutation(c,u,action,b,tok)
                c.commit()
                return self.send(200,dict(ok=True,**result),cookie=cookie)
        except Invalid as e: return self.send(e.status,{"error":str(e)})
        except (ValueError,TypeError,OverflowError): return self.send(400,{"error":"Invalid request data"})
        except (ConnectionError,BrokenPipeError): pass
        except Exception:
            logging.exception("Request failed")
            return self.send(500,{"error":"Request failed"})
    def do_GET(self): self.route("GET")
    def do_POST(self): self.route("POST")

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--host",default=os.getenv("HOST","127.0.0.1"))
    parser.add_argument("--port",type=int,default=int(os.getenv("PORT","8765")))
    a=parser.parse_args()
    init()
    with ThreadingHTTPServer((a.host,a.port),App) as server:
        print(f"ResolveAI listening on http://{a.host}:{server.server_port}",flush=True)
        server.serve_forever()

if __name__=="__main__": main()
