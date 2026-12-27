import hmac
import time
from .store import *
from .inference import run
from .graph import edges

def limited(conn, name, maximum, seconds):
    t=int(time.time())
    conn.execute("DELETE FROM limits WHERE expires<=?",(t,))
    count=conn.execute("INSERT INTO limits VALUES(?,1,?) ON CONFLICT(bucket) DO UPDATE SET count=count+1 RETURNING count",(name,t+seconds)).fetchone()[0]
    if count>maximum: raise Invalid("Too many requests. Try again later.",429)

def identity(conn, token):
    user=conn.execute("SELECT u.id,u.name,u.email,s.project_id FROM sessions s JOIN users u ON s.user_id=u.id JOIN projects p ON s.project_id=p.id AND p.owner=u.id WHERE s.token=? AND s.expires>?",(digest(token),time.time())).fetchone()
    return dict(user) if user else None

def authenticate(conn,action,b):
    email=field(b,"email",254).lower()
    pw=b.get("password")
    if not isinstance(pw,str) or not 1<=len(pw)<=256: raise Invalid("Invalid password")
    if action=="signup":
        if not re.fullmatch(r'[^\s@]+@[^\s@]+\.[^\s@]+',email) or len(pw)<8: raise Invalid("Use a valid email and at least eight password characters")
        try: uid=conn.execute("INSERT INTO users(name,email,password) VALUES(?,?,?)",(field(b,"name",80),email,password(pw))).lastrowid
        except sqlite3.IntegrityError: raise Invalid("Email unavailable",409)
        proj=new_project(conn,uid,"My workspace")
    else:
        row=conn.execute("SELECT * FROM users WHERE email=?",(email,)).fetchone()
        saved=row["password"] if row else "00"*16+"$"+"00"*64
        if not hmac.compare_digest(password(pw,saved.split("$")[0]),saved) or not row: raise Invalid("Invalid email or password",401)
        uid=row["id"]
        proj=conn.execute("SELECT id FROM projects WHERE owner=? ORDER BY id LIMIT 1",(uid,)).fetchone()[0]
    tok=secrets.token_urlsafe(32)
    conn.execute("DELETE FROM sessions WHERE expires<=?",(time.time(),))
    conn.execute("INSERT INTO sessions VALUES(?,?,?,?)",(digest(tok),uid,proj,time.time()+86400))
    return tok

def new_project(conn,uid,name):
    p=conn.execute("INSERT INTO projects(owner,name) VALUES(?,?)",(uid,name)).lastrowid
    conn.execute("INSERT INTO documents(project_id,title,text) SELECT ?,title,text FROM documents WHERE project_id=1",(p,))
    return p

def workspace(conn,user):
    p=user["project_id"] if user else 1
    projects=rows(conn,"SELECT id,name FROM projects WHERE owner=? ORDER BY id",user["id"]) if user else rows(conn,"SELECT id,name FROM projects WHERE id=1")
    inv=rows(conn,"SELECT * FROM investigations WHERE project_id=? ORDER BY id DESC LIMIT 50",p)
    for v in inv: v["result"]=json.loads(v["result"])
    records=rows(conn,"SELECT * FROM records WHERE project_id=? ORDER BY timestamp DESC,id DESC LIMIT 1000",p)
    return dict(project=next(x for x in projects if x["id"]==p),projects=projects,dependencies=edges(records),incidents=rows(conn,"SELECT * FROM incidents WHERE project_id=? ORDER BY id DESC",p),records=records,documents=rows(conn,"SELECT id,title,text FROM documents WHERE project_id=? ORDER BY id",p),investigations=inv,demo=not user,model=modelinfo(),history=rows(conn,"SELECT * FROM history WHERE project_id=? ORDER BY id DESC LIMIT 300",p))

def modelinfo():
    path=ROOT/"ml/reports/evaluation.json"
    return json.loads(path.read_text()) if path.exists() else {}

def lookup(conn,p,i):
    if type(i) is not int: raise Invalid("Choose an incident")
    row=conn.execute("SELECT * FROM incidents WHERE id=? AND project_id=?",(i,p)).fetchone()
    if not row: raise Invalid("Incident unavailable",404)
    return row

