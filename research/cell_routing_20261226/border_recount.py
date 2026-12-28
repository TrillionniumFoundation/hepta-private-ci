"""Exhaustive augmented least squares and paired decisions independent of the border solver."""
from pathlib import Path
import sys

import numpy as np

from circuit_recount import BIDS,enumerate_cuts,rebuild,unique_top
from massive_data import checked
from massive_panel import body,digest,require
from reserve_check import read
from reserve_trial import arrays

PIN="6e57ed4c97372070811eae4df9d33d282ac93d6e3474a89e3413c43bb2783a77"


def direction(x):
    norm=np.linalg.norm(x,axis=1)
    require((norm>0).all(),"zero norm")
    return x/norm[:,None]


def dictionary(q,m):
    index={j:i for i,j in enumerate(m)}
    ix=[i for i,y in enumerate(q["y"]) if y in index]
    local=q["x"][ix]
    y=np.array([index[q["y"][i]] for i in ix])
    mean=local.mean(axis=0)
    target=np.zeros((180,15))
    target[np.arange(len(y)),y]=1.
    names=direction(q["p"][m]-mean)
    u=direction(local-mean)
    centers=direction(np.stack([u[y==i].sum(axis=0) for i in range(15)]))
    anchors=np.concatenate([centers,u])
    def design(z):
        vec=direction(z-mean)
        s=vec@anchors.T
        return np.column_stack([np.ones(len(z)),vec@names.T,np.where(s>0,s*s,0.)])
    return target,design(local),design


def full(x,y):
    d=x.shape[1]
    a=np.vstack((x,np.eye(d)))
    b=np.vstack((y,np.zeros((d,y.shape[1]))))
    w,_,rank,_=np.linalg.lstsq(a,b,rcond=None)
    require(rank==d,"rank")
    return w,float(np.sum((a@w-b)**2))


def backprop(x,y):
    h=x.T@x+np.eye(len(x.T))
    b=x.T@y
    w=np.zeros_like(b)
    u=w.copy()
    v=w.copy()
    result={}
    for step in range(128):
        df=h@w-b
        u+=(df-u)*.1
        v+=(df**2-v)*.001
        rate=.03/(1-.9**(step+1))
        w-=rate*u/((v/(1-.999**(step+1)))**.5+1.e-8)
        if step+1 in (16,128):
            result["bp"+str(step+1)]=w.copy()
    return result


def search(y,data,row):
    x=data[:,:16]
    w,loss=full(x,y)
    trace=[w]
    chosen=[]
    counts=0
    gaps=[]
    errors=[]
    opponents=[]
    for stage in range(8):
        ranking=[]
        for j in range(195):
            if j in chosen:
                continue
            design=np.column_stack((x,data[:,16+j]))
            value,obj=full(design,y)
            ranking.append((obj,j,value))
        counts+=len(ranking)
        ranking.sort(key=lambda item:item[:2])
        best,j,w=ranking[0]
        require(row["selected"][stage]==j,"exhaustive ranking")
        errors.append(abs(loss-best-row["estimates"][stage]))
        gaps.append(ranking[1][0]-best)
        opponents.append(ranking[1][1])
        chosen.append(j)
        trace.append(w)
        loss=best
        x=np.column_stack((x,data[:,16+j]))
    require(len(set(chosen))==len(row["selected"])==8 and min(gaps)>0 and
            max(errors)<1.e-9 and counts==1532,"evidence")
    weights=dict(base=trace[0],native=w,refit=w,**backprop(x,y))
    for key,fit in weights.items():
        value=np.sum((x[:,:len(fit)]@fit-y)**2)+np.sum(fit**2)
        require(abs(row["objective"][key]-value)<1.e-9,key)
    return trace,weights,dict(count=counts,gaps=gaps,runner_up=opponents,
                              max_gain_error=max(errors),centers=sum(j<15 for j in chosen))


def pairs(a,b,y,subset):
    return [int(np.count_nonzero(z&subset)) for z in
            [a!=b,(a==y)&(b!=y),(a!=y)&(b==y)]]


