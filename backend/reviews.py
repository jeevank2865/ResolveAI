"""Optional Spring-backed review store. Every externally received ID is checked in the application."""
import json
import os
from urllib.request import Request,urlopen
from .store import Invalid,field,now,redact,rows

def reviews(conn,user,inc,body):
    p=user["project_id"]
    cfg=os.getenv("RESOLVE_CASE_URL")
    decision=body.get("decision")
    item=None
    if decision is not None:
        if decision not in ("approved","declined","assigned"): raise Invalid("Unknown review decision")
        item=dict(author=user["email"],decision=decision,note=redact(field(body,"note",2000)))
    if cfg:
        token=os.getenv("RESOLVE_INTERNAL_TOKEN","")
        if len(token)<32: raise Invalid("Review service is not configured",503)
        request=Request(f"{cfg.rstrip('/')}/internal/projects/{p}/incidents/{inc}/reviews",headers={"Content-Type":"application/json","X-Internal-Token":token},data=json.dumps(item).encode() if item else None)
        try:
            with urlopen(request,timeout=5) as response: return {"reviews":json.load(response)}
        except OSError: raise Invalid("Review service unavailable",503)
    if item:
        conn.execute("INSERT INTO case_reviews(project_id,incident_id,author,decision,note,created_at) VALUES(?,?,?,?,?,?)",(p,inc,item["author"],item["decision"],item["note"],now()))
    return {"reviews":rows(conn,"SELECT author,decision,note,created_at FROM case_reviews WHERE project_id=? AND incident_id=? ORDER BY id DESC LIMIT 100",p,inc)}