def mutation(conn,user,action,b,token=''):
    p=user["project_id"] if user else 1
    if action=="investigate":
        i=b.get("incident_id")
        question=redact(field(b,"question",1800))
        selection=lookup(conn,p,i) if i is not None else None
        if selection:
            records=rows(conn,"SELECT * FROM records WHERE project_id=? AND (incident_id=? OR (incident_id IS NULL AND service=?)) ORDER BY timestamp DESC LIMIT 500",p,i,selection["service"])
        else: records=rows(conn,"SELECT * FROM records WHERE project_id=? ORDER BY timestamp DESC LIMIT 500",p)
        docs=rows(conn,"SELECT id,title,text FROM documents WHERE project_id=? ORDER BY id DESC LIMIT 80",p)
        result=run(question,records,docs,not user)
        if user:
            conn.execute("INSERT INTO investigations(project_id,incident_id,question,result,created_at) VALUES(?,?,?,?,?)",(p,i,question,json.dumps(result,allow_nan=False),now()))
            event(conn,p,i,"Investigation completed")
        return {"result":result}
    if not user: raise Invalid("Sign in to change a workspace",401)
    if action=="reviews":
        from .reviews import reviews
        i=lookup(conn,p,b.get("id"))["id"]
        return reviews(conn,user,i,b)
    if action=="projects":
        pid=new_project(conn,user["id"],field(b,"name",80))
        conn.execute("UPDATE sessions SET project_id=? WHERE token=?",(pid,digest(token)))
        return {"id":pid}
    if action=="select-project":
        pid=b.get("id")
        if not conn.execute("SELECT 1 FROM projects WHERE id=? AND owner=?",(pid,user["id"])).fetchone(): raise Invalid("Project unavailable",404)
        conn.execute("UPDATE sessions SET project_id=? WHERE token=?",(pid,digest(token)))
    elif action=="incidents":
        severity=field(b,"severity").title()
        if severity not in SEVERITIES: raise Invalid("Invalid severity")
        return {"id":incident(conn,p,field(b,"title"),field(b,"service"),severity)}
    elif action in ("resolve","status","comment"):
        i=b.get("id")
        row=lookup(conn,p,i)
        if action=="resolve":
            res=redact(field(b,"resolution",12000))
            conn.execute("UPDATE incidents SET resolution=?,status='Resolved',resolved_at=? WHERE id=?",(res,now(),i))
            title=f"Resolution #{i} · {row['title']}"
            conn.execute("INSERT INTO documents(project_id,title,text) VALUES(?,?,?) ON CONFLICT(project_id,title) DO UPDATE SET text=excluded.text",(p,title,res))
            event(conn,p,i,"Resolution recorded")
        elif action=="status":
            st=field(b,"status").title()
            if st not in STATUSES or st=="Resolved": raise Invalid("Use resolve to record a resolution")
            conn.execute("UPDATE incidents SET status=? WHERE id=?",(st,i))
            event(conn,p,i,"Status changed to "+st)
        else: event(conn,p,i,redact(field(b,"text",2000)))
    elif action=="documents":
        conn.execute("INSERT INTO documents(project_id,title,text) VALUES(?,?,?) ON CONFLICT(project_id,title) DO UPDATE SET text=excluded.text",(p,field(b,"title"),redact(field(b,"text",80000))))
    elif action=="delete-document":
        if not conn.execute("DELETE FROM documents WHERE project_id=? AND id=?",(p,b.get("id"))).rowcount: raise Invalid("Unknown document",404)
    elif action=="simulate": return {"id":simulate(conn,p,field(b,"scenario"))}
    elif action=="upload-logs":
        lines=field(b,"text",250000).splitlines()
        if len(lines)>2000: raise Invalid("Maximum 2,000 lines")
        svc=field(b,"service")
        for line in lines:
            if line.strip(): record(conn,p,dict(service=svc,kind="log",message=line),"File upload")
        event(conn,p,None,f"Imported {len(lines)} lines")
        return {"count":len(lines)}
    elif action=="read-key":
        key="read_"+secrets.token_urlsafe(32)
        conn.execute("DELETE FROM read_keys WHERE project_id=?",(p,))
        conn.execute("INSERT INTO read_keys VALUES(?,?)",(digest(key),p))
        event(conn,p,None,"Read-only tool key rotated")
        return {"key":key}
    elif action=="keys":
        key="rai_"+secrets.token_urlsafe(32)
        conn.execute("DELETE FROM api_keys WHERE project_id=?",(p,))
        conn.execute("INSERT INTO api_keys VALUES(?,?)",(digest(key),p))
        event(conn,p,None,"Ingestion key rotated")
        return {"key":key}
    else: raise Invalid("Unknown API route",404)
    return {}

def ingest(conn,kind,token,b):
    mapping={"logs":"log","metrics":"metric","traces":"trace","deployments":"deployment","events":"event"}
    if kind not in mapping: raise Invalid("Unknown telemetry type",404)
    key=conn.execute("SELECT project_id FROM api_keys WHERE token=?",(digest(token),)).fetchone()
    if not key: raise Invalid("Invalid ingestion key",401)
    p=key[0]
    limited(conn,f"ingest:{p}",180,60)
    items=b.get("records")
    if not isinstance(items,list) or not 1<=len(items)<=500 or any(not isinstance(r,dict) for r in items): raise Invalid("Send between 1 and 500 records")
    start=conn.execute("SELECT COALESCE(MAX(id),0) FROM records").fetchone()[0]
    n=sum(record(conn,p,dict(r,kind=mapping[kind]),"SDK") for r in items)
    event(conn,p,None,f"Ingested {n} {kind}")
    from .detection import detect_batch
    detected=detect_batch(conn,p,start) if kind=="metrics" and n else []
    return {"accepted":n,"duplicates":len(items)-n,"detected_incidents":detected}
