"""Causal feedback of previous actions. The transcript stays fixed when actions differ."""
import json
from pathlib import Path
import sys
import numpy as np
from threadpoolctl import threadpool_limits
from .source import need,K,get
from .anchor import dataset,FIRST,old_only,score
from .fit import SEEDS,bp,bias,digest,hidden,stats,ridge,merge
from .score import group,HERE
from .stream import measured,fresh

DIRECT = ("joint","plain","masked","latent","suffix")
JOBS = (*DIRECT,"bp","masked_bp")
ALL = ("closed",*JOBS)


def prepare(x,prev,seen,mode):
    need(len(prev)==len(x)==len(seen) and np.all((0<=prev)&(prev<=K)))
    u = x.astype(float,copy=True)
    u[:,:K+1] = 0
    idx = np.flatnonzero(prev<K)
    u[idx,prev[idx]] = 1
    if mode=="bp":
        return u,None
    full = mode in ("joint","plain","suffix")
    z = u[:,:32].copy() if full else None
    u[:,0] += u[:,FIRST:K].sum(axis=1)
    u[:,FIRST:K] = 0
    if mode=="masked":
        z = u[:,:32].copy()
    return u,(np.column_stack((z,seen if full else np.zeros(len(x)))) if z is not None else None)


def design(u,z,b):
    h = hidden(u,b)
    return h if z is None else bias(np.column_stack((h[:,:-1],z)))


def history(y,o):
    prev = np.roll(y,1)
    prev[o[:-1]] = K
    # A previous new action contributes at the following decision only and later.
    count = np.cumsum((prev>=FIRST)&(prev<K))
    seen = count>np.repeat(count[o[:-1]],np.diff(o))
    return prev,seen


def batch(data,mode):
    x,y,o = data
    prev,seen = history(y,o)
    u,z = prepare(x,prev,seen,mode)
    return u,z,seen


def matrices(data,b,mode):
    u,z,seen = batch(data,mode)
    h = design(u,z,b)
    y = data[1]
    moments = [stats(h,y)]
    if mode=="suffix":
        moments.append(stats(h[seen],y[seen]))
    return moments


def combine(sources):
    parts = [merge(a) for a in zip(*sources,strict=True)]
    for g,c in parts:
        need(0<g[-1,-1]<2**26 and np.isfinite(g).all())
        need(np.array_equal(c[-1].sum(),g[-1,-1]))
    return parts


def weights(parts):
    return tuple(ridge(*a) for a in parts)


def decide(model,mode,u,z,seen):
    b,w,*more = model
    h = design(u,z,b)
    q = h@w
    if mode=="suffix":
        q[seen] = h[seen]@more[0]
    if mode in DIRECT and mode!="plain":
        q[:,FIRST:] *= 4
    return q[:,:(FIRST if mode=="closed" else K)].argmax(axis=1)


def teacher(model,mode,data):
    return decide(model,mode,*batch(data,mode))


def loop(model,mode,x,o):
    # Accepts no reference labels, including through the history slots.
    need(np.all(x[:,:K+1]==0) and o[0]==0 and o[-1]==len(x) and np.all(np.diff(o)>0))
    out = np.full(len(x),K,dtype=np.int64)
    prev = np.full(len(o)-1,K,dtype=np.int64)
    seen = np.zeros(len(prev),dtype=bool)
    for t in range(int(np.max(np.diff(o)))):
        row = np.flatnonzero(o[:-1]+t<o[1:])
        i = o[row]+t
        u,z = prepare(x[i],prev[row],seen[row],mode)
        out[i] = decide(model,mode,u,z,seen[row])
        prev[row] = out[i]
        seen[row] |= out[i]>=FIRST
    need(np.all(out<K))
    return out


def table(y,p,o):
    z = [group(y,p,o),old_only(y,o)]
    for j in range(FIRST,K):
        for v in (y==j, (p==j)&(y==j), (p==j)&(y!=j)):
            z.append(np.add.reduceat(v.astype(int),o[:-1]))
    return np.column_stack(z)


def compare(data,observed,predicted):
    x,y,o = data
    def first(p):
        return np.minimum.reduceat(np.where(p!=y,np.arange(len(y)),len(y)),o[:-1])
    fail = first(observed)
    need(np.array_equal(first(predicted),fail))
    prefix = np.arange(len(y))<=np.repeat(fail,np.diff(o))
    need(np.array_equal(observed[prefix],predicted[prefix]))
    a,b = table(y,observed,o),table(y,predicted,o)
    need(np.array_equal(a[:,0],b[:,0]))
    return a,b,np.add.reduceat((observed!=predicted).astype(int),o[:-1])


