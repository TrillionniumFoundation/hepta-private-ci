"""Consume the locked policies on a separately drawn public panel."""
from collections import Counter
from fractions import Fraction as F
from hashlib import sha256
from pathlib import Path
import sys
from time import perf_counter_ns
import numpy as np

from .train import decide,pins,frozen,read,dump,seed_at
from .simulator import (PROB,GROUPS,worlds,derive,key,discrete,use,checked_action)
from .gate import HERE,EPOCH,MEMBERS,HEADER
from ..support import check,LEVELS,integrate,margin,plan

PANEL=32768


def prices(losses,calls,n):
    check(sum(losses.values())==1 and min(losses.values())>=0)
    left=F(1,20)
    amount=F(0)
    for v,m in sorted(losses.items(),reverse=True):
        cut=min(left,m)
        amount+=v*cut
        left-=cut
    check(left==0)
    mean=-sum(v*m for v,m in losses.items())
    return dict(mean=mean,calls=calls,completion=n,cvar=amount*20,
                gain=mean-amount*5-(calls-1)/100)


def summarize(groups,n,arm,p,observed):
    mass=Counter()
    extra=completion=F(0)
    for (c,f,y),count in groups.items():
        if not arm or margin(c,f,LEVELS[abs(arm)-1])<=0:
            continue
        w=F(count,n)
        success=p if arm>0 else 1-p
        off=F(f,100)
        if observed:
            off=F(y<0)
            success=F(y==int(arm>0))
        completed=(1-off)*w
        cost=F(c,800)
        mass[cost]+=w*off
        mass[cost+1]+=completed*(1-success)
        mass[cost-1]+=completed*success
        extra+=w*6
        completion+=completed
    mass[0]+=1-sum(mass.values())
    return prices(mass,1+extra,completion)


def convert(d):
    return {k:float(v) for k,v in d.items()}


def locked():
    history=read(HERE,"history.json")
    check(history["pins"]==pins() and history["seed"]==seed_at(HERE/"history.txt"))
    for name in GROUPS:
        data=history[name]
        frames=[HEADER.pack(EPOCH,j,k) for j,k in zip(MEMBERS,data["counts"],strict=True)]
        rebuilt,_=decide(frames)
        check(all(data[k]==v for k,v in rebuilt.items()))
    return history


def group_score(publics,assets,seed,group,gate):
    ctx,actor,law,_=assets
    p=PROB[GROUPS.index(group)]
    choices=gate["arms"].copy()
    choices["informed"]=4 if p>F(1,2) else -4 if p<F(1,2) else 0
    rng=np.random.default_rng(derive(seed,group+"/outcomes"))
    totals=Counter()
    audit=Counter()
    used=sha256()
    for pub in publics:
        cfg=discrete(pub)
        if cfg is None:
            continue
        c,f,slot=cfg
        # All arms use a common potential reply. Only the evaluation
        # harness may see responses to queries a particular arm did not make.
        levels=[i+1 for i,b in enumerate(LEVELS) if margin(c,f,b)>0]
        if not levels:
            continue
        check(all(plan(pub,LEVELS[i-1])==slot for i in levels))
        o=use(ctx,actor,law,pub,cfg,rng,group,False)
        audit["contexts"]+=1
        if o is None:
            y=-1
            audit["delivery_failures"]+=1
        else:
            symbol,action,success=o
            check(symbol==action)
            checked_action(ctx,pub,slot,symbol,1-symbol,c)
            y=int(success)
            audit["deliveries"]+=1
        totals[c,f,y]+=1
        used.update(bytes([c,f,y+1,slot]))
    out={}
    for i in sorted(set(choices.values())):
        r=summarize(totals,len(publics),i,p,False)
        v=summarize(totals,len(publics),i,p,True)
        if i:
            b=LEVELS[abs(i)-1]
            q=p if i>0 else 1-p
            true=integrate(b,q)
            switch=integrate(b,1-q)
        else:
            true=switch=prices({F(0):F(1)},F(1),F(0))
        out[str(i)]=dict(panel=convert(r),realized=convert(v),product=convert(true),
                         reversed_product=convert(switch))
    primary=choices["primary"]
    r=out[str(primary)]["panel"]
    if group=="uninformative":
        passed=primary==0
    else:
        passed=primary*(2*p-1)>0 and r["gain"]>0 and r["completion"]>=.05
    return dict(choices=choices,distinct=out,passed=passed,checked=dict(audit),
                observations=used.hexdigest())


def run(src,path,folder):
    h=locked()
    fresh=seed_at(HERE/"future.txt")
    check(fresh!=h["seed"])
    impl,_,assets,_=frozen(src,path,False)
    panel=worlds(impl.w,fresh,"service/future",PANEL)
    hashes=[key(p) for p in panel]
    check(len(set(hashes))==PANEL)
    r=dict(seed=fresh,history=sha256((HERE/"history.json").read_bytes()).hexdigest(),
           panel=sha256("".join(hashes).encode()).hexdigest(),cases=PANEL,
           payment=False,production=False)
    for name in GROUPS:
        r[name]=group_score(panel,assets,fresh,name,h[name])
        print(name,r[name]["passed"],flush=True)
    r["passes"]=all(r[name]["passed"] for name in GROUPS)
    dump(folder/"future.json",r)


if __name__=="__main__":
    before=perf_counter_ns()
    run(*map(Path,sys.argv[1:]))
    print(perf_counter_ns()-before)
