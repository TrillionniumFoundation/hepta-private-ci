"""Matched software binary64 and signed Q22 feature growth with fresh per-arm selection."""
from hashlib import sha256
from pathlib import Path
from statistics import median
from struct import pack
import sys
from time import perf_counter_ns as now

import numpy as np

from border_checks import prepare
from border_fit import adam,features,refit,select
from border_fixed import Fixed,step
from border_growth import Extend
from border_recount import PIN
from circuit_bid import decision,propose,schedules
from circuit_recount import BIDS
from massive_data import checked
from massive_panel import body,digest,require
from reserve_check import FROZEN
from reserve_gate import remap
from reserve_trial import arrays,support
from wide_edit import unit

MODE="pooled_absolute"
ARMS=("soft_full","fixed_full","soft_centers","fixed_centers","dense_centers")
BASES=("refit","bp16","bp128")


def dictionary(raw,labels,names,small):
    if not small:
        return features(raw,labels,names)
    origin=raw.mean(0)
    u=unit(raw-origin)
    v=unit(names-origin)
    centers=unit(np.eye(len(names))[labels].T@u)
    return np.column_stack([np.ones(len(u)),u@v.T]),np.maximum(0.,u@centers.T)**2


def real_step(x,z,y,old,tool):
    d,k=old.shape[0],y.shape[1]
    require(x.shape==(len(z),d) and y.shape[0]==len(z) and old.shape==(d,d+k),"dimensions")
    a=np.empty(1+(d+1)*(d+k),dtype=np.float64)
    a[0]=float(z@z+1)
    a[1:d+1]=x.T@z
    a[1+d:1+d+k]=z@y
    a[1+d+k:]=old.ravel()
    require(np.isfinite(a).all() and np.max(np.abs(a))<=512,"statistics")
    raw=pack("<QQ",d,k)+a.astype("<f8").tobytes()
    n=8*(d+1)*(d+k+1)
    code,data=tool.invoke(raw,n,n+8*d)
    require(code==0,"binary64 update")
    return np.frombuffer(data,dtype="<f8").reshape((d+1,d+k+1)).copy()


def fit(entry,arm,tools,inspect):
    method,size=arm.split("_")
    begin=now()
    raw,labels,names=entry
    base,pool=dictionary(*entry,size=="centers")
    k=len(names)
    y=np.eye(k)[labels]
    old=np.r_[y.sum(0),1.][None,:]/(1+len(y))
    design=base[:,:1].copy()
    made=now()-begin
    selected=[]
    errors=[]
    path=[]
    solve=rank=0
    for j in range(23):
        t=now()
        if j<15:
            z=base[:,j+1]
        else:
            choice,_=select(design,y,pool,old,selected)
            z=pool[:,choice]
            selected.append(choice)
        rank+=now()-t
        t=now()
        new=np.column_stack((design,z))
        if method=="fixed":
            advance=tools.get("fixed_step",step)
            old=advance(design,z,y,old,tools[method],inspect)
        elif method=="soft":
            old=real_step(design,z,y,old,tools[method])
        elif method=="dense":
            old=prepare(new,y,1.)
        else:
            raise ValueError("method")
        design=new
        solve+=now()-t
        if inspect:
            ref=prepare(design,y,1.)
            diff=old-ref
            w,p=old[:,:k],old[:,k:]
            require(np.array_equal(p,p.T),"asymmetry")
            errors.append([float(np.abs(g).max()) for g in (diff[:,:k],diff[:,k:],
                           design@diff[:,:k],design.T@(design@w-y)+w)])
            if j>=14:
                path.append((list(selected),w.copy()))
    stop=now()
    receipt=dict(select=selected,design=sha256(design.tobytes()).hexdigest(),
                 state=sha256(old.tobytes()).hexdigest())
    if inspect:
        receipt["errors"]=errors
    return receipt,path,design,y,dict(make=made,rank=rank,update=solve,total=stop-begin)


def freeze(q,prior,tools):
    all_rows=[]
    stamps=[]
    for i,m in enumerate(q["menu"]):
        inputs=support(q,m)[:3]
        reports={}
        paths={}
        for arm in ARMS:
            receipt,path,x,y,_=fit(inputs,arm,tools,True)
            reports[arm]=receipt
            paths[arm]=path
            if arm=="soft_full":
                control_x,control_y=x,y
        base=prior["fit"][i]
        expected=reports["soft_full"]
        require(base["selected"]==expected["select"] and base["state"]==expected["state"] and
                base["design"]==expected["design"],"original kernel")
        for arm in ARMS:
            reports[arm]["match"]=sum(a==b for a,b in zip(base["selected"],reports[arm]["select"],strict=True))
        all_rows.append((inputs,paths,reports,control_x,control_y))
        stamps.append(digest(reports))
    return all_rows,stamps


