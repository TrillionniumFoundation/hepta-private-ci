"""Rebuild choices first. Compare retained tasks on steps, tools, and complete demonstrations."""
import json
import sys
from pathlib import Path
import numpy as np
from three import HERE,train,fingerprint,sha,write,require,interactions
from scale import counts


def assess(panel,widths,ref):
    p,group = panel[0][:2]
    predicted = {}
    seen = np.zeros(len(p.y),int)
    for _,_,test,x,params in panel:
        seen[test] += 1
        for key,parm in params.items():
            if key=="bp3":
                w,u,v = parm
                scores = x@w+np.maximum(x@u,0)@v
            else:
                pairs,w = parm
                z = interactions(x,widths,pairs)
                if key=="base":
                    z = np.column_stack([z[:,:2*x.shape[1]//3],z[:,x.shape[1]:]])
                scores = z@w
            require(np.isfinite(scores).all())
            predicted.setdefault(key,np.full(len(group),-1))[test] = scores.argmax(axis=1)
    require((seen==1).all() and all((z>=0).all() for z in predicted.values()))
    def metrics(ix):
        return {k:counts(v[ix],p.y[ix],group[ix]) for k,v in predicted.items()}
    doc = dict(all=metrics(seen==1),sources=[metrics(p.source==i) for i in range(4)],
               folds=[metrics(test) for _,_,test,_,_ in panel],
               digest={k:fingerprint(v) for k,v in predicted.items()})
    def earlier(a,b):
        require(a["base"]==b["main"])
        a["bp2"] = b["bp"]
    for key in ("digest","all"):
        earlier(doc[key],ref[key])
    for key in ("folds","sources"):
        for row,old in zip(doc[key],ref[key],strict=True):
            earlier(row,old)
    tasks = []
    good = {k:v==p.y for k,v in predicted.items()}
    full = {k:np.bincount(group,weights=~z)==0 for k,z in good.items()}
    for i,old in zip(np.unique(p.group),ref["tasks"],strict=True):
        ix = p.group==i
        groups = np.unique(group[ix])
        require(i==old["index"] and ix.sum()==old["rows"] and len(groups)==old["trials"])
        task = dict(index=int(i),rows=old["rows"],trials=len(groups))
        for name,array,mask in (("steps",good,ix),("complete",full,groups)):
            task[name] = {k:int(v[mask].sum()) for k,v in array.items()}
            earlier(task[name],old[name])
        tasks.append(task)
    doc["tasks"] = tasks
    def compare(a,b):
        r = {k:doc["all"][a][k]-doc["all"][b][k] for k in ("correct","exact","selected")}
        ext = doc["sources"][3]
        r["new"] = ext[a]["correct"]-ext[b]["correct"]
        r["original"] = r["correct"]-r["new"]
        r["meets"] = min(r["selected"],r["exact"])>0 and min(r["correct"],r["new"],r["original"])>=0
        for name in ("steps","complete"):
            z = [t[name][a]-t[name][b] for t in tasks]
            r[name] = dict(won=sum(i>0 for i in z),lost=sum(i<0 for i in z),max=max(z),min=min(z))
        return r
    doc["pairs"] = {a:{b:compare(a,b) for b in ("base","bp2","bp3")}
                    for a in ("main","static","linear","rediscover")}
    doc["quality"] = all(r["meets"] for r in doc["pairs"]["main"].values())
    return doc


if __name__=="__main__":
    root,folder = (Path(p).resolve() for p in sys.argv[1:])
    registry,clock,panels,widths = train(root,folder,True)
    require(registry==json.loads((HERE/"three.json").read_bytes()))
    ref = json.loads((HERE.parent/"connect_eval.json").read_bytes())
    report = dict(inputs={k:sha(HERE/k) for k in ("three.json","measure.py","../connect_eval.json")})
    for d,panel in panels.items():
        report[d] = r = assess(panel,widths,ref[d])
        print(d,r["pairs"]["main"],flush=True)
    write(root/"three_eval.json",report)
    write(root/"three_repeat.json",clock)
