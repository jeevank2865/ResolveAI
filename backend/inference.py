import json
import os
from urllib.request import Request,urlopen
from .store import Invalid
from rag.engine import investigate

def run(question,records,documents,demo):
    endpoint=os.getenv("RESOLVE_AI_URL")
    if not endpoint: return investigate(question,records,documents,provider="extractive" if demo else None)
    token=os.getenv("RESOLVE_INTERNAL_TOKEN","")
    if len(token)<32: raise Invalid("Internal inference token is missing",503)
    request=Request(endpoint.rstrip("/")+"/investigate",data=json.dumps(dict(question=question,records=records,documents=documents,demo=demo)).encode(),headers={"X-Internal-Token":token,"Content-Type":"application/json"})
    try:
        with urlopen(request,timeout=50) as response: return json.load(response)
    except OSError: raise Invalid("Inference service unavailable",503)
