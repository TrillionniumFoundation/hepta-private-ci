"""A single, prespecified public physical shard, grouped using observation-only identifiers."""
from basis import HERE,tokens
from partition import SHA,SIZE,URL,validated,pack,digest,check
import json
import urllib.request
from pathlib import Path
from collections import Counter

META=json.loads((HERE.parent/"action_history"/"RESERVED.json").read_bytes())
OBJ=META["holdout"]
HURL="https://huggingface.co/datasets/"+META["repo"]+"/resolve/"+META["revision"]+"/"+OBJ["rfilename"]


def verified(path,new):
    with Path(path).open("rb") as f:
        data=f.read()
    if new:
        check(len(data)==OBJ["size"] and digest(data)==OBJ["lfs"]["sha256"],"holdout bytes")
    else:
        validated(data)
    return data


def fetch(path):
    path=Path(path)
    if path.exists():
        verified(path,True)
        return
    with urllib.request.urlopen(HURL,timeout=180) as r:
        data=r.read(OBJ["size"]+1)
    check(len(data)==OBJ["size"] and digest(data)==OBJ["lfs"]["sha256"],"download mismatch")
    with path.open("xb") as f:
        f.write(data)


def source(path,new):
    import pyarrow as pa
    import pyarrow.parquet as pq
    with pa.BufferReader(verified(path,new)) as f:
        for b in pq.ParquetFile(f).iter_batches(batch_size=32,columns=["episode_id","messages"],use_threads=False):
            yield from b.to_pylist()


def query(row):
    v=[m["content"] for m in row["messages"] if m["role"]=="instruction"]
    return v[0] if len(v)==1 and type(v[0]) is str else ""


def identities(rows):
    for row in rows:
        q=query(row)
        yield row["episode_id"],digest(q.encode()),digest(pack(tokens(q)))


def masks(test,new):
    old=list(identities(source(test,False)))
    check(len(old)==8417,"old rows")
    ids,exact,words=map(set,zip(*old))
    source_ids=list(identities(source(new,True)))
    ep={e for e,_,_ in source_ids}
    de=ids & ep
    dt={e for e,q,_ in source_ids if q in exact}
    dw={e for e,_,w in source_ids if w in words}
    invalid={e for e,q,_ in source_ids if q==digest(b"") or type(e) is not int}
    groups={"all":ep,"unseen_episode":ep-de-invalid,"unseen_instruction":ep-dt-invalid,
            "strict":ep-de-dt-invalid,"strict_norm":ep-de-dt-dw-invalid}
    meta=dict(old_unique_tasks=len(ids),old_unique_requests=len(exact),holdout_rows=len(source_ids),
        holdout_tasks=len(ep),holdout_distinct_requests=len({q for _,q,_ in source_ids}),
        duplicate_task_ids=len(de),tasks_sharing_exact_request=len(dt),tasks_sharing_norm=len(dw),
        overlap_exclusions=len(dt&de),invalid_tasks=len(invalid),retained_tasks={k:len(s) for k,s in groups.items()})
    return groups,meta


if __name__=="__main__":
    import sys
    fetch(sys.argv[1])
