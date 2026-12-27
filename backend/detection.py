from .store import *
from ml.engine import analyze

def detect_batch(conn,p,from_id):
    series=rows(conn,"SELECT DISTINCT service,message FROM records WHERE project_id=? AND kind='metric' AND id>?",p,from_id)
    detected=[]
    for s in series:
        svc,label=s["service"],s["message"]
        values=rows(conn,"SELECT id,timestamp,value FROM records WHERE project_id=? AND service=? AND kind='metric' AND message=? ORDER BY timestamp DESC,id DESC LIMIT 25",p,svc,label)
        if not values or values[0]["id"]<=from_id: continue
        result=analyze([r["value"] for r in reversed(values)])
        if not result.get("anomaly"): continue
        title=f"Anomaly in {label}"[:160]
        existing=conn.execute("SELECT id FROM incidents WHERE project_id=? AND service=? AND title=? AND status NOT IN ('Closed','Resolved') ORDER BY id DESC LIMIT 1",(p,svc,title)).fetchone()
        i=existing[0] if existing else incident(conn,p,title,svc,"Medium",values[0]["timestamp"])
        conn.execute("INSERT INTO detections(project_id,record_id,incident_id,explanation) VALUES(?,?,?,?)",(p,values[0]["id"],i,json.dumps(result)))
        detected.append(i)
    return detected
