"""Compare the by-design hidden wire and all trading controls on the same external clock."""
from pathlib import Path
from types import SimpleNamespace
import os
import time
import numpy as np

from origin_plans import (prepare,outcomes,read,check_sources,digest,dump,require,PRICES)
from late_eval import (apply,Price,root,optional,scores,weights,person,panels,NAMES)
from late_plans import outcomes as earlier,prepare as late,ACTS

DESIGN=np.arange(24).reshape(3,2,2,2)
LEARN=DESIGN[:,:,0].ravel()
EQUI=DESIGN[:,:,1].ravel()
REF=LEARN
PASSIVE=("mean","first","linear")


def make(units,prior,raw):
    s,a,b,c,e,cost,simple=outcomes(units,raw)
    frozen=read("origin-plans.json")
    check_sources(frozen)
    reference=read("late-plans.json")
    old,y,*_=earlier(*prior,raw)
    require(s.codes==old.codes and np.array_equal(s.bit,old.bit) and
            all(np.array_equal(x,z) for x,z in zip(s.g+s.r,old.g+old.r)),"history")
    rules=[apply(frozen,s,k) for k in ("plans","matched","erased")]+[apply(reference,s,"plans")]
    require(all(r[1]==rules[0][1] for r in rules),"transfer")
    return s,(a,b,c,y),[r[0] for r in rules],simple,e,cost,rules[0][1]


def value(data,idx,w,full=False):
    s,results,rules,passive,e,cost,_=data
    def reduce(arr):
        v=[np.unique(g[idx],return_inverse=True) for g in arr]
        return [t[1] for t in v],v[2][0]
    coarse,g=reduce(s.g)
    fine,r=reduce(s.r)
    signals=SimpleNamespace(bit=s.bit[idx],g=coarse,r=fine)
    local=[[{key:(x[:,g],u[:,r]) for key,(x,u) in opt.items()} for opt in plan] for plan in rules]
    prices=[Price(signals,y[:,:,idx],w,"recursive") for y in results]
    actual=scores(prices[0],local[0])
    table={k:root(z) for k,z in actual.items()}
    for tag,p,q in (("same",1,0),("matched",1,1),("cut",2,0),("relearn",2,2),("old",3,3)):
        table[tag]=root(optional(prices[p],local[q]))
    same=np.stack([passive[:,idx]]*2)
    hold=Price(signals,same,w,"recursive")
    table["passive"]=hold.root_value("gate",hold.close)
    if not full:
        return table
    info=[]
    for f,rule in zip(PRICES,local[0]):
        a,b=rule["optional"]
        buy=a[:,coarse[2]]
        use=buy&b[:,fine[2]]
        losses=np.einsum("mij,i->mj",np.where(use[:,:,None],e[1][:,idx],e[0][:,idx]),w)
        info.append(np.column_stack((buy@w,use@w,(buy@w)*f/512.,cost[:,idx]@w,losses)))
    return table,np.mean(info,axis=0),actual


def diffs(v):
    y=v["optional"]
    out={}
    for family,keys in (("learned",LEARN),("equivariant",EQUI)):
        a=y[...,keys]
        z=a.reshape(*a.shape[:-1],3,2,2)
        avg=lambda x:x.mean(-1)
        for k in ("same","matched","cut","relearn","decline","static","send","buy"):
            out[family+"_"+k]=avg(a-v[k][...,keys])
        out[family+"_old"]=avg(a-v["old"][...,REF])
        for j,k in enumerate(PASSIVE):
            out[family+"_"+k]=avg(a)-v["passive"][...,j]
        u,b,c,d=[z[...,j,k].mean(-1) for j,k in ((0,0),(0,1),(1,0),(1,1))]
        for key,item in dict(B_A=b-u,D_C=d-c,D_B=d-b,interaction=d-c-b+u).items():
            out[family+"_"+key]=item
    out["equivariant_learned"]=(y[...,EQUI]-y[...,LEARN]).mean(-1)
    return out


