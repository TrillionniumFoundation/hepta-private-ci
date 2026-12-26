"""Train on public demonstration prefixes. Save choices before reading off test scores."""
import json
from pathlib import Path
import sys
import numpy as np
from circuit import bytes_sent,channels,choose,memory,merge,model,require,statistics

HERE = Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/"variation"))
from represent import assignment,fingerprint,prepare,sha,tick,write


def bp(x,y,source,dev):
    from optimizers import adam_steps,loss_grad
    t = tick()
    old = source<2
    w = model(*statistics(x[old],y[old]))
    initial = [w,np.random.default_rng(528).normal(0,.1,(len(w),64)),np.zeros((64,y.shape[1]))]
    candidates,steps,times = [],[],[]
    for j,params in adam_steps(initial,lambda p:loss_grad(x,y,p)[1]):
        times.append((tick()-t).tolist())
        steps.append(j)
        candidates.append([p.copy() for p in params])
    wall = tick()
    hits = [int(np.sum((dev[0]@a+np.maximum(dev[0]@u,0)@v).argmax(axis=1)==dev[1]))
            for a,u,v in candidates]
    best = np.argmax(hits)
    params = candidates[best]
    timing = dict(until=times[best],all=times[-1],validation=(tick()-wall).tolist())
    return params,dict(steps=steps,chosen=steps[best],hits=hits,weights=list(map(fingerprint,params))),timing


def plain(x,y):
    t = tick()
    w = model(*statistics(x,y))
    return w,dict(weights=fingerprint(w)),(tick()-t).tolist()


def connected(x,y,src,widths,keys,expected=3):
    t = tick()
    z,names = channels(x,widths,keys)
    built = tick()
    require(set(src)==set(range(expected)))
    stats = [statistics(z[src==i],y[src==i]) for i in range(expected)]
    agg = merge(stats)
    combined = tick()
    selection,trace,w = choose(*agg,x.shape[1])
    end = tick()
    # Validate *after* charging discovery. Remove each source without adding the penalty twice.
    for i,(g,r) in enumerate(stats):
        fresh = statistics(z[src!=i],y[src!=i])
        require(np.array_equal(agg[0]-g,fresh[0]) and np.array_equal(agg[1]-r,fresh[1]))
    require(np.array_equal(w,model(*statistics(z[:,selection],y))))
    removed = [fingerprint(agg[0]-g) for g,_ in stats]
    warm = tick()
    prefix = [statistics(z[src==i][:,selection],y[src==i]) for i in range(expected-1)]
    prefix = merge(prefix)
    online = tick()
    addition = statistics(z[src==expected-1][:,selection],y[src==expected-1])
    result = model(*merge([prefix,addition]))
    until = tick()
    require(np.array_equal(result,w))
    digest = dict(channels=[names[q["index"]] for q in trace],trace=trace,
                  width=z.shape[1],active=len(selection),weights=fingerprint(w),excluded=removed,
                  bytes_full=bytes_sent(z.shape[1],y.shape[1]),bytes_active=bytes_sent(len(w),y.shape[1]))
    timing = dict(features=(built-t).tolist(),combined=(combined-built).tolist(),
                  select=(end-combined).tolist(),training=(end-t).tolist(),
                  prefix=(online-warm).tolist(),addition=(until-online).tolist())
    return (selection,w),digest,timing


def train(root,folder,reverse):
    net,q,a,b,data = prepare(root,folder,False)
    from prefix import WIDTHS
    pins = ["PLAN.md","circuit.py","test_circuit.py","learn.py","../variation/var_features.json"]
    choices = dict(inputs={k:sha(HERE/k) for k in pins})
    trained,clock = {},{}
    for domain,(p,n,bits,modes,spec) in data.items():
        t = tick()
        identity = np.column_stack((p.source,p.group,p.trial))
        x = memory(bits,identity)
        labels = np.eye(len(spec["actions"]))[p.y]
        width = x.shape[1]//2
        keys,h = modes["vocab"]
        clock[domain] = dict(common=(tick()-t).tolist(),folds=[])
        choices[domain] = []
        models = []
        for k in range(5):
            phase = assignment(n,k)[p.group]
            tr = (phase==0)&(p.source<3)
            dev = (phase==1)&(p.source<3)
            xf,yf,sf = x[tr],labels[tr],p.source[tr]
            old = sf<2
            timers,params,record = {},{},{}
            order = ("current","memory","main","plus","prior","bp")
            for name in order if (k+int(reverse))%2==0 else order[::-1]:
                if name=="bp":
                    answer = bp(xf.astype(float),yf,sf,(x[dev].astype(float),p.y[dev]))
                elif name in ("current","memory"):
                    answer = plain(xf[:,:width] if name=="current" else xf,yf)
                elif name=="prior":
                    answer = connected(xf[old],yf[old],sf[old],WIDTHS,None,2)
                else:
                    answer = connected(xf,yf,sf,WIDTHS,keys[tr] if name=="plus" else None)
                params[name],record[name],timers[name] = answer
            choices[domain].append(dict(counts=np.bincount(sf).tolist(),dev=int(dev.sum()),methods=record))
            clock[domain]["folds"].append(timers)
            models.append((phase==2,params))
            print(domain,k,record["main"]["channels"],record["bp"]["chosen"],flush=True)
        trained[domain] = (p,x,keys,h,spec["actions"],identity,models)
    return json.loads(json.dumps(choices)),clock,trained,net,WIDTHS


if __name__=="__main__":
    root,folder = map(lambda path:Path(path).resolve(),sys.argv[1:])
    doc,clock,*_ = train(root,folder,False)
    write(root/"connect.json",doc)
    write(root/"connect_time.json",clock)
