from contextlib import closing
import json
from .store import ROOT,rows,field
from rag.retrieval import search,corpus

def compare(conn,project,question):
    from time import perf_counter
    docs=rows(conn,"SELECT id,title,text FROM documents WHERE project_id=? ORDER BY id DESC LIMIT 80",project)
    records=rows(conn,"SELECT * FROM records WHERE project_id=? ORDER BY timestamp DESC LIMIT 200",project)
    passages=corpus(records,docs)
    result={}
    for mode in ("bm25","vector","hybrid","rerank","graph"):
        t=perf_counter()
        selected=search(question,passages,mode,3)
        result[mode]={"latency_ms":round((perf_counter()-t)*1000,2),"passages":selected}
    return result

def published():
    result={}
    for name,path in [("sparse","rag/evaluation.json"),("dense","rag/dense_evaluation.json"),("model","ml/reports/evaluation.json")]:
        if (ROOT/path).exists():
            data=json.loads((ROOT/path).read_text())
            result[name]=data if name=="model" else {k:v["averages"] for k,v in data["results"].items()}
    return result
