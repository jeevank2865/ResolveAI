"""Project-local hybrid passage search. No cross-tenant corpus or shared result cache."""
import math
import os
import re
from collections import Counter, defaultdict
from functools import lru_cache
from .ingestion import chunks, redact

STOP = set("a an and are as at be by can did do does for from had has have how i in into is it its of on or our should that the their then there these this to was were what when where which why will with would after started investigate explain check fix my we show me about".split())
ALIASES = {
    "database": ["db", "sql", "postgres", "postgresql", "mongo", "mongodb"],
    "latency": ["slow", "slower", "delayed", "response_time"],
    "memory": ["oom", "oomkilled", "rss", "heap"],
    "deployment": ["rollout", "deploy", "release", "revision"],
    "timeout": ["timedout", "timeouts", "etimedout"],
    "unavailable": ["down", "refused", "econnrefused"],
    "throttling": ["429", "quota", "throttled"],
    "disk": ["enospc", "filesystem", "inodes"],
    "queue": ["backlog", "lag", "consumer"],
}
CANON = {word: key for key, words in ALIASES.items() for word in [key, *words]}
def tokenize(text):
    return [w for w in re.findall(r"[a-z0-9_]+", text.lower()) if w not in STOP]
def canonical(tokens):
    return [CANON.get(t, t) for t in tokens]

def corpus(records, documents):
    """Caller supplies only authorized data; stable keys identify passages within each source."""
    passages, seen = [], set()
    for doc in documents:
        source_id = str(doc.get("id", ""))
        title = redact(str(doc.get("title") or "Document"))
        for index, content in enumerate(chunks(redact(str(doc.get("text") or "")))):
            key = (source_id, content)
            if not source_id or key in seen:
                continue
            seen.add(key)
            passages.append(dict(source_id=source_id, chunk=index, kind="document", title=title, excerpt=content, timestamp="", service=str(doc.get("service") or "")))
    for record in records:
        source_id = str(record.get("id", ""))
        if not source_id:
            continue
        service = redact(str(record.get("service") or ""))
        kind = str(record.get("kind") or "event")
        msg = redact(str(record.get("message") or ""))
        if record.get("value") is not None:
            msg += (" · " if msg else "") + str(record["value"])
        if msg:
            passages.append(dict(source_id=source_id, chunk=0, kind=kind, title=f"{service} {kind}".strip(), excerpt=msg[:1150], timestamp=str(record.get("timestamp") or ""), service=service))
    return passages

@lru_cache(maxsize=1)
def _reranker(path):
    from sentence_transformers import CrossEncoder
    return CrossEncoder(path, local_files_only=True)

def _cosine(a, b):
    norm = math.sqrt(sum(v*v for v in a.values()) * sum(v*v for v in b.values()))
    return sum(v*b.get(t, 0) for t, v in a.items()) / norm if norm else 0

def search(question, passages, mode="hybrid", k=6, *, service=None, kind=None):
    if mode not in {"bm25", "vector", "hybrid", "rerank", "graph"}:
        raise ValueError("Unknown retrieval mode")
    if not isinstance(k, int) or not 1 <= k <= 50:
        raise ValueError("Top K must be between 1 and 50")
    passages = [p for p in passages if (not service or p["service"] == service) and (not kind or p["kind"] == kind)]
    if not passages:
        return []
    texts = [p["title"] + " " + p["excerpt"] for p in passages]
    terms = [tokenize(t) for t in texts]
    bags = [Counter(t) for t in terms]
    df = Counter(t for bag in bags for t in bag)
    n = len(terms)
    avg = sum(map(len, terms)) / n or 1
    query = tokenize(question)
    if not query:
        return []
    bm25 = [sum(math.log1p((n-df[t]+0.5)/(df[t]+0.5))*freq[t]*2.2 /
                 (freq[t]+1.2*(0.25+0.75*len(toks)/avg)) for t in set(query) if freq[t])
            for toks, freq in zip(terms, bags)]
    # Sparse cosine fallback uses synonym-normalized TF-IDF. Learned embeddings are opt-in.
    canon = [Counter(canonical(t)) for t in terms]
    cdf = Counter(t for bag in canon for t in bag)
    def vector(bag):
        return {t:(1+math.log(v))*(math.log((n+1)/(cdf[t]+1))+1) for t,v in bag.items()}
    qvec = vector(Counter(canonical(query)))
    encoder = os.getenv("RESOLVEAI_EMBEDDING_PATH")
    if encoder and mode != "bm25":
        from .dense import encode
        vectors = encode([question, *texts], encoder)
        similarity = [float(v @ vectors[0]) for v in vectors[1:]]
        vector_cutoff = float(os.getenv("RESOLVEAI_VECTOR_MIN", "0.35"))
    else:
        similarity = [_cosine(qvec, vector(b)) for b in canon]
        vector_cutoff = 0.0
    def ordered(scores, threshold):
        return sorted((i for i,s in enumerate(scores) if s > threshold), key=lambda i: (-scores[i], i))
    lex, vec = ordered(bm25, 0), ordered(similarity, vector_cutoff)
    if mode == "bm25":
        ranking = lex
    elif mode == "vector":
        ranking = vec
    else:
        fusion = defaultdict(float)
        for ranking_in in (lex, vec):
            for rank, index in enumerate(ranking_in, 1):
                fusion[index] += 1/(60+rank)
        ranking = sorted(fusion, key=lambda i:(-fusion[i], -similarity[i], i))
        if mode == "rerank" and ranking:
            front = ranking[:max(20,k)]
            path = os.getenv("RESOLVEAI_RERANKER_PATH")
            if path:
                values = _reranker(path).predict([(question,texts[i]) for i in front])
                ranking = [i for _,i in sorted(zip(values, front),key=lambda pair:-pair[0])]
            else:
                # Deterministic phrase-overlap reranker; never labeled a cross-encoder.
                pairs = set(zip(canonical(query),canonical(query)[1:]))
                def rank_key(i):
                    tokens = canonical(terms[i])
                    adjacent = set(zip(tokens,tokens[1:]))
                    return -(fusion[i]+0.015*len(pairs & adjacent))
                ranking = sorted(front,key=rank_key)
        if mode == "graph" and ranking:
            # Two-hop graph traversal: query hit -> observed service -> other telemetry.
            connected = {passages[i]["service"] for i in ranking[:3] if passages[i]["service"]}
            neighbors = [i for i,p in enumerate(passages) if p["service"] in connected and i not in fusion]
            for i in ranking:
                if passages[i]["service"] in connected:
                    fusion[i] += 0.003
            ranking = sorted(ranking,key=lambda i:-fusion[i]) + neighbors
    return [dict(passages[i]) for i in ranking[:k]]
