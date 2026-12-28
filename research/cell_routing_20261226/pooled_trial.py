"""Readout transfer to fresh non-overlapping rows. See POOLED_PLAN.md."""
from fractions import Fraction as F
from math import comb
from pathlib import Path
from statistics import median
import sys
from time import perf_counter_ns

import numpy as np

import contrast_edit as baseline
from massive_data import checked
from massive_panel import body,digest,require
from menu_direct import winner
from pooled_edit import collect,fit,serve
from wide_edit import direct,gradient,unit
from wide_source import pin

POOLED="c80f0cc774bc4fbba3cee506312cbf9bee284f841012bfb8610e471c9583ae6d"
OTHER="2949259731b9a42f50a40f07e8b3fc950397dce5117cd71f973c35bcad33d4d8"
SUPPORT=(2,5,10)
LIMIT=F(1,120)


def subset(labels,k,n):
    require(n in SUPPORT and labels.shape==(10*k,) and
            np.array_equal(np.bincount(labels,minlength=k),np.full(k,10)),"balanced")
    take=np.zeros(len(labels),bool)
    for j in range(k):
        take[np.flatnonzero(labels==j)[:n]]=True
    return take


def center(raw,y,p,z):
    origin=raw.mean(axis=0)
    return (unit(raw-origin),y,unit(p-origin)),unit(z-origin)


def data(folder,tag,cert):
    k,n=(77,9233) if tag=="c" else (7,700)
    with np.load(folder/(tag+".npz"),allow_pickle=False) as archive:
        q={name:archive[name] for name in archive.files}
    require(set(q)=={"train","test","keep","p","x","z"},"inventory")
    for name in ("train","test","keep"):
        require(digest(q[name].tolist())==cert[name],"metadata")
    for name,count in (("p",k),("x",10*k),("z",n)):
        require(q[name].shape==(count,384) and np.isfinite(q[name]).all()
                and pin(q[name])==cert[name]["hash"],"vectors")
    require(q["test"].shape==q["keep"].shape==(n,) and q["keep"].dtype==bool
            and set(q["test"].tolist())==set(range(k))
            and set(q["test"][q["keep"]].tolist())==set(range(k)),"classes")
    return q


def metrics(y,keep,actions):
    k=len(set(y.tolist()))
    hit={name:(v==y)&keep for name,v in actions.items()}
    require(keep.dtype==bool and keep.shape==y.shape and min(np.bincount(y[keep],minlength=k))>0,
            "support for all clusters")
    total={name:int(a.sum()) for name,a in hit.items()}
    effects={}
    for name,z in hit.items():
        if name=="pooled":
            continue
        h=hit["pooled"]
        g=np.bincount(y[h],minlength=k)-np.bincount(y[z],minlength=k)
        w,l=int((g>0).sum()),int((g<0).sum())
        p=F(sum(comb(w+l,j) for j in range(w,w+l+1)),2**(w+l))
        effects[name]=dict(wins=w,losses=l,ties=k-w-l,tail=str(p),cluster_gain=g.tolist(),
                           net=int(g.sum()),saved=int((h&~z).sum()),lost=int((~h&z).sum()))
    bp=effects["bp"]
    passed=bp["net"]>0 and F(bp["tail"])<=LIMIT and all(
        effects[q]["net"]>=0 for q in ("prior","fixed","quadratic"))
    return dict(count=int(keep.sum()),hits=total,effects=effects,passed=passed)