def gate(q,menus,bid,split):
    dev=split=="validation"
    scores=propose(q,menus,q["v" if dev else "z"])
    eligible,bids=schedules(scores)[MODE]
    cuts=bid["config"]["cuts"][MODE]
    masks=np.column_stack([decision(eligible[:,j],bids[:,j],c) for j,c in enumerate(cuts)])
    ref=(bid["config"]["validation"] if dev else bid["summary"])[MODE]
    require(digest(masks.tolist())==ref["decisions"] and masks.sum(1).max()<=1,"dispatch")
    return masks


def assess(q,menus,bid,prior,rows,split):
    masks=gate(q,menus,bid,split)
    dev=split=="validation"
    z=q["v" if dev else "z"]
    labels=q["val" if dev else "test"]
    trace=[]
    total={arm:np.zeros((9,6),dtype=np.int64) for arm in ARMS}
    for i,((args,paths,_,_,_),m) in enumerate(zip(rows,q["menu"],strict=True)):
        y=remap(labels,m)
        base,columns=features(*args,z)
        mask=masks[:,i]
        def path(seq):
            return [(np.column_stack((base,columns[:,js]))@w).argmax(1) for js,w in seq]
        ref=path(paths["soft_full"])
        require([digest(x.tolist()) for x in ref]==prior[split]["rows"][i]["path"],"baseline actions")
        record={}
        for arm in ARMS:
            seq=path(paths[arm])
            scores=[]
            for a,b in zip(ref,seq,strict=True):
                diff=a!=b
                scores.append([int(g.sum()) for g in (diff,diff&(y>=0),diff&mask,
                               b==y,(b==y)&mask,(b!=y)&mask&(y>=0))])
            record[arm]=dict(deltas=scores,actions=[digest(a.tolist()) for a in seq])
            total[arm]+=scores
        trace.append(record)
    return dict(service=trace,total={k:v.tolist() for k,v in total.items()},gate=digest(masks.tolist()))


def compare(rows,tools):
    arms=ARMS+BASES
    results=[]
    def train(k,x,y):
        if k=="refit":
            return refit(x,y)
        return adam(x,y,int(k[2:]))
    baseline=[{k:train(k,x,y) for k in BASES} for _,_,_,x,y in rows]
    for rep in range(7):
        order=arms[rep:]+arms[:rep]
        record={}
        for name in order:
            totals=dict(make=0,rank=0,update=0,total=0) if name in ARMS else dict(total=0)
            for j,(args,_,prior,x,y) in enumerate(rows):
                if name in BASES:
                    t=now()
                    weights=train(name,x,y)
                    totals["total"]+=now()-t
                    require(weights.tobytes()==baseline[j][name].tobytes(),"training")
                else:
                    receipt,_,_,_,stats=fit(args,name,tools,False)
                    require(all(prior[name][k]==v for k,v in receipt.items()),"timed state")
                    for k,value in stats.items():
                        totals[k]+=value
            record[name]=totals
        results.append(dict(order=order,ns=record))
        print(rep,{k:round(z["total"]/1.e6,2) for k,z in record.items()},file=sys.stderr,flush=True)
    summary={}
    for arm in arms:
        summary[arm]={}
        for key in results[0]["ns"][arm]:
            values=[z["ns"][arm][key] for z in results]
            summary[arm][key]=[min(values),median(values),max(values)]
    return dict(repeats=results,summary_ns=summary)


def main(folder,base,old,binary,fixed):
    tools={"soft":Extend(binary),"fixed":Fixed(fixed)}
    prior=checked(old/"border_trial.json",PIN)
    q=arrays(folder,"freeze")
    rows,stamps=freeze(q,prior,tools)
    clock=compare(rows,tools)
    menus=checked(base/"reserve_frozen.json",FROZEN)["menus"]
    bid=checked(old/"circuit_bid.json",BIDS)
    val=assess(q,menus,bid,prior,rows,"validation")
    test=assess(arrays(folder,"score"),menus,bid,prior,rows,"test")
    reports=[row[2] for row in rows]
    (Path("fixed_steps.json")).write_bytes(body(reports)+b"\n")
    metrics={}
    for k in ARMS:
        matching=sum(f[k]["match"] for f in reports)
        d=val["total"][k]+test["total"][k]
        errors=np.array([f[k]["errors"] for f in reports])
        metrics[k]=dict(match=matching,errors=errors.max(axis=(0,1)).tolist(),
                        changed=sum(z[0] for z in d),passed=matching==80 and all(z[0]==0 for z in d))
    return dict(prior=PIN,steps=digest(reports),stamps=stamps,validation=val,test=test,
                clocks=clock,metrics=metrics,images={k:v.image for k,v in tools.items()})


if __name__=="__main__":
    sys.stdout.buffer.write(body(main(*map(Path,sys.argv[1:])))+b"\n")
