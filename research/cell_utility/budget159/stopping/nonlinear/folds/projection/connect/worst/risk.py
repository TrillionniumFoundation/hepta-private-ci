"""Freeze the channel dictionary. Reweight within each trial, never across test groups."""
import json
from pathlib import Path
import sys
import numpy as np
from minimax import optimize

HERE = Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent))
from learn import assignment,channels,fingerprint,memory,model,prepare,require,sha,statistics,tick,write


def designs(root,folder):
    _,_,_,_,data = prepare(root,folder,False)
    from prefix import WIDTHS
    frozen = json.loads((HERE.parent/"connect.json").read_bytes())
    for domain,(p,n,bits,_,spec) in data.items():
        identity = np.column_stack((p.source,p.group,p.trial))
        group = np.unique(identity,axis=0,return_inverse=True)[1].ravel()
        x = memory(bits,identity)
        z,names = channels(x,WIDTHS,None)
        y = np.eye(len(spec["actions"]))[p.y]
        for k in range(5):
            phase = assignment(n,k)[p.group]
            tr = (phase==0)&(p.source<3)
            locked = frozen[domain][k]["methods"]["main"]
            parts = [r["index"] for r in locked["trace"]]
            require([list(names[i]) for i in parts]==locked["channels"])
            cols = list(range(x.shape[1]))+[x.shape[1]+16*i+j for i in parts for j in range(16)]
            full = np.ascontiguousarray(z[:,cols],dtype=float)
            w = model(*statistics(full[tr],y[tr]))
            require(fingerprint(w)==locked["weights"] and len(cols)==locked["active"])
            yield domain,k,p,group,phase==2,full,w,(full[tr],y[tr],group[tr])


def fit(root,folder,reverse=False):
    inputs = ["PLAN.md","risk.py","minimax.py","../connect.json","../circuit.py","../learn.py"]
    registry = dict(pins={f:sha(HERE/f) for f in inputs})
    timing,panels = {},{}
    for domain,k,p,group,keep,full,w,dataset in designs(root,folder):
        summary,duration,params = {},{},dict(main=w)
        order = [25,50,100]
        for rate in order[::-1] if (k+int(reverse))%2 else order:
            t = tick()
            mean,worst,line = optimize(*dataset,rate/100)
            duration[str(rate)] = (tick()-t).tolist()
            for key,matrix in (("mean",mean),("max",worst)):
                params[key+str(rate)] = matrix
                line[key] = fingerprint(matrix)
            summary[str(rate)] = line
        print(domain,k,[(i,round(v["gap"],2),v["iteration"]) for i,v in summary.items()],flush=True)
        registry.setdefault(domain,[]).append(summary)
        timing.setdefault(domain,[]).append(duration)
        if reverse:
            panels.setdefault(domain,[]).append((p,group,keep,full[keep],params))
    return registry,timing,panels


if __name__=="__main__":
    root,folder = (Path(p).resolve() for p in sys.argv[1:])
    doc,clock,_ = fit(root,folder)
    write(root/"risk.json",doc)
    write(root/"risk_time.json",clock)
