"""Metric-only benchmark over official RE2 and RE3 telemetry, with known injection time."""
import argparse
import json
from collections import defaultdict
from statistics import mean
from pathlib import Path

def rank(frame,injection):
    scores=defaultdict(list)
    for col in frame.columns:
        if col=="time" or "_" not in col: continue
        pre=frame.loc[frame.time<injection,col].dropna()
        post=frame.loc[frame.time>=injection,col].dropna()
        if len(pre)<5 or len(post)<3: continue
        baseline=float(pre.median());scale=max(float((pre-baseline).abs().median())*1.4826,abs(baseline)*.01,.000001)
        scores[col.split("_",1)[0]].append(min(abs(float(post.median())-baseline)/scale,1000))
    return sorted(scores,key=lambda s:(-mean(sorted(scores[s],reverse=True)[:3]),s))

def evaluate(mode):
    import pandas as pd
    from huggingface_hub import HfApi,hf_hub_download
    repo="phamquiluan/RCAEval";revision=HfApi().dataset_info(repo).sha
    def fetch(path): return hf_hub_download(repo,repo_type="dataset",revision=revision,filename=path)
    index=pd.read_parquet(fetch("cases.parquet"))
    eligible=index[index.suite.str.lower().isin(["re2","re3"])].sort_values("case")
    selected=eligible.groupby("dataset").head({"quick":1,"standard":5,"full":len(index)}[mode])
    ranks=[]
    for item in selected.to_dict("records"):
        order=rank(pd.read_parquet(fetch(item["case"]+"/metrics.parquet")),int(item["inject_time"]))
        label=item["root_cause_service"]
        ranks.append(order.index(label)+1 if label in order else None)
    if not ranks: raise ValueError("No matching RCAEval cases")
    return {"revision":revision,"cases":len(ranks),"top1":mean(r==1 for r in ranks),"top3":mean(r is not None and r<=3 for r in ranks),"mrr":mean(1/r if r else 0 for r in ranks),"ranks":ranks}
if __name__=="__main__":
    parser=argparse.ArgumentParser();parser.add_argument("--mode",choices=["quick","standard","full"],default="quick")
    report=evaluate(parser.parse_args().mode)
    (Path(__file__).parent/"reports/rcaeval.json").write_text(json.dumps(report,indent=2))
