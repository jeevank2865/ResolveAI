"""Content-addressed embedding cache shared by public sources and query vectors."""
from functools import lru_cache
from pathlib import Path
import hashlib
import os
import sqlite3
from contextlib import closing

@lru_cache(maxsize=1)
def model(path):
    from sentence_transformers import SentenceTransformer
    return SentenceTransformer(path,local_files_only=True,device="cpu")

def encode(texts,path):
    import numpy as np
    directory=Path(os.getenv("RESOLVE_VECTOR_DIR",Path(__file__).resolve().parents[1]/"var"))
    directory.mkdir(exist_ok=True,parents=True)
    namespace=os.getenv("RESOLVEAI_EMBEDDING_REVISION",Path(path).resolve().name)
    keys=[hashlib.sha256((namespace+"\0"+t).encode()).hexdigest() for t in texts]
    with closing(sqlite3.connect(directory/"vectors.sqlite3",timeout=15)) as c,c:
        c.execute("CREATE TABLE IF NOT EXISTS vectors(key TEXT PRIMARY KEY,dimension INTEGER NOT NULL,data BLOB NOT NULL)")
        vectors={}
        for j in range(0,len(keys),400):
            batch=keys[j:j+400]
            for key,dim,blob in c.execute("SELECT * FROM vectors WHERE key IN ("+",".join("?"*len(batch))+")",batch):
                arr=np.frombuffer(blob,dtype="<f4")
                if len(arr)==dim: vectors[key]=arr
        missing={k:t for k,t in zip(keys,texts) if k not in vectors}
        if missing:
            encoder=model(path)
            values=encoder.encode(list(missing.values()),batch_size=32,normalize_embeddings=True,show_progress_bar=False)
            for k,row in zip(missing,values):
                vec=np.asarray(row,dtype="<f4")
                if vec.ndim!=1 or vec.size!=encoder.get_sentence_embedding_dimension() or not np.isfinite(vec).all(): raise ValueError("Invalid encoder output")
                vectors[k]=vec
                c.execute("INSERT OR REPLACE INTO vectors VALUES(?,?,?)",(k,vec.size,vec.tobytes()))
        return [vectors[k] for k in keys]
