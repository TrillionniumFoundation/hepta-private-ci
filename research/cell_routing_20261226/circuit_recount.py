"""Independent single-dispatch thresholds and matched old-gate controls."""
from pathlib import Path
import sys

import numpy as np

from massive_data import checked
from massive_panel import body,digest,require
from pooled_replay import scale
from reserve_check import feasible,read,tab
from reserve_trial import arrays

BIDS="c48eb028b22e192674254c2a91c8a99c9eb73660b8015d71b652413f0ba4e160"


def enumerate_cuts(events,old,ok,score):
    base=events[:,old].sum(axis=1)
    best=None
    for t in [None,*np.unique(score[ok])]:
        accept=np.zeros_like(ok) if t is None else ok&(score>=t)
        delta=events[:,accept].sum(axis=1)-base
        a,x,b,y,r,z=map(int,delta)
        if max(x,y,r,z)>0:
            continue
        key=(min(a,b),a+b,-z,-r,-x-y,-int(accept.sum()))
        if best is None or best[0]<key:
            best=(key,None if t is None else float(t))
    return best[1],max(0,best[0][0])


def rebuild(data,x,y):
    # Each service contributes just one maximum. The independent pooled
    # implementation computes a single 150-column matrix and partitions it.
    origin=np.add.reduce(data["x"],axis=0)/len(data["x"])
    q=scale(x-origin)
    t=scale(data["x"]-origin)
    names=scale(data["p"]-origin)
    proto=[]
    near=[]
    for c in range(len(names)):
        group=t[data["y"]==c]
        proto.append(names[c]+group.sum(axis=0))
        near.append((q@group.T).max(axis=1))
    pooled=(q@scale(np.stack(proto)).T+np.stack(near,axis=1))*.5
    rows=[]
    old=[]
    local=[]
    raw=[]
    for menu in data["menu"]:
        events,gate,f,_=read(data,menu,x,y)
        rows.append(events)
        old.append(gate)
        local.append(f["blend"])
        raw.append(f["original"])
    return np.array(rows),np.column_stack(old),dict(
        pooled=np.stack([pooled[:,m].max(axis=1) for m in data["menu"]],axis=1),
        local=np.column_stack(local),raw=np.column_stack(raw))


def result(rows,old,decisions):
    part=[]
    total=np.zeros(6,dtype=np.int64)
    won=[]
    for i,events in enumerate(rows):
        now=events[:,decisions[:,i]].sum(axis=1)
        delta=now-events[:,old[:,i]].sum(axis=1)
        part.append(dict(total=tab(now),delta=tab(delta),passed=bool(feasible(delta))))
        if feasible(delta):
            won.append(i)
        total+=now
    return dict(total=tab(total),passed=won),part


def unique_top(bids):
    threshold=np.sort(bids,axis=1)[:,-2]
    return bids>threshold[:,None],threshold


def replay(data,ref,dev):
    rows,old,bids=rebuild(data,data["v" if dev else "z"],data["val" if dev else "test"])
    diagnostic={}
    for k,values in bids.items():
        ok,next_best=unique_top(values)
        require(np.max(ok.sum(axis=1))==1,"top ties")
        control=old&ok
        control_stats,_=result(rows,old,control)
        for suffix,weight in (("absolute",0),("discount",.5),("margin",1)):
            name=k+"_"+suffix
            scores=values-weight*next_best[:,None]
            actual=np.zeros_like(old)
            oracle=[]
            for j,cut in enumerate(ref["config"]["cuts"][name]):
                best,upper=enumerate_cuts(rows[j],old[:,j],ok[:,j],scores[:,j])
                if dev:
                    require((best is None)==(cut is None) and
                            (best is None or abs(best-cut)<1.e-12),"threshold mismatch")
                    cut=best
                if cut is not None:
                    actual[:,j]=ok[:,j]&(scores[:,j]>=cut)
                oracle.append(upper)
            compare,details=result(rows,old,actual)
            given=ref["config"]["validation"][name] if dev else ref["summary"][name]
            require(digest(actual.tolist())==given["decisions"] and
                    compare["total"]==given["total"] and compare["passed"]==given["passed"] and
                    int(actual.sum())==given["served"]==given["dispatched"] and
                    given["multiple"]==0 and given["unknown_served"]==given["total"]["unknown"],name)
            if not dev:
                require(details==ref["details"][name],"service counts")
                paired,_=result(rows,control,actual)
                diagnostic[name]=dict(ceiling=oracle,control=control_stats,
                                      wins_over_control=paired["passed"])
    return diagnostic


def run(folder,source):
    ref=checked(source/"circuit_bid.json",BIDS)
    replay(arrays(folder,"freeze"),ref,True)
    return dict(reference=BIDS,retrospective=True,
                diagnostics=replay(arrays(folder,"score"),ref,False))


if __name__=="__main__":
    sys.stdout.buffer.write(body(run(*map(Path,sys.argv[1:])))+b"\n")
