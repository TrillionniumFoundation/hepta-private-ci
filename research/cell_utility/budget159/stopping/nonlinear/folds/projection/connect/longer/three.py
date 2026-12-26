"""Fit models on fixed task folds. Keep all timing separate from validation and scoring."""
import sys
from pathlib import Path
import json
import numpy as np
from design import PAIRS,STATIC,extend,interactions,require

HERE = Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent))
from learn import (assignment,bp,bytes_sent,choose,connected,fingerprint,memory,merge,model,
                   prepare,sha,statistics,tick,write)


def direct(x,y,src,widths,pairs,discover=False):
    t = tick()
    z = interactions(x,widths,pairs)
    done = tick()
    stats = [statistics(z[src==i],y[src==i]) for i in range(3)]
    g,r = merge(stats)
    merged = tick()
    if discover:
        selection,trace,w = choose(g,r,x.shape[1])
        locked = [pairs[q["index"]] for q in trace]
    else:
        selection = list(range(z.shape[1]))
        trace = []
        w = model(g,r)
        locked = pairs
    end = tick()
    final = interactions(x,widths,locked)
    require(np.array_equal(z[:,selection],final))
    require(np.array_equal(w,model(*statistics(final,y))))
    removed = []
    for i,(a,b) in enumerate(stats):
        # Accumulate in chunks for an independent reconstruction, with no sample from i.
        keep = np.flatnonzero(src!=i)
        u,v = merge([statistics(z[ids],y[ids]) for ids in np.array_split(keep,2)])
        require(np.array_equal(g-a,u) and np.array_equal(r-b,v))
        removed.append([fingerprint(u),fingerprint(v)])
    return (locked,w),dict(weights=fingerprint(w),channels=locked,trace=trace,without=removed,
                    input=z.shape[1],active=len(w),bytes_full=bytes_sent(z.shape[1],y.shape[1]),
                    bytes_active=bytes_sent(len(w),y.shape[1])),dict(features=(done-t).tolist(),
                    statistics=(merged-done).tolist(),solve=(end-merged).tolist(),training=(end-t).tolist())


def train(root,folder,reverse):
    *_,data = prepare(root,folder,False)
    from prefix import WIDTHS
    names = ("PLAN.md","design.py","three.py","../connect.json","../learn.py","../circuit.py")
    registry = dict(pins={k:sha(HERE/k) for k in names})
    frozen = json.loads((HERE.parent/"connect.json").read_bytes())
    clock,panels = {},{}
    for d,(p,n,bits,_,spec) in data.items():
        stamp = tick()
        identity = np.column_stack((p.source,p.group,p.trial))
        groups = np.unique(identity,axis=0,return_inverse=True)[1].ravel()
        previous = memory(bits,identity)
        x = extend(previous,groups)
        y = np.eye(len(spec["actions"]))[p.y]
        registry[d] = []
        clock[d] = dict(common=(tick()-stamp).tolist(),folds=[])
        for k in range(5):
            phase = assignment(n,k)[p.group]
            train,dev = ((phase==i)&(p.source<3) for i in (0,1))
            q,v,s = x[train],y[train],p.source[train]
            old = frozen[d][k]["methods"]["main"]
            known = [tuple(z) for z in old["channels"]]
            timers,rec,params = {},{},{}
            order = ["base","linear","static","main","rediscover","bp3"]
            for key in order[::-1] if (k+int(reverse))%2 else order:
                if key=="base":
                    result = connected(previous[train],v,s,WIDTHS,None)
                    require(json.loads(json.dumps(result[1]))==old)
                    result = ((known,result[0][1]),result[1],result[2])
                elif key=="bp3":
                    result = bp(q.astype(float),v,s,(x[dev].astype(float),p.y[dev]))
                else:
                    pairs = dict(main=known,static=STATIC,linear=[],rediscover=PAIRS)[key]
                    result = direct(q,v,s,WIDTHS,pairs,key=="rediscover")
                params[key],rec[key],timers[key] = result
            timers["main"]["both"] = (np.array(timers["main"]["training"])+timers["base"]["training"]).tolist()
            registry[d].append(rec)
            clock[d]["folds"].append(timers)
            print(d,k,rec["rediscover"]["channels"],rec["bp3"]["chosen"],flush=True)
            if reverse:
                panels.setdefault(d,[]).append((p,groups,phase==2,x[phase==2],params))
    return json.loads(json.dumps(registry)),clock,panels,WIDTHS


if __name__=="__main__":
    root,folder = (Path(z).resolve() for z in sys.argv[1:])
    registry,clock,*_ = train(root,folder,False)
    write(root/"three.json",registry)
    write(root/"three_time.json",clock)
