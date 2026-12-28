"""Offline audit. A separate prefix-sum implementation checks every issued decision."""
from hashlib import sha256
import json
from pathlib import Path
import sys

import numpy as np

from fashion import save
from trace_freeze import N, source
from trace_stream import CUT, FREEZE, LAGS, Q, inputs
from writers import ensure, identity


def cumulative(v):
    return np.concatenate((np.zeros(1,dtype=v.dtype),v.cumsum()))


def audit(rows,x,y,delay,index):
    q,c,v = [np.array(x[k],dtype=np.int64) for k in ("raw","g2","view")]
    p,w = rows[:,index:index+2].T
    dx = c-q
    dy = Q*y-q
    t = np.arange(N)
    available = np.maximum(0,t+1-delay)
    levels = [t>=0] if index==1 else [v==i for i in range(4)]
    bound = dict(ridge=0.0,stability=0.0,delay=0.0,rounding=N*17/(8*Q))
    oracle = 0.0
    best = []
    for group in levels:
        g = t[group]
        h = available[group]
        a = Q**2+cumulative(dx**2*group)
        b = Q**2//2+cumulative(dx*dy*group)
        clipped = np.clip(b[h],0,a[h])
        denom = a[h]//(1<<18)
        ref = (Q*(clipped//(1<<18))+denom//2)//denom
        ensure(np.array_equal(w[group],ref),"delayed alpha")
        ensure(np.array_equal(p[group],q[group]+(ref*dx[group]+Q//2)//Q),"prediction")
        # Bound the exact no-delay solution versus the lagged solution using only
        # features of still pending examples, without using their correctness.
        delta = cumulative(abs(dx)*group)
        width = np.minimum(1.0,(delta[g]-delta[h])*Q/a[g])
        current = np.clip(b[g]/a[g],0,1)
        ensure((np.abs(current-clipped/a[h])<=width+1e-14).all(),"lag envelope")
        bound["delay"] += float((2*abs(dx[group])/Q*width).sum())
        residual = (dy[group]-current*dx[group])/Q
        bound["stability"] += float(((residual*dx[group])**2/a[g+1]).sum())
        u = float(np.clip((b[-1]-Q**2//2)/(a[-1]-Q**2),0,1)) if a[-1]>Q**2 else .5
        best.append(u)
        bound["ridge"] += (u-.5)**2
        oracle += float((((dy[group]-u*dx[group])/Q)**2).sum())
    loss = float(((p-Q*y)**2).sum()/Q**2)
    upper = sum(bound.values())
    ensure(loss-oracle<=upper+1e-10,"regret")
    return dict(comparator_weights=best,comparator=oracle/N,observed=loss/N,
                regret=loss-oracle,upper_bound=upper,parts=bound,states=len(levels),
                state_bytes=24*len(levels),updates=3*N,predictions=N,
                mean_weight=float(w.mean()/Q),nonzero_deltas=int((dx!=0).sum()),
                changed_from_raw=int((p!=q).sum()),changed_from_child=int((p!=c).sum()))


def score(rows,stream,y,lag):
    q,c,v,k = [np.array(stream[n]) for n in ("raw","g2","view","votes")]
    values = {n:np.array(stream[n]) for n in ("raw","initial","g1","g2")}
    values.update(equal=(q+c+1)//2,empirical=rows[:,0],shared=rows[:,1],private=rows[:,3])
    h = np.maximum(0,np.arange(N)+1-lag)
    for key in np.unique(8*v+k):
        g = 8*v+k==key
        a = 16+cumulative(g.astype(np.int64))[h[g]]
        b = 16*q[g]+Q*cumulative(y*g)[h[g]]
        ensure(np.array_equal((b+a//2)//a,rows[g,0]),"empirical")
    stats = {n:audit(rows,stream,y,lag,i) for n,i in (("shared",1),("private",3))}
    blocks,means = {},{}
    for name,p in values.items():
        costs = (p-Q*y)**2
        blocks[name] = np.add.reduceat(costs,np.arange(0,N,288)).tolist()
        means[name] = float(costs.sum()/(N*Q**2))
    diff = {k:[a-b for a,b in zip(s,blocks["shared"],strict=True)] for k,s in blocks.items()
            if k!="shared"}
    return dict(correct=int(y.sum()),means=means,shared_wins=all(sum(s)>0 for s in diff.values()),
                paired_groups={k:sum(j>0 for j in s) for k,s in diff.items()},
                blocks=blocks,statistics=stats,digest=identity(rows))


def verify(root,data,folder):
    streams = inputs(root)
    raw = [(folder/k).read_bytes() for k in ("prefix.json","final.json")]
    ids = [sha256(v).hexdigest() for v in raw]
    first,last = map(json.loads,raw)
    ensure(last["parent"]==ids[0] and first["freeze"]==last["freeze"]==FREEZE,"chain")
    truth = np.loadtxt(source(data,"tes"),delimiter=",",dtype=np.int64,usecols=(16,))
    out = {}
    for b,x in streams.items():
        y = (np.array(x["guess"])==truth).astype(np.int64)
        for lag in LAGS:
            key = f"{b}_{lag}"
            old,end = [s["sessions"][key] for s in (first,last)]
            ensure(old["rows"]==end["rows"][:CUT] and len(old["rows"])==old["issued"]==CUT,"resume")
            ensure(old["pending"]==list(range(CUT-lag,CUT)) and old["settled"]==CUT-lag,"queue")
            ensure(end["issued"]==end["settled"]==len(end["rows"])==N and not end["pending"],"final")
            for s in (old,end):
                stop = s["settled"]
                for i in range(5):
                    keys = np.arange(stop)
                    if i:
                        keys = keys[np.array(x["view"])[:stop]==i-1]
                    q = np.array(x["raw"])[keys]
                    d = np.array(x["g2"])[keys]-q
                    e = d*(Q*y[keys]-q)
                    ensure(s["states"][i]==[Q**2+(d*d).sum(),Q**2//2+e[e>0].sum(),-e[e<0].sum()],
                           "checkpoint")
            out[key] = score(np.array(end["rows"]),x,y,lag)
    adds,mixes = [first[k]+last[k] for k in ("adds","mixes")]
    ensure(mixes==2*N*len(out) and adds==3*mixes,"native bill")
    return dict(freeze=FREEZE,ids=ids,passed=all(out[f"{k}_16"]["shared_wins"] for k in streams),
                streams=out,cut=CUT,pending=sum(LAGS)*2,mixes=mixes,adds=adds)


if __name__=="__main__":
    doc = verify(*map(Path,sys.argv[1:4]))
    save(Path(sys.argv[4]),doc)
    print(doc["passed"],doc["mixes"],doc["adds"])
    for key,r in doc["streams"].items():
        print(key,{k:round(v,6) for k,v in r["means"].items()})
