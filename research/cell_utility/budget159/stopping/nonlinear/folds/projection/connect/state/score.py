"""Require a successful reversed fit before any held-out scores are computed."""
from pathlib import Path
import sys
import json
import numpy as np
from fit import ARMS,HERE,run,select,need,predict,write,sha,fingerprint
from scale import counts


def assess(data,old):
    p,x,role,groups,fits = data
    preds = {k:np.full(len(p.y),-1) for k in ARMS}
    visited = np.zeros(len(p.y),int)
    for ix,arms in fits:
        visited[ix] += 1
        for arm,w in arms.items():
            z = select(x[ix],arm)
            if arm=="bp":
                a,b,c = w
                out = z@a+np.maximum(0,z@b)@c
            else:
                out = predict(z,role[ix],w)
            need(np.all(np.isfinite(out)))
            preds[arm][ix] = out.argmax(axis=1)
    need((visited==1).all() and all((v>=0).all() for v in preds.values()))
    def metrics(ix):
        return {k:counts(v[ix],p.y[ix],groups[ix]) for k,v in preds.items()}
    doc = dict(all=metrics(visited==1),folds=[metrics(ix) for ix,_ in fits],
               sources=[metrics(p.source==j) for j in range(4)],digest={k:fingerprint(v) for k,v in preds.items()})
    good = {k:v==p.y for k,v in preds.items()}
    complete = {k:np.bincount(groups,weights=~v)==0 for k,v in good.items()}
    tasks = []
    for i,t in zip(np.unique(p.group),old["tasks"],strict=True):
        rows = p.group==i
        ids = np.unique(groups[rows])
        need(i==t["index"] and t["trials"]==len(ids) and t["rows"]==int(rows.sum()))
        tasks.append(dict(index=int(i),steps={k:int(v[rows].sum()) for k,v in good.items()},
                          complete={k:int(v[ids].sum()) for k,v in complete.items()}))
    doc["tasks"] = tasks
    def pair(ref,k):
        d = {q:doc["all"]["main"][q]-ref["all"][k][q] for q in ("correct","selected","exact","false_call")}
        d["external"] = doc["sources"][3]["main"]["correct"]-ref["sources"][3][k]["correct"]
        d["original"] = d["correct"]-d["external"]
        d["passes"] = min(d["correct"],d["original"],d["external"])>=0 and min(d["selected"],d["exact"])>0
        for q in ("steps","complete"):
            deltas = [a[q]["main"]-b[q][k] for a,b in zip(tasks,ref["tasks"],strict=True)]
            need(sum(deltas)==d["correct" if q=="steps" else "exact"])
            d[q] = dict(won=sum(v>0 for v in deltas),lost=sum(v<0 for v in deltas),min=min(deltas),max=max(deltas))
        return d
    doc["reference"] = {k:pair(old,k) for k in ("base","main","bp2","bp3")}
    doc["within"] = {k:pair(doc,k) for k in ARMS if k!="main"}
    doc["passes"] = all(z["passes"] for z in [*doc["reference"].values(),doc["within"]["bp"]])
    return doc


if __name__=="__main__":
    root = Path(sys.argv[1]).resolve()
    registry,clock,panels = run(root,True)
    need(json.loads(json.dumps(registry))==json.loads((HERE/"state30.json").read_bytes()))
    ref = json.loads((HERE.parent/"longer/three_eval.json").read_bytes())
    doc = dict(pins={k:sha(HERE/k) for k in ("state30.json","../longer/three_eval.json")})
    for k,panel in panels.items():
        r = doc[k] = assess(panel,ref[k])
        print(k,r["passes"],r["all"]["main"],r["within"]["bp"],flush=True)
    write(root/"state30_eval.json",doc)
    write(root/"state30_repeat.json",clock)