def distributed(raw,y,terms,z,full,queries,model,param):
    u,_,names=full
    worker=np.arange(len(y))%4
    shards=[collect(u[worker==j],y[worker==j],names) for j in range(4)]
    joint=shards[0].combine(shards[2]).combine(shards[3].combine(shards[1]))
    def compare(actual,expected):
        err=float(np.max(np.abs(actual.weight-expected.weight)))
        require(err<1e-10 and np.array_equal(actual.count,expected.count) and
                np.array_equal(actual.act(queries),expected.act(queries)),"batch disagreement")
        return err
    err=compare(serve(joint,names,param),model)
    deletions=[]
    for i,block in enumerate(shards):
        keep=worker!=i
        minus=serve(joint.combine(block,-1),names,param)
        fixed=fit(u[keep],y[keep],names,param)
        delta=compare(minus,fixed)
        # Deleting data from a task that recalibrates coordinates is a different operation.
        rebuilt,v=center(raw[keep],y[keep],terms,z)
        new=fit(*rebuilt,param).act(v)
        old=minus.act(queries)
        deletions.append(dict(worker=i,removed=int((~keep).sum()),abs_error=delta,
                              changed_after_recentering=int((new!=old).sum()),
                              fixed=digest(old.tolist()),rebuilt=digest(new.tolist())))
    return dict(merged=err,drops=deletions,one_block_bytes=sum(
        a.nbytes for a in (joint.gram,joint.total,joint.counts)))


def evaluate(q,n,params):
    mask=subset(q["train"],len(q["p"]),n)
    raw,y=q["x"][mask],q["train"][mask]
    train,x=center(raw,y,q["p"],q["z"])
    param=params["pooled"]
    model=fit(*train,param)
    a=dict(pooled=model.act(x),bp=gradient(*train,params["bp"]).act(x),
           quadratic=direct(*train,params["edit"]).act(x),
           prior=winner(x@train[2].T),fixed=direct(*train,(0.,1.,0.)).act(x),
           linear=direct(*train,(0.,param[2],0.)).act(x),
           global_scatter=fit(*train,("all",*param[1:])).act(x),
           contrast=baseline.fit(*train,params["contrast"]).act(x))
    scores={part:metrics(q["test"],flag,a) for part,flag in
            [("all",np.ones(len(x),bool)),("clean",q["keep"])]}
    return dict(actions={k:digest(v.tolist()) for k,v in a.items()},
                first={k:digest(a[k][:256].tolist()) for k in ("pooled","bp")},
                support=digest(mask.tolist()),scores=scores,
                partitions=distributed(raw,y,q["p"],q["z"],train,x,model,param),
                quality=all(r["passed"] for r in scores.values()))


def benchmark(q,n,params):
    mask=subset(q["train"],len(q["p"]),n)
    train,x=center(q["x"][mask],q["train"][mask],q["p"],q["z"][:256])
    steps=[("bp",gradient),("pooled",fit)]
    samples={k:[] for k,f in steps}
    actions={}
    for j in range(-2,31):
        for name,method in (steps if j%2 else reversed(steps)):
            start=perf_counter_ns()
            model=method(*train,params[name])
            mid=perf_counter_ns()
            guess=model.act(x)
            end=perf_counter_ns()
            require(start<mid<end and np.array_equal(actions.setdefault(name,guess),guess),"timing")
            if j>=0:
                samples[name].append([mid-start,end-start])
            del model
    med={k:list(map(median,zip(*v,strict=True))) for k,v in samples.items()}
    return dict(samples_ns=samples,median_ns=med,first={k:digest(a.tolist()) for k,a in actions.items()},
                faster=all(a<b for a,b in zip(med["pooled"],med["bp"],strict=True)))


def run(mode,folder,pin_source,pooled,contrast):
    require(mode in ("evaluate","benchmark"),"mode")
    cert=checked(folder/"pooled_source.json",pin_source)
    params=dict(pooled=checked(pooled,POOLED)["selected"],**checked(contrast,OTHER)["selected"])
    rows={}
    for tag in ("c","d"):
        q=data(folder,tag,cert["data"][tag])
        for n in SUPPORT:
            key=tag+str(n)
            rows[key]=(evaluate if mode=="evaluate" else benchmark)(q,n,params)
            print(key,"verified",file=sys.stderr,flush=True)
    return dict(mode=mode,inputs=pin_source,cases=rows,parameters=params,threshold=str(LIMIT))


if __name__=="__main__":
    sys.stdout.buffer.write(body(run(sys.argv[1],Path(sys.argv[2]),sys.argv[3],
                                     Path(sys.argv[4]),Path(sys.argv[5])))+b"\n")
