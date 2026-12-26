"""Separate missing positive training cases from search-space limitations, keeping every row."""
from collections import Counter
import json
from pathlib import Path
import sys
from mixed_fit import data
from mixed_source import HERE,check,digest,roles
from trace_text import predict
from trace_source import rows
from rerank_fit import source


def panel(root,name,which):
    _,meta=source(name)
    labels=meta["model"]["vocabulary"]
    base=root/name
    bucket=base/which
    record=HERE/f"mixed_{name}_{which}.json"
    original=json.loads(record.read_bytes())
    check(all(digest(bucket/k/"items")==original[k] for k in ("free","judge")),"partition")
    words=[w for _,w in rows(bucket/"free/items")]
    y=[set(t) for _,t in rows(bucket/"judge/items")]
    if which=="train":
        flags=roles(words)
        words=[w for w,a in zip(words,flags,strict=True) if a]
        y=[t for t,a in zip(y,flags,strict=True) if a]
    b,p=predict(base/"fit",meta["model"],"free",data(words),[[]]*len(words))
    stats=Counter()
    gains=Counter()
    n=len(b)
    for target,initial,v in zip(y,b,p,strict=True):
        cur=set(initial)
        if cur==target:
            stats["correct"]+=1
            continue
        if not target<=set(labels):
            stats["vocabulary"]+=1
            continue
        if len(cur)>1 or "BookRestaurant" in target-cur:
            stats["guard"]+=1
            continue
        rank=sorted(labels,key=lambda k:(-v[labels.index(k)],k))
        distance=max(rank.index(t) for t in target)+1-len(target)
        stats["reachable"]+=1
        gains[distance]+=1
    check(sum(stats.values())==n and sum(gains.values())==stats["reachable"],"partition of examples")
    eligible=sum(len(x)<2 for x in b)
    if which=="train":
        lock=json.loads((HERE/f"rerank_{name}_a.json").read_bytes())
        check(lock["A"]==n and lock["eligible"]==eligible and
              sum(gains[i] for i in range(3))==lock["heads"]["pair"]["labels"]["1"],"A support")
    else:
        q=json.loads((HERE/f"rerank_{name}.json").read_bytes())["b" if which=="dev" else "c"]
        check(q["summary"]["base"]["correct"]==stats["correct"] and q["inputs"]["eligible"]==eligible,"old")
    return dict(rows=n,eligible=eligible,support=stats,skip=gains)


if __name__=="__main__":
    result={k:{s:panel(Path(sys.argv[1]),k,s) for s in ("train","dev","test")} for k in ("MixATIS","MixSNIPS")}
    print(json.dumps(dict(source=digest(Path(__file__)),panels=result),indent=2,sort_keys=True))
