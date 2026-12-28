"""Score every reached V6 state. A rejected edit freezes the last valid parent."""
from collections import Counter
from pathlib import Path
from time import process_time_ns as now
import sys
import numpy as np
from lineage_source import check,wire,digest
from reg93_memory import restore
from reg93_run import reference
from reg94_gate import load,bounds
from reg95_core import train
from reg98_core import update,state
from reg98_run import verify,passed
from reg100_core import OLD,NEW,STEPS,series,adapt


def chain(fn,seed,rows,method,base,clock):
    c=base
    results=[]
    pins=[]
    for i,n in enumerate(STEPS):
        if method=="eq" and n>64:
            break
        batch=rows[n-8:n] if i else rows[:n]
        raw=c.to_bytes()
        start=now()
        r,meta=(adapt if method=="sign" else update)(c,batch,seed,not i)
        clock[method]+=now()-start
        check(c.to_bytes()==raw)
        if r is None:
            reason=meta if method=="sign" else [meta["reason"]]
            check(not i or all(c.read(k)["abstain"]=="outside-written-support" for k,v,s in batch))
            results.append([n,reason,None])
            break
        check(r.training_receipt["parent_parameters"]==c.parameters_digest())
        check(r.training_receipt["examples_seen"]==len(batch) and r.training_receipt["state"]==state(r))
        check(r.catalog[:len(c.catalog)]==c.catalog and np.array_equal(r.A[:,3:],c.A[:,3:]))
        check(np.array_equal(r.a[3:],c.a[3:]))
        norm=round(float(np.linalg.norm(np.vstack((r.A,r.a))[:,:3].astype(float)
                                       -np.vstack((c.A,c.a))[:,:3]))*1.e6)
        if method=="eq":
            meta=["ok",meta["rank"],meta["err"],norm,meta["sigma"]]
        else:
            check(norm==meta[3])
        start=now()
        r,test=verify(r,rows[:n],fn)
        clock[method+"_verify"]+=now()-start
        if not passed(test,n):
            results.append([n,["validation",*meta[1:]],test])
            break
        pins.append(state(r))
        results.append([n,meta,test])
        c=r
    return [digest(pins),results]


def sample_one(seed,fn,clock):
    rows=series(seed)
    base=restore(train(rows[:24],seed,8))
    frozen=base.to_bytes()
    output={}
    for method in (("eq","sign") if seed%2 else ("sign","eq")):
        output[method]=chain(fn,seed,rows,method,base,clock)
    check(base.to_bytes()==frozen)
    start=now()
    tables=[reference(rows[:n]) for n in STEPS]
    clock["maps"]+=now()-start
    check(len(tables)==len(STEPS))
    return [seed,output["eq"],output["sign"]]


def run(folder):
    handles=[]
    fn=load(folder,handles)
    summary=dict(boundary=bounds(*fn))
    costs={}
    for name,seeds in (("known",OLD),("fresh",NEW)):
        clock=Counter()
        data=[sample_one(s,fn,clock) for s in seeds]
        for index in range(0,128,16):
            with Path(f"reg100_{name}{index//16}.json").open("xb") as f:
                f.write(wire(data[index:index+16]))
        summary[name]=dict(source=digest(data),scores=[
            [n,sum(len(v[1][1])>j and v[1][1][j][1][0]=="ok" for v in data) if n<=64 else None,
             sum(len(v[2][1])>j and v[2][1][j][1][0]=="ok" for v in data)]
             for j,n in enumerate(STEPS)])
        costs[name]=dict(clock)
    with Path("reg100_timing.json").open("xb") as f:
        f.write(wire(costs))
    return summary


if __name__=="__main__":
    sys.stdout.buffer.write(wire(run(Path(sys.argv[1]))))
