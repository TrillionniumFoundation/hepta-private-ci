"""A single model per request. Every table lookup below is made before the first free signal."""
from itertools import combinations,product
from pathlib import Path
import os
import time
import json
import numpy as np

from demand_plans import PRICES,FITS,prepare,outcomes,read,require,dump,digest,check_sources,Price,U,V,BASE
from demand_eval import apply,scores
from grid_stream import groups

ACTIONS=("decline","send","buy","optional")
BANK=("balanced","optimal","always")
SUPPORTS=[k for k in range(1,8)]


def match(m):
    return (4*(m//2)+m%2,4*(m//2)+m%2+2,24+m)


def flatten(data,m):
    rows=match(m)
    require(len({(FITS[i][0],FITS[i][1],FITS[i][3])for i in rows})==1,"comparable")
    return np.stack([data[k][:,i]for k in ACTIONS for i in rows],1)


def sample(s,y,w,controls):
    a=scores(Price(s,y,w,"recursive"),controls)
    return np.stack([flatten(a,m)for m in range(12)])


def assign(mask,static=False):
    return [i for i in range(6 if static else 12)if mask & (1<<(i%3))]


def readout(a,r):
    return a[np.arange(6),r]


def score(a,r):
    return float(readout(a,r).mean())


def entry(a,r):
    row=list(map(int,r))
    return dict(route=row,value=score(a,row),models=len({i%3 for i in row}))


def threshold(a,options):
    best=None
    for i in options:
        for j in options:
            for time in range(7):
                r=[i]*time+[j]*(6-time)
                v=score(a,r)
                if best is None or v>best["value"]+1.e-14:
                    best=entry(a,r)
    return best


def route(a,options):
    j=np.array(options)[a[:,options].argmax(1)]
    return entry(a,j)


def optimize(a):
    options={}
    for mask in SUPPORTS:
        flexible=assign(mask)
        static=assign(mask,True)
        fixed=int(flexible[np.argmax(a[:,flexible].mean(0))])
        options[str(mask)]=dict(static=route(a,static),flex=route(a,flexible),
                                fixed=entry(a,[fixed]*6),switch=threshold(a,flexible),
                                static_switch=threshold(a,static))
    return options


def best(table,size,name):
    candidates=[q[name]for k,q in table.items()if int(k).bit_count()<=size]
    return max(candidates,key=lambda z:(z["value"],-z["models"]))


def search(changes,available):
    # Finite search. Keep per-law suffix maxima as upper values, even if they
    # come from different routes. Account for every pruned complete plan.
    n,h,k=changes.shape
    require(n==6 and k>0,"tree")
    choices=[]
    for t in range(n):
        candidates=sorted(available,key=lambda j:(-changes[t,j].mean(),j))
        saved=[]
        for c in candidates:
            if not any((changes[t,b]>=changes[t,c]).all() for b in saved):
                saved.append(c)
        choices.append(saved)
    size=np.ones(n+1,dtype=int)
    top=np.zeros((n+1,k))
    for t in reversed(range(n)):
        size[t]=len(choices[t])*size[t+1]
        top[t]=top[t+1]+np.max(changes[t,choices[t]],0)
    first=[row[0]for row in choices]
    opt=float(readout(changes,first).sum(0).min())
    winner=first
    pruned=visited=0
    certificate=-np.inf
    def branch(t,tot,r):
        nonlocal opt,winner,pruned,visited,certificate
        if t==n:
            visited+=1
            v=float(tot.min())
            if v>opt:
                opt,winner=v,r
            return
        for j in choices[t]:
            new=tot+changes[t,j]
            cap=float((new+top[t+1]).min())+1.e-13
            if cap<opt:
                pruned+=int(size[t+1])
                certificate=max(certificate,cap)
            else:
                branch(t+1,new,r+[j])
    branch(0,np.zeros(k),[])
    require(visited+pruned==size[0] and
            abs(readout(changes,winner).sum(0).min()-opt)<2.e-13 and
            certificate<=opt+1.e-13,"exhaustion")
    return dict(route=winner,minimum=opt,upper=max(opt,certificate)+2.e-13,
                evaluated=visited,pruned=pruned,dominated=len(available)**6-int(size[0]),widths=list(map(len,choices)))


def complete(a,loo):
    table=optimize(a)
    top={}
    for k in (1,2,3):
        t={name:best(table,k,name)for name in ("static","flex","fixed","switch","static_switch")}
        ref=t["static"]
        changes=(loo-readout(loo,ref["route"])[:,None])/6.
        checks={}
        for mask in SUPPORTS:
            if mask.bit_count()==k:
                checks[str(mask)]=search(changes,assign(mask))
        best_case=max(checks.values(),key=lambda x:x["minimum"])
        require(best_case["minimum"]>=-2.e-13,"static fallback")
        selected=best_case["route"] if best_case["minimum"]>1.e-10 else ref["route"]
        t["robust"]=entry(a,selected)
        t["worst"]=float(readout(changes,selected).sum(0).min())
        t["diagnostics"]=checks
        top[str(k)]=t
    return dict(subsets=table,top=top)


def run(root):
    start=time.monotonic()
    dest=Path("tariff-plans.json")
    require(not dest.exists(),"new")
    names=("TARIFF.md","tariff.py","grid_stream.py","demand-plans.json","demand-train.json",
           "demand_eval.py","demand_plans.py","optional_motion.py")
    hashes={k:digest(k)for k in names}
    code,train,states=prepare()
    g=groups(root)
    s,y,*_=outcomes(code,train,states,train)
    controls,lost=apply(read(names[3]),s)
    require(not any(lost),"support")
    full=sample(s,y,np.full(len(g),1./len(g)),controls)
    expected=read(names[4])["values"]
    original=np.stack([flatten({k:np.asarray(v)[:,:,0]for k,v in expected.items()},m)for m in range(12)])
    error=float(abs(full-original).max())
    require(error<2.e-12,"reference")
    leave=[]
    for i in range(20):
        w=(g!=i).astype(float)
        leave.append(sample(s,y,w/w.sum(),controls))
    table=U(np.stack(leave,-1),BASE)
    reports=[complete(U(full[i],BASE),table[i])for i in range(12)]
    require(all(digest(k)==v for k,v in hashes.items()),"fixed")
    dump(dest,dict(sources=hashes,error=error,reports=reports,actions=ACTIONS,models=BANK,
                   fees=PRICES,seconds=time.monotonic()-start))
    print("plans",len(reports),error,time.monotonic()-start)


if __name__=="__main__":
    run(Path(os.environ["GRID_ROOT"]))
