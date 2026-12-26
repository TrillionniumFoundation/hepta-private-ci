"""Lock the dev choices without loading previous test outcomes."""
from pathlib import Path
import json
import sys
import numpy as np
from pathway import dense,need,path,pick,PENALTIES

HERE = Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/"longer"))
from three import (assignment,bytes_sent,connected,extend,fingerprint,interactions,
                   memory,merge,prepare,sha,statistics,tick,write)
from scale import counts


def build(x,widths,channels):
    z = interactions(x,widths,channels)
    d = x.shape[1]//3
    return np.column_stack((z[:,:2*d],z[:,3*d:],z[:,2*d:3*d]))


def fit(z,y,src,h,flip):
    t = tick()
    parts = [statistics(z[src==j],y[src==j]) for j in range(3)]
    g,r = merge(parts)
    u = tick()
    timer = dict(merge=(u-t).tolist())
    both = {}
    for f in ([dense,path] if flip else [path,dense]):
        t = tick()
        both[f] = f(g,r,h)
        timer[f.__name__] = (tick()-t).tolist()
    check = tick()
    errors = []
    sub = []
    for j,(a,b) in enumerate(parts):
        m,n = statistics(z[src!=j],y[src!=j])
        need(np.array_equal(m,g-a) and np.array_equal(n,r-b))
        sub.append([fingerprint(m),fingerprint(n)])
    for w,v in zip(both[path],both[dense],strict=True):
        error = float(np.max(np.abs(w-v)))
        need(error<1.e-9)
        errors.append(error)
    timer["check"] = (tick()-check).tolist()
    lock = dict(weights=[fingerprint(w) for w in both[path]],errors=errors,
                sub=sub,bytes_per_source=bytes_sent(len(g),y.shape[1]))
    return both[path],lock,timer


def train(root,folder,reverse):
    *_,data = prepare(root,folder,False)
    from prefix import WIDTHS
    files = ("PLAN.md","pathway.py","fit.py","score.py","../learn.py","../longer/three.json",
             "../longer/three.py","../longer/design.py","../circuit.py","../../variation/scale.py")
    registry = dict(pins={f:sha(HERE/f) for f in files},penalties=PENALTIES)
    frozen = json.loads((HERE.parent/"longer/three.json").read_bytes())
    clock,panels = {},{}
    for domain,(p,n,bits,_,spec) in data.items():
        stamp = tick()
        identity = np.column_stack((p.source,p.group,p.trial))
        group = np.unique(identity,axis=0,return_inverse=True)[1].ravel()
        previous = memory(bits,identity)
        x = extend(previous,group)
        y = np.eye(len(spec["actions"]))[p.y]
        registry[domain] = []
        clock[domain] = dict(common=(tick()-stamp).tolist(),folds=[])
        for i in range(5):
            phase = assignment(n,i)[p.group]
            tr,dev = ((phase==j)&(p.source<3) for j in [0,1])
            src = p.source[tr]
            _,base,tm = connected(previous[tr],y[tr],src,WIDTHS,None)
            need(json.loads(json.dumps(base))==frozen[domain][i]["base"])
            channels = base["channels"]
            t = tick()
            z = build(x[tr],WIDTHS,channels)
            h = x.shape[1]//3
            u = tick()
            weights,lock,timer = fit(z,y[tr],src,h,(i+int(reverse))%2)
            timer.update(discovery=tm["training"],features=(u-t).tolist())
            v = tick()
            d = build(x[dev],WIDTHS,channels)
            rows = [counts((d@w).argmax(axis=1),p.y[dev],group[dev]) for w in weights]
            chosen = pick(rows)
            timer["selection"] = (tick()-v).tolist()
            timer["with_choice"] = np.sum([timer[k] for k in (
                "discovery","features","merge","path","selection")],axis=0).tolist()
            clock[domain]["folds"].append(timer)
            lock.update(channels=channels,dev=rows,chosen=chosen,discovery_bytes=base["bytes_full"])
            registry[domain].append(lock)
            print(domain,i,chosen,max(lock["errors"]),flush=True)
            if reverse:
                panels.setdefault(domain,[]).append((p,group,phase==2,x[phase==2],channels,weights,chosen))
    return json.loads(json.dumps(registry)),clock,panels,WIDTHS


if __name__=="__main__":
    root,folder = [Path(v).resolve() for v in sys.argv[1:]]
    lock,clock,*_ = train(root,folder,False)
    write(root/"decay.json",lock)
    write(root/"decay_time.json",clock)