def combine(rows):
    return {k:np.stack([q[k] for q in rows]) for k in rows[0]}


def mean_dict(a):
    return {k:v.mean(0) for k,v in a.items()}


def report(central,grouped):
    return dict(prices={k:v.tolist() for k,v in central.items()},changes=diffs(central),
                individual={k:person(v) for k,v in diffs(grouped).items()})


def grid(units,prior,key,raw,ids):
    data=make(units,prior,raw)
    w,people=weights(ids)
    a,f,actual=value(data,np.arange(len(raw)),w,True)
    past=read("late-"+key+".json")
    gap=float(abs(a["old"]-past["prices"]["optional"]).max())
    require(gap<2.e-12 and data[-1]==past["missing"],"old price")
    vals=[]
    for x in people:
        ids=np.flatnonzero(x)
        vals.append(value(data,ids,x[ids]))
    return dict(dataset=key,n=len(raw),groups=len(vals),missing=data[-1],gap=gap,
                averages=f.tolist(),fees={k:v.tolist()for k,v in actual.items()},**report(a,combine(vals)))


def transfer(units,prior):
    from lombard_blind import collect,coverage
    from lombard_source import GROUPS
    from lombard_lock import verify
    verify()
    raw,ix,records=collect(Path(os.environ["LOMBARD"]))
    require(coverage(records)==read("lombard-blind.json")["input"],"first panel")
    data=make(units,prior,raw)
    groups=[]
    activity=[]
    for group in GROUPS:
        within=[]
        charges=[]
        for speaker in group:
            arms=[]
            detail=[]
            for condition in ("p","l"):
                for camera in (0,1):
                    ids=ix[speaker,condition,camera]
                    v,z,_=value(data,ids,np.full(len(ids),1./len(ids)),True)
                    arms.append(v)
                    detail.append(z)
            within.append(combine(arms))
            charges.append(detail)
        groups.append(mean_dict(combine(within)))
        activity.append(np.mean(charges,axis=0))
    panel=combine(groups)
    cells=mean_dict(panel)
    summary=mean_dict(cells)
    each={k:v.mean(1) for k,v in panel.items()}
    original=read("lombard-trial.json")["tests"]
    refs=np.stack([cells["old"][:,DESIGN[:,1,q,1]].mean(1) for q in (0,1)],axis=1)
    gap=float(abs(refs-np.array(original["stratum_means"])[:,[7,3]]).max())
    require(gap<2.e-12,"historical prices")
    return dict(dataset="first_lists",n=len(raw),groups=len(groups),missing=data[-1],gap=gap,
                averages=np.mean(activity,axis=(0,1)).tolist(),
                strata={k:v.tolist() for k,v in cells.items()},**report(summary,each))


def run():
    t=time.monotonic()
    units,prior=prepare(),late()
    frozen=("origin_eval.py","origin-plans.json","origin_plans.py","late-plans.json","late_eval.py",
            "demand_eval.py","tree_exit_eval.py","grid_stream.py","lombard-trial.json","lombard-blind.json",
            *["late-"+k+".json" for k in NAMES])
    hashes={k:digest(k)for k in frozen}
    def post(key,record):
        require(all(digest(k)==v for k,v in hashes.items()),"same programs")
        dump(Path("origin-"+key+".json"),dict(sources=hashes,exploratory=True,**record))
        z=record["changes"]
        print(key,record["gap"],[round(z[a],6) for a in ("learned_old","learned_same","learned_cut",
              "learned_linear","equivariant_learned")],round(time.monotonic()-t,1),flush=True)
    allgrid=panels(Path(os.environ["GRID_ROOT"]))
    for k in NAMES:
        require(not Path("origin-"+k+".json").exists(),"fresh")
        post(k,grid(units,prior,k,*allgrid[k]))
    post("first_lists",transfer(units,prior))


if __name__=="__main__":
    run()
