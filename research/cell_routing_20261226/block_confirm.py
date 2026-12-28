"""Unseen random streams after the fixed native learning-rate comparison."""
from hashlib import sha256
from math import fsum
from pathlib import Path
from random import Random
from statistics import fmean,median
from time import perf_counter_ns as clock
import json
import sys

from block_calibration import half,project
from block_develop import machine
from block_sources import trajectory
from block_trial import Task,backoff,evaluate,table_task
from context_edit import Edit
from context_reference import Context,scores
from massive_panel import body,digest,require

DEV="5c551ee7310b856a5613638bbd43903c807ac58d4051bd0c55c23e0de11a87c1"
SEEDS=range(24,152)
ARMS=("edit","bp","old")
METRICS=("raw","projected","shrunk","hits","exact","symbols")


def layout():
    data=Path(__file__).with_name("block_develop.json").read_bytes()
    require(sha256(data).hexdigest()==DEV,"development record")
    selected=json.loads(data)["selection"]
    for k,(den,n) in zip(ARMS[:2],((0,8),(4,32)),strict=True):
        for choice in selected.values():
            require((choice[k]["den"],choice[k]["epochs"])==(den,n),"selection changed")
    return dict(**selected["shrunk"],old=dict(den=32,epochs=32,alpha=1.))


def build(index,name):
    require(0<=index<152 and name in ("cp","random"),"index")
    v,d=8,4
    rng=Random(52827000+index)
    pairs=[(i,j) for i in range(v) for j in range(v)]
    order=pairs[:]
    rng.shuffle(order)
    w=tuple(rng.uniform(-.25,.25) for i in range(3*v*d))
    latent=tuple(rng.uniform(-1.,1.) for i in w)
    if name=="cp":
        law={p:max(range(v),key=scores(latent,v,d,*p).__getitem__) for p in pairs}
    else:
        law={p:rng.randrange(v) for p in pairs}
    taught=tuple((*p,law[p]) for p in order[:48])
    test=tuple((*p,law[p]) for p in order[48:])
    gen=tuple((p,trajectory(law,p,16)) for p in order[48:])
    return Task(v,d,w,taught,{name:(test,gen)})


def quality(task,name,w,decoder,alpha):
    z=evaluate(task,w,decoder)["test"][name]
    pred=backoff(task) if w is None else lambda a,b:scores(w,8,4,a,b)
    rows=[(project(pred(a,b)),y) for a,b,y in task.tests[name][0]]
    require(len(rows)==16 and 0<=alpha<=1,"evaluation")
    shrunk=fsum(half([.125+alpha*(q-.125) for q in p],y) for p,y in rows)
    return dict(raw=z["loss"],projected=fsum(half(p,y) for p,y in rows)/16,
                shrunk=shrunk/16,hits=z["hits"],exact=z["exact"],symbols=z["symbols"])


def trial(i,name,plan,kernels):
    require(i in SEEDS,"fresh")
    task=build(i,name)
    decoder=kernels["old"]
    result=dict(seed=i,init=digest(task.w),train=digest(task.lessons),test=digest(task.tests),
                backoff=quality(task,name,None,None,1.))
    rot=i%3
    order=ARMS[rot:]+ARMS[:rot]
    if (i//3)%2:
        order=order[::-1]
    for k in order:
        frame=Edit if k=="edit" else Context
        w=task.w
        start=clock()
        for epoch in range(1,plan[k]["epochs"]+1):
            f=frame(8,4,w,task.lessons)
            code,data=kernels[k](f)
            if code:
                require(code==3 and k!="edit","native failure")
                result[k]=dict(failed=epoch,status=3)
                break
            w,_=f.parse(data)
        else:
            ns=clock()-start
            result[k]=dict(ns=ns,state=sha256(data).hexdigest(),
                           **quality(task,name,w,decoder,plan[k]["alpha"]))
    return result


def summarize(records,name):
    require([r["seed"] for r in records]==list(SEEDS),"paired streams")
    for r in records:
        t=build(r["seed"],name)
        require((digest(t.w),digest(t.lessons),digest(t.tests))==
                (r["init"],r["train"],r["test"]),"task")
        for k in ARMS+("backoff",):
            z=r[k]
            if "failed" in z:
                require(k in ("bp","old") and z["status"]==3 and 1<=z["failed"]<=32,"failure")
                continue
            require(k=="backoff" or (len(z["state"])==64 and z["ns"]>0),"state")
            require(0<=z["hits"]<=16 and 0<=16*z["exact"]<=z["symbols"]<=256 and
                    0<=z["projected"]<=min(1.,z["raw"]+1.e-10) and 0<=z["shrunk"]<=1.,"metric")
    summary={}
    for k in ARMS+("backoff",):
        rows=[r[k] for r in records if "failed" not in r[k]]
        a=dict(count=len(rows),failed=[r["seed"] for r in records if "failed" in r[k]])
        if rows:
            for field in METRICS:
                a[field]=(fmean if field in METRICS[:3] else sum)(r[field] for r in rows)
            if k!="backoff":
                a["median_ns"]=median(r["ns"] for r in rows)
        summary[k]=a
    comparisons={}
    for k in ("bp","old"):
        rows=[(r["edit"],r[k]) for r in records if "failed" not in r[k]]
        complete=len(rows)==len(records)
        c=dict(complete=complete,passed=False)
        if rows:
            ratios=[a["ns"]/b["ns"] for a,b in rows]
            c.update(faster=sum(x<1 for x in ratios),median_ratio=median(ratios))
            if complete:
                a,b=summary["edit"],summary[k]
                checks=dict(faster=c["median_ratio"]<1,loss=a["projected"]<=b["projected"],
                            hits=a["hits"]>=b["hits"],exact=a["exact"]>=b["exact"])
                c.update(passed=all(checks.values()),checks=checks,
                         raw_passed=all([checks["faster"],checks["hits"],checks["exact"],
                                         a["raw"]<=b["raw"]]))
        comparisons[k]=c
    return dict(name=name,summary=summary,comparisons=comparisons,records=records)


if __name__=="__main__":
    for j in range(24):
        for name in ("cp","random"):
            require(build(j,name)==table_task(j,name),"old distribution")
    plan=layout()
    kernels={k:machine(plan[k]["den"],p) for k,p in zip(ARMS,sys.argv[1:4],strict=True)}
    out=Path(sys.argv[4])
    out.mkdir()
    for name in ("cp","random"):
        records=[]
        for i in SEEDS:
            row=trial(i,name,plan,kernels)
            with (out/f"{name}-{i:03}.json").open("xb") as f:
                f.write(body(row)+b"\n")
            records.append(row)
            if i%32==23:
                print(name,i,flush=True)
        doc=summarize(records,name)
        with (out/f"confirm_{name}.json").open("xb") as f:
            f.write(body(doc)+b"\n")
        print(name,doc["comparisons"],flush=True)
