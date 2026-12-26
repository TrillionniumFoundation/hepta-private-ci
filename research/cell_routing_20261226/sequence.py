"""How long do frozen students stay on a projected demonstration? No off-path inference."""
from hashlib import sha256
import json
from pathlib import Path
import sys

import numpy as np

from compact import batch, identity
from evaluate_compact import locked
from optimizers import infer
from prefix import BASE, DOMAINS, HERE, TEACHERS, load, require
from projection_limit import ceiling, partition


def summarize(y,pred,spans):
    prefix = []
    size = []
    correct = 0
    for sl in spans:
        equal = y[sl]==pred[sl]
        correct += int(equal.sum())
        wrong = np.flatnonzero(~equal)
        prefix.append(int(wrong[0]) if len(wrong) else len(equal))
        size.append(len(equal))
    return dict(trials=len(size),steps=sum(size),hits=correct,
                first=sum(k>0 for k in prefix),first_three=sum(k>=3 for k in prefix),
                at_least_three=sum(k>=3 for k in size),matched_before_exit=sum(prefix),
                full=sum(a==b for a,b in zip(prefix,size,strict=True)),
                mean_fraction=round(sum(k/n for k,n in zip(prefix,size,strict=True))/len(size),9))


def candidates(weights,d,data,meta):
    with np.load(weights/(d+".npz"),allow_pickle=False) as file:
        m = {name:file[name] for name in file.files}
    require({name:sha256(v.tobytes()).hexdigest() for name,v in m.items()}==meta["digest"],
            "wrong candidate pool")
    out = {"prior":infer(data.x,[m["prior"]])}
    for k in ("direct","head_adam","full_bp"):
        i = meta["methods"][k]["selected"]
        out[k] = infer(data.x,[m[f"{k}_{i}_{j}"] for j in range(3 if k=="full_bp" else 1)])
    return out


def experiment(root,weights,d):
    meta = locked()[d]
    chosen = meta["columns"]
    require(identity(d,chosen)==meta["manifest"],"profile")
    p = load(root,d,("score",))
    order = np.lexsort((np.arange(len(p.y)),p.trial,p.group,p.source))
    ordered = p.subset(order)
    data = batch(p,chosen)
    require(np.array_equal(ordered.y,data.y) and np.array_equal(data.x[:,:64],ordered.x[:,chosen]),
            "alignment")
    outcomes = candidates(weights,d,data,meta)
    spans = list(data.blocks())
    require(len(spans)==16*len(set(data.group)),"attempts with no scored actions")
    for sl in spans:
        require(len(set(ordered.success[sl]))==1,"label")
    by_t = {t:[sl for sl in spans if data.teacher[sl.start]==i] for i,t in enumerate(TEACHERS)}
    by_t["pooled"] = spans
    sequence = {}
    for name,pred in outcomes.items():
        sequence[name] = {}
        for teacher,blocks in by_t.items():
            ok = [sl for sl in blocks if ordered.success[sl.start]]
            sequence[name][teacher] = {
                "all":summarize(data.y,pred,blocks),
                "successful":summarize(data.y,pred,ok)}
    ceilings = {}
    for tag,idx in (("all",np.ones(len(data.y),bool)),("successful",ordered.success)):
        part = data.subset(idx)
        blocks = list(part.blocks())
        raw = ordered.x[idx]
        full,shared,compact = partition(raw),partition(raw[:,:BASE]),partition(part.x)
        # The row order of the first appearance may differ. Compare both partitions.
        pairs = set(zip(full,shared,strict=True))
        require(len(pairs)==len(set(full))==len(set(shared)),"unexpected extra information")
        ceilings[tag] = {"interaction_partition_equals_shared":True}
        for k,vec in (("shared",shared),("compact",compact)):
            ceilings[tag][k] = ceiling(vec,part.y,blocks)
            ceilings[tag][k+"_with_teacher"] = ceiling(vec,part.y,blocks,part.teacher)
        b = ceilings[tag]["compact"]
        for name,v in sequence.items():
            r = v["pooled"][tag]
            require(r["full"]<=b["maximum_full"] and r["hits"]<=b["rows"]-b["minimum_misses"],
                    "ceiling violation")
    return {"sequence":sequence,"ceilings":ceilings}


if __name__=="__main__":
    r = {d:experiment(Path(sys.argv[1]),Path(sys.argv[2]),d) for d in DOMAINS}
    r["code"] = {f:sha256((HERE/f).read_bytes()).hexdigest()
                 for f in ("sequence.py","projection_limit.py","ROUND5_PLAN.md")}
    print(json.dumps(r,sort_keys=True,indent=2))