def verify(q,bid,trial,trained,name):
    dev=name=="validation"
    check=trial[name]
    z=q["v" if dev else "z"]
    labels=q["val" if dev else "test"]
    rows,old,bids=rebuild(q,z,labels)
    best,_=unique_top(bids["pooled"])
    for j,cut in enumerate(bid["config"]["cuts"]["pooled_absolute"]):
        if dev:
            new,_=enumerate_cuts(rows[j],old[:,j],best[:,j],bids["pooled"][:,j])
            require((new is None)==(cut is None) and
                    (cut is None or abs(new-cut)<1.e-12),"validation cut")
            cut=new
        if cut is None:
            best[:,j]=False
        else:
            best[:,j]&=bids["pooled"][:,j]>=cut
    expect=(bid["config"]["validation"] if dev else bid["summary"])["pooled_absolute"]
    require(digest(best.tolist())==check["dispatch"]==expect["decisions"],"gate")
    path_hits=np.zeros((9,2),dtype=int)
    aggregate={}
    deltas={}
    receipts=[]
    ok=[]
    for i,(m,entry,fit,state) in enumerate(zip(q["menu"],check["rows"],trial["fit"],trained,strict=True)):
        trace,models,design=state
        gate=best[:,i]
        index={c:j for j,c in enumerate(m)}
        y=np.array([index.get(c,-1 if c==-1 else -2) for c in labels])
        require([int(s.sum()) for s in (y>=0,gate,(y==-2)&gate,(y==-1)&gate)]==
                [entry[k] for k in ("local","serviced","other","unknown")],"labels")
        u=design(z)[:,list(range(16))+[16+j for j in fit["selected"]]]
        def choose(v):
            return (u[:,:len(v)]@v).argmax(1)
        answers=[choose(w) for w in trace]
        require([digest(a.tolist()) for a in answers]==entry["path"],"path mismatch")
        for j,a in enumerate(answers):
            path_hits[j]+=np.array([(a==y).sum(),((a==y)&gate).sum()])
        pred={k:choose(w) for k,w in models.items()}
        events,_,_,refs=read(q,m,z,labels)
        local={}
        for k,s in entry["actions"].items():
            if k in refs:
                hit,miss=events[:2] if k=="adaptive" else events[2:4]
                pin=refs[k]
            else:
                hit=pred[k]==y
                miss=(y>=0)&~hit
                pin=digest(pred[k].tolist())
            actual=dict(hits=int(hit.sum()),selected=int((hit&gate).sum()),
                        errors=int((miss&gate).sum()))
            require(s==dict(digest=pin,**actual),"counts "+k)
            totals=aggregate.setdefault(k,dict(hits=0,selected=0,errors=0))
            for f,v in actual.items():
                totals[f]+=v
        strict=True
        for k in ("base","bp16","bp128"):
            values=np.array([pairs(pred["native"],pred[k],y,g)
                             for g in (np.ones_like(gate),y>=0,gate,gate&(y>=0))])
            local[k]=values.tolist()
            deltas[k]=deltas.get(k,0)+values
            if k!="bp16":
                strict=strict and bool((values[[1,3],1]>values[[1,3],2]).all())
        require(strict==entry["passed"],"quality")
        if strict:
            ok.append(i)
        receipts.append(local)
    require(ok==check["passed"] and aggregate==check["summary"],"recount")
    return dict(path_hits=path_hits.tolist(),passed=ok,details=receipts,
                total={k:v.tolist() for k,v in deltas.items()})


def run(folder,source,results):
    bid=checked(source/"circuit_bid.json",BIDS)
    ref=checked(results,PIN)
    q=arrays(folder,"freeze")
    fit=[]
    trained=[]
    for m,row in zip(q["menu"],ref["fit"],strict=True):
        y,data,design=dictionary(q,m)
        trace,weights,stats=search(y,data,row)
        fit.append(stats)
        trained.append((trace,weights,design))
    dev=verify(q,bid,ref,trained,"validation")
    test=verify(arrays(folder,"score"),bid,ref,trained,"test")
    require(ref["passed"]==(len(test["passed"])==10),"main")
    return dict(input=PIN,fit=fit,count=sum(x["count"] for x in fit),
                min_gap=min(min(x["gaps"]) for x in fit),
                centers=sum(x["centers"] for x in fit),validation=dev,test=test)


if __name__=="__main__":
    sys.stdout.buffer.write(body(run(*map(Path,sys.argv[1:])))+b"\n")
