import hashlib
import json
import math
import os
import re
import secrets
import sqlite3
from contextlib import closing
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCENARIOS = {
    "timeout": ("Database connection timeout", "database", "connection acquisition time ms", "pool acquisition timed out"),
    "latency": ("Booking API latency increase", "booking-api", "request latency ms", "request exceeded latency budget"),
    "memory": ("Worker memory growth", "worker", "resident memory MiB", "worker memory high-water mark exceeded"),
    "failure": ("Inventory service unavailable", "inventory", "failed request count", "upstream returned HTTP 503"),
    "deployment": ("Payment errors following deployment", "payment", "HTTP 500 count", "payment endpoint returned HTTP 500"),
}
STATUSES = ("Open","Investigating","Identified","Monitoring","Resolved","Closed")
SEVERITIES = ("Low","Medium","High","Critical")

class Invalid(ValueError):
    def __init__(self, message, status=400):
        super().__init__(message)
        self.status = status

def now():
    return datetime.now(timezone.utc).isoformat(timespec='milliseconds')

def db():
    path = Path(os.environ.get("RESOLVE_DB", ROOT / "var/workspace.sqlite3"))
    path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(path, timeout=10)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys=ON")
    return conn

def rows(conn, sql, *args):
    return [dict(r) for r in conn.execute(sql,args)]

def field(obj, key, limit=160, required=True):
    val = obj.get(key,"")
    if not isinstance(val,str) or len(val)>limit or (required and not val.strip()):
        raise Invalid(f"Invalid {key} (maximum {limit} characters)")
    return val.strip()

def redact(s):
    s=re.sub(r'(?i)(bearer\s+)[\w.+/=:-]+',r'\1[redacted]',s)
    s=re.sub(r'(?i)(["\']?(?:password|passwd|secret|access_token|api[_-]?key|authorization)["\']?\s*[:=]\s*)("[^"]*"|\S+)',r'\1[redacted]',s)
    return re.sub(r'(://)[^/\s:@]+:[^/\s@]+@',r'\1[redacted]@',s)

def digest(s):
    return hashlib.sha256(s.encode()).hexdigest()

def password(raw, salt=None):
    salt = salt or secrets.token_hex(16)
    return salt+"$"+hashlib.scrypt(raw.encode(),salt=bytes.fromhex(salt),n=16384,r=8,p=1).hex()

def incident(conn,project,title,service,severity,stamp=None):
    i=conn.execute("INSERT INTO incidents(project_id,title,service,severity,status,created_at) VALUES(?,?,?,?,'Open',?)",(project,title,service,severity,stamp or now())).lastrowid
    event(conn,project,i,"Incident opened")
    return i

def event(conn,project,i,action):
    conn.execute("INSERT INTO history(project_id,incident_id,action,created_at) VALUES(?,?,?,?)",(project,i,action,now()))

def record(conn,project,r,source,i=None):
    stamp=field(r,"timestamp",64,False) or now()
    try:
        dt=datetime.fromisoformat(stamp.replace("Z","+00:00"))
        if dt.tzinfo is None: dt=dt.replace(tzinfo=timezone.utc)
        stamp=dt.astimezone(timezone.utc).isoformat(timespec='milliseconds')
    except (ValueError,OverflowError): raise Invalid("Use ISO-8601 timestamps")
    val=r.get("value")
    if val is not None and (type(val) not in (float,int) or abs(val)>1e100 or not math.isfinite(val)): raise Invalid("Invalid metric value")
    kind=field(r,"kind",20)
    if kind=="metric" and val is None: raise Invalid("Metric value required")
    args=(project,i,field(r,"service"),kind,redact(field(r,"message",4096)),val,stamp,source,field(r,"event_key",160,False) or None)
    return conn.execute("INSERT INTO records(project_id,incident_id,service,kind,message,value,timestamp,source,event_key) VALUES(?,?,?,?,?,?,?,?,?) ON CONFLICT(project_id,event_key) DO NOTHING",args).rowcount

def simulate(conn,project,scenario):
    if scenario not in SCENARIOS: raise Invalid("Unknown scenario")
    title,svc,metric,log=SCENARIOS[scenario]
    start=datetime.now(timezone.utc)-timedelta(minutes=39)
    i=incident(conn,project,title,svc,"High",(start+timedelta(minutes=28)).isoformat())
    for n in range(40):
        ts=(start+timedelta(minutes=n)).isoformat()
        r=dict(service=svc,kind="metric",timestamp=ts,message=metric,value=3+n%3 if n<28 else (n-26)*8)
        record(conn,project,r,"Controlled simulation",i)
        if n in (28,32,39): record(conn,project,dict(r,kind="log",message=log,value=None),"Controlled simulation",i)
        if scenario=="deployment" and n==27: record(conn,project,dict(r,kind="deployment",message="Demo payment rollout completed",value=None),"Controlled simulation",i)
    return i

def init():
    with closing(db()) as c, c:
        c.execute("PRAGMA journal_mode=WAL")
        c.executescript((ROOT/"backend/schema.sql").read_text())
        c.execute("BEGIN IMMEDIATE")
        if not c.execute("SELECT 1 FROM projects WHERE id=1").fetchone():
            c.execute("INSERT INTO projects(id,name) VALUES(1,'ResolveAI Observatory')")
            for k in SCENARIOS: simulate(c,1,k)
        demo=ROOT/"ml/demo.json"
        if demo.exists() and not c.execute("SELECT 1 FROM records WHERE source='NAB' LIMIT 1").fetchone():
            data=json.loads(demo.read_text())
            i=incident(c,1,data['title'],data['service'],'Medium',data['records'][-1]['timestamp'])
            for r in data['records']: record(c,1,dict(r,service=data['service']),"NAB",i)
        from rag.runbooks import documents
        for doc in documents():
            c.execute("INSERT OR IGNORE INTO documents(project_id,title,text) VALUES(1,?,?)",(doc["title"],doc["text"]))
