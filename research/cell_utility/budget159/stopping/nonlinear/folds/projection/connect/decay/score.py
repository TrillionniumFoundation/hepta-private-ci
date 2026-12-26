"""Score the frozen validation rule and every penalty on disjoint task folds."""
import json
import sys
from pathlib import Path
import numpy as np
from fit import HERE,build,counts,fingerprint,need,sha,train,write,PENALTIES


def assess(panel,widths,old):
    p,groups = panel[0][:2]
    out = {}
    used = np.zeros(len(groups),int)
    for _,_,ix,x,channels,weights,chosen in panel:
        used[ix] += 1
        z = build(x,widths,channels)
        for j,w in enumerate(weights):
            scores = z@w
            need(np.isfinite(scores).all())
            pred = scores.argmax(axis=1)
            for name in ["p"+str(j)]+[k for k,v in chosen.items() if v==j]:
                out.setdefault(name,np.full(len(ix),-1))[ix] = pred
    need((used==1).all() and all((v>=0).all() for v in out.values()))
    need(len(out)==len(PENALTIES)+2)
    def metrics(ix):
        return {k:counts(v[ix],p.y[ix],groups[ix]) for k,v in out.items()}
    doc = dict(all=metrics(used==1),sources=[metrics(p.source==j) for j in range(4)],
               folds=[metrics(e[2]) for e in panel],digest={k:fingerprint(v) for k,v in out.items()})
    def compare(a,b):
        need(a["p0"]==b["base"] and a["p6"]==b["main"])
    for name in ["all","digest"]:
        compare(doc[name],old[name])
    for name in ["folds","sources"]:
        for x,y in zip(doc[name],old[name],strict=True):
            compare(x,y)
    good = {k:v==p.y for k,v in out.items()}
    complete = {k:np.bincount(groups,weights=~v)==0 for k,v in good.items()}
    tasks = []
    for i,b in zip(np.unique(p.group),old["tasks"],strict=True):
        ix = p.group==i
        ids = np.unique(groups[ix])
        need(i==b["index"] and ix.sum()==b["rows"] and len(ids)==b["trials"])
        rec = dict(index=int(i))
        for tag,values,t in (("steps",good,ix),("complete",complete,ids)):
            rec[tag] = {k:int(v[t].sum()) for k,v in values.items()}
            compare(rec[tag],b[tag])
        tasks.append(rec)
    def gap(a,b):
        r = {k:doc["all"][a][k]-old["all"][b][k] for k in ("correct","selected","exact")}
        r["external"] = doc["sources"][3][a]["correct"]-old["sources"][3][b]["correct"]
        r["original"] = r["correct"]-r["external"]
        r["pass"] = min(r["correct"],r["original"],r["external"])>=0 and min(r["selected"],r["exact"])>0
        for tag in ("steps","complete"):
            ds = [m[tag][a]-n[tag][b] for m,n in zip(tasks,old["tasks"],strict=True)]
            need(sum(ds)==r["correct" if tag=="steps" else "exact"])
            r[tag] = dict(won=sum(v>0 for v in ds),lost=sum(v<0 for v in ds),low=min(ds),high=max(ds))
        return r
    doc["tasks"] = tasks
    doc["gaps"] = {a:{b:gap(a,b) for b in ("base","main","bp2","bp3")} for a in out}
    doc["passes"] = all(r["pass"] for r in doc["gaps"]["main"].values())
    return doc


if __name__=="__main__":
    root,folder = [Path(v).resolve() for v in sys.argv[1:]]
    registry,clock,panels,widths = train(root,folder,True)
    need(registry==json.loads((HERE/"decay.json").read_bytes()))
    ref = json.loads((HERE.parent/"longer/three_eval.json").read_bytes())
    doc = dict(pins={k:sha(HERE/k) for k in ("decay.json","../longer/three_eval.json")})
    for k,panel in panels.items():
        doc[k] = r = assess(panel,widths,ref[k])
        print(k,r["passes"],r["all"]["main"],flush=True)
    write(root/"decay_eval.json",doc)
    write(root/"decay_repeat.json",clock)
