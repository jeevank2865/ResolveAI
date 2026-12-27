"""Project-authorized read-only investigation tools, shared with the MCP transport."""
from .store import *
NAMES=("search_incidents","retrieve_logs","retrieve_metrics","search_knowledge_base","get_service_health","get_incident_timeline","get_model_explanation")

def query(conn,p,name,args):
    if name not in NAMES: raise Invalid("Unknown tool")
    term=field(args,"query",200,False)
    like="%"+term.replace("!","!!").replace("%","!%").replace("_","!_")+"%"
    if name=="search_incidents":
        return rows(conn,"SELECT id,title,severity,status,service FROM incidents WHERE project_id=? AND title LIKE ? ESCAPE '!' ORDER BY id DESC LIMIT 50",p,like)
    if name=="search_knowledge_base":
        return rows(conn,"SELECT id,title,substr(text,1,600) AS excerpt FROM documents WHERE project_id=? AND (title LIKE ? ESCAPE '!' OR text LIKE ? ESCAPE '!') ORDER BY id DESC LIMIT 30",p,like,like)
    if name in ("retrieve_logs","retrieve_metrics"):
        return rows(conn,"SELECT id,service,timestamp,message,value FROM records WHERE project_id=? AND kind=? AND service LIKE ? ESCAPE '!' ORDER BY timestamp DESC LIMIT 100",p,"metric" if name=="retrieve_metrics" else "log",like)
    if name=="get_service_health":
        return rows(conn,"SELECT service,COUNT(*) AS observations,MAX(timestamp) AS last_observed FROM records WHERE project_id=? AND service LIKE ? ESCAPE '!' GROUP BY service ORDER BY service LIMIT 100",p,like)
    i=args.get("incident_id")
    if type(i) is not int: raise Invalid("Integer incident_id required")
    if name=="get_incident_timeline":
        return rows(conn,"SELECT action,created_at FROM history WHERE project_id=? AND incident_id=? ORDER BY id LIMIT 200",p,i)
    return [json.loads(r[0]) for r in conn.execute("SELECT explanation FROM detections WHERE project_id=? AND incident_id=? ORDER BY id DESC LIMIT 5",(p,i))]
