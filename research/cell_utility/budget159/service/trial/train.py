"""Local count updates and gated decisions. No test seed enters this module."""
from collections import Counter
from hashlib import sha256
import math
from pathlib import Path
from statistics import median
import sys
from time import perf_counter_ns as now

from ...terminal.feedback.trace import frozen,read,dump,seed_at
from ..support import check
from .gate import (N,EPOCH,MEMBERS,Window,Pool,HEADER,direction,HERE,thresholds)
from .simulator import GROUPS,population

FILES=("PLAN.md","gate.py","critical.json","simulator.py","train.py","score.py",
       "test_trial.py","../support.py","../power.py")


def pins():
    return {p:sha256((HERE/p).read_bytes()).hexdigest() for p in FILES}


def shard(source,model,dest,j):
    w,_,(ctx,actor,law,_),_=frozen(source,model,False)
    seed=seed_at(HERE/"history.txt")
    for group in GROUPS:
        before=now()
        tag=group+"/node/"+str(j)
        result=population(ctx,actor,law,w.w,seed,tag,j,group,Window(j))
        result.update(node=j,seed=seed,pins=pins(),group=group,wall_ns=now()-before)
        dump(dest/(group+"-"+str(j)+".json"),result)
        print(group,j,flush=True)


def bp(n,k,steps):
    # Full-batch binary logistic loss gradient using its sufficient statistic.
    logit=0.
    for _ in range(steps):
        logit-=4*(1/(1+math.exp(-logit))-k/n)
    return 1/(1+math.exp(-logit))


def direct(n,k):
    return k/n


def compare(n,k):
    # Same input, no frame decoding charged here. Include quantization.
    fits={"direct":lambda:direct(n,k)}
    for q in (1,8,32,128):
        fits["bp"+str(q)]=lambda q=q:bp(n,k,q)
    result={}
    perf={name:[] for name in fits}
    for name,fit in fits.items():
        p=fit()
        count=round(n*p)
        result[name]=dict(correct=count,q24=round(2**24*p),decision=direction(n,count))
    for i in range(12):
        for name in (list(fits) if i%2 else list(reversed(fits))):
            f=fits[name]
            start=now()
            for _ in range(1024):
                x=round(n*f())
            elapsed=now()-start
            check(x==result[name]["correct"])
            if i>=2:
                perf[name].append(elapsed/1024)
    return result,{k:median(v) for k,v in perf.items()}


def decide(frames):
    def pool():
        ctrl=Pool(MEMBERS)
        for f in frames:
            ctrl.receive(f)
        return ctrl
    ready=pool()
    n=N*len(MEMBERS)
    k=sum(ready.items.values())
    fits,cost=compare(n,k)
    primary=ready.use(ready.produce())
    sign=1 if 2*k>=n else -1
    arms=dict(primary=primary,stop=0,same=4,majority=4*sign,
              single=direction(N,ready.items[0]),
              pointwise=ready.use(ready.produce("pointwise")),
              narrow=sign if primary else 0)
    arms.update({s:r["decision"] for s,r in fits.items()})
    check(arms["direct"]==primary)
    for j in MEMBERS:
        p=pool()
        old=p.produce()
        p.revoke(j)
        try:
            p.use(old)
        except ValueError:
            pass
        else:
            raise ValueError("old decision remained live")
        new=p.use(p.produce())
        check(new==direction(n-N,k-ready.items[j]))
        arms["without_"+str(j)]=new
    return dict(n=n,k=k,arms=arms,fits=fits,logical_bytes=sum(map(len,frames))),cost


def combine(folder):
    seed=seed_at(HERE/"history.txt")
    result=dict(seed=seed,pins=pins(),epoch=EPOCH,network=False,production=False)
    all_times={}
    thresholds()
    seen=set()
    for group in GROUPS:
        docs=[read(folder,group+"-"+str(j)+".json") for j in MEMBERS]
        frames=[]
        for j,z in enumerate(docs):
            check(z["seed"]==seed and z["group"]==group and z["node"]==j and z["pins"]==pins())
            check(z["tasks"] not in seen)
            seen.add(z["tasks"])
            frame=bytes.fromhex(z["frame"])
            check(HEADER.unpack(frame)[:2]==(EPOCH,j))
            frames.append(frame)
        row,t=decide(frames)
        row["usage"]=dict(sum((Counter(d["usage"]) for d in docs),Counter()))
        row["tasks"]=[d["tasks"] for d in docs]
        row["counts"]=[HEADER.unpack(f)[2] for f in frames]
        check(row["usage"]["submitted"]==row["n"] and sum(row["counts"])==row["k"])
        result[group]=row
        all_times[group]=dict(per_fit_ns=t,node_wall_ns=[z["wall_ns"] for z in docs])
    dump(folder/"history.json",result)
    dump(folder/"times.json",all_times)


if __name__=="__main__":
    if len(sys.argv)==2:
        combine(Path(sys.argv[1]))
    else:
        shard(*map(Path,sys.argv[1:4]),int(sys.argv[4]))
