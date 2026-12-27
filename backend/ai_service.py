"""Optional authenticated FastAPI worker for installations that isolate model workloads."""
import os
import secrets
from fastapi import Depends, FastAPI, Header, HTTPException
from pydantic import BaseModel, Field
from ml.engine import analyze
from rag.engine import investigate

def authorized(x_internal_token: str = Header(default="")):
    expected=os.getenv("RESOLVE_INTERNAL_TOKEN","")
    if len(expected)<32 or not secrets.compare_digest(x_internal_token,expected):
        raise HTTPException(401,"Internal authorization required")

app=FastAPI(title="ResolveAI inference",dependencies=[Depends(authorized)])
class Series(BaseModel):
    values: list[float]=Field(max_length=5000)
class Snapshot(BaseModel):
    question:str=Field(min_length=1,max_length=1800)
    records:list[dict]=Field(max_length=500)
    documents:list[dict]=Field(max_length=80)
    demo:bool=True

@app.post("/analyze")
def score(series:Series):
    return analyze(series.values)

@app.post("/investigate")
def investigation(snapshot:Snapshot):
    return investigate(snapshot.question,snapshot.records,snapshot.documents,provider="extractive" if snapshot.demo else None)