def aggregate(rows):
    a,b,d = map(np.concatenate,zip(*rows,strict=True))
    return dict(observed=score(a),feedback=score(b),changed=int(d.sum()),
                affected=int((d>0).sum()))


def collect(root):
    prior,_,panels = dataset(root)
    blocks = {}
    for i in range(8,20):
        a = get(root,i)
        x,y,o = a["x"],a["y"][:,0].astype(np.int64),a["offset"]
        need(np.max(y)<K and np.all(x[:,:K+1]==0))
        ((old,ref,old_o),mask) = panels[min(16,i)][max(i-16,0)]
        need(np.array_equal(y,ref) and np.array_equal(o,old_o))
        need(np.array_equal(batch((x,y,o),"masked_bp")[0],old))
        blocks[i] = ((x,y,o),mask)
    return prior,blocks


def run(prior,blocks,seed):
    base,t0 = measured(lambda:bp(prior,seed))
    models = {k:base for k in ALL}
    sources = {k:[] for k in DIRECT}
    fits = {k:[] for k in JOBS}
    costs = {k:[] for k in ALL}
    ids = {}
    rows = {k:[] for k in ALL}
    ref = json.loads((HERE/"anchor.json").read_bytes())["records"][str(seed)]["batches"]
    for i in range(8,20):
        data,mask = blocks[i]
        x,y,o = data
        if i<=16:
            ids[i] = {k:digest(v) for k,v in models.items()}
            need(ids[i]["closed"]==ref[str(i)]["closed"]["digest"])
            need(ids[i]["masked_bp"]==ref[str(i)]["once"]["digest"])
        for k,p in models.items():
            mode = k if i>8 else "closed"
            observed,ta = measured(lambda:teacher(p,mode,data))
            predicted,tb = measured(lambda:loop(p,mode,x,o))
            a,b,d = compare(data,observed,predicted)
            rows[k].append((a[mask],b[mask],d[mask]))
            costs[k].append([ta,tb])
        if i>=16:
            continue
        start = (seed+i)%len(JOBS)
        for k in JOBS[start:]+JOBS[:start]:
            def update():
                if k not in DIRECT:
                    u,_,_ = batch(data,k)
                    return fresh(models[k],(u,y),seed,i,epochs=1)
                bank = sources[k]
                bank.append(matrices(data,base[0],k))
                return (base[0],*weights(combine(bank)))
            models[k],t = measured(update)
            fits[k].append(t)
        for k,parts in sources.items():
            f,r = combine(parts),combine(parts[::-1])
            for u,v in zip(f,r,strict=True):
                need(all(np.array_equal(a,b) for a,b in zip(u,v,strict=True)))
            need(digest((base[0],*weights(r)))==digest(models[k]))
    result = {k:dict(start=aggregate(v[:1]),rolling=aggregate(v[1:8]),end=aggregate(v[8:]))
              for k,v in rows.items()}
    for k,other in [("closed","closed"),("masked_bp","once")]:
        check = result[k]["end"]["observed"]
        need(all(value==ref["16"][other][key] for key,value in check.items()))
    prior_count = result["closed"]["end"]["feedback"]["legacy"]["complete"]
    a,b = [result[k]["end"]["feedback"] for k in ("joint","bp")]
    total = {k:np.sum(v,axis=0).tolist() for k,v in fits.items()}
    checks = dict(protected=prior_count-a["legacy"]["complete"]<=41,
                  covered=min(a["correct"])>0,actions=sum(a["correct"])>sum(b["correct"]),
                  whole=a["all"]["complete"]>b["all"]["complete"])
    faster = total["joint"][0]<total["bp"][0]
    detail = dict(common=t0,fit=fits,predict=costs,total=total,faster=faster,
                  passed=faster and all(checks.values()))
    return dict(scores=result,checks=checks,digests=ids),detail


def experiment(root):
    (prior,blocks),shared = measured(lambda:collect(root))
    all_rows,clocks = {},dict(shared=shared)
    for seed in SEEDS:
        all_rows[seed],clocks[str(seed)] = run(prior,blocks,seed)
        print("checked",seed,file=sys.stderr,flush=True)
    return all_rows,clocks


if __name__=="__main__":
    with threadpool_limits(limits=1):
        r,c = experiment(Path(sys.argv[1]))
    Path(sys.argv[2]).write_text(json.dumps(c,sort_keys=True,separators=(",",":"))+"\n")
    print(json.dumps(r,sort_keys=True,separators=(",",":")))
