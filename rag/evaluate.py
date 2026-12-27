"""Run python -m rag.evaluate --output rag/evaluation.json from the project root."""
import argparse
import json
import math
import statistics
import time
from pathlib import Path
from .retrieval import corpus, search
from .runbooks import documents

def evaluate(k=3):
    queries = json.loads(Path(__file__).with_name("reference_questions.json").read_text())
    candidates = corpus([], documents())
    results = {}
    for mode in ("bm25", "vector", "hybrid", "rerank", "graph"):
        scores = []
        for query in queries:
            start=time.perf_counter_ns()
            retrieved = search(query["q"], candidates, mode, k)
            elapsed = (time.perf_counter_ns()-start)/1e6
            ids = [p["source_id"] for p in retrieved]
            truth = set(query["relevant"])
            hit_ranks = [i for i,doc in enumerate(ids,1) if doc in truth]
            ideal = sum(1/math.log2(i+1) for i in range(1,min(k,len(truth))+1))
            scores.append({"query":query["q"], "returned":ids, "recall_at_k":len(hit_ranks)/len(truth),
                           "precision_at_k":len(hit_ranks)/k, "reciprocal_rank":1/hit_ranks[0] if hit_ranks else 0,
                           "ndcg_at_k":sum(1/math.log2(i+1) for i in hit_ranks)/ideal, "latency_ms":elapsed})
        results[mode]={"averages":{key:round(statistics.mean(row[key] for row in scores),5)
                                    for key in ("recall_at_k","precision_at_k","reciprocal_rank","ndcg_at_k","latency_ms")},
                       "queries":scores}
    return {"queries":len(queries),"documents":len(candidates),"top_k":k,"dataset":"Original developer-authored reference questions with document-level relevance judgments","results":results}
if __name__ == "__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("--output", type=Path)
    args=parser.parse_args()
    report=evaluate()
    if args.output:
        args.output.write_text(json.dumps(report,indent=2)+"\n")
    print(json.dumps({k:v["averages"] for k,v in report["results"].items()},indent=2))
