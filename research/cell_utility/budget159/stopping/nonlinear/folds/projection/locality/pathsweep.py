"""Use every saved cross-fitted weight, including the calibrated full-vocabulary shift."""
from pathlib import Path
import sys
import json
import numpy as np
from ray import bound,possible

HERE = Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/"variation"))
from fit import assignment,need,sha,study,tick,write
from trial import pretrained


def check(root,folder):
    train,cost,data,model = study(root,folder)
    need(train==json.loads((HERE.parent/"variation/var_train.json").read_bytes()))
    _,_,a,b = pretrained(folder)
    files = ("pathsweep.py","ray.py","rank.py","PLAN.md","../variation/var_train.json")
    report = dict(pins={k:sha(HERE/k) for k in files})
    clock = {}
    for dom,(p,n,_,modes,ids,parts) in data.items():
        x,h = modes["vocab"]
        report[dom],clock[dom] = [],[]
        for k,models in enumerate(parts):
            mask = assignment(n,k)[p.group]==2
            y = p.y[mask]
            group = np.column_stack((p.source,p.group,p.trial))[mask]
            groups = np.unique(group,axis=0,return_inverse=True)[1].ravel()
            # Deduplicate using both states, preserving exact row values for each calculation.
            pair,index = np.unique(np.column_stack((x[mask],h[mask])),axis=0,return_inverse=True)
            first = np.split(pair,[x.shape[1]],axis=1)
            row = dict(rows=len(y),trials=int(groups.max()+1),unique=len(pair),
                       tools=int(np.sum(y>0)))
            timing = {}
            for m in ("direct","bp"):
                start = tick()
                delta = models["vocab"][m][1]
                t,items = bound(a[64:],b[64:],delta,model.unembed,1)
                active = possible(*first,delta,model.unembed,ids,t)[index.ravel()]
                keep = active[np.arange(len(y)),y]
                row[m] = dict(scale=str(t),upper=float(t),witnesses=items,
                        any_menu=int(active.any(axis=1).sum()),
                        correct=int(keep.sum()),tools=int(np.sum(keep&(y>0))),
                        exact=int(np.sum(np.bincount(groups,weights=~keep)==0)))
                timing[m] = (tick()-start).tolist()
                print(dom,k,m,float(t),row[m]["any_menu"],row[m]["correct"],flush=True)
            report[dom].append(row)
            clock[dom].append(timing)
    return report,clock


if __name__=="__main__":
    root,folder = map(lambda v:Path(v).resolve(),sys.argv[1:])
    report,clock = check(root,folder)
    write(root/"rays.json",report)
    write(root/"rays_time.json",clock)
