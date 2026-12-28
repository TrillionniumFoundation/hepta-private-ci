"""Greedy feature additions from retained authorized public training rows only."""
from time import perf_counter_ns as now
from hashlib import sha256

import numpy as np

from border_checks import frame,prepare
from massive_panel import require
from wide_edit import unit


def features(raw,y,names,query=None):
    origin=raw.mean(0)
    u=unit(raw-origin)
    actions=unit(names-origin)
    centers=unit(np.eye(len(names))[y].T@u)
    a=u if query is None else unit(query-origin)
    base=np.column_stack([np.ones(len(a)),a@actions.T])
    candidates=np.maximum(0.,a@np.vstack((centers,u)).T)**2
    return base,candidates


def objective(x,w,y):
    return float(np.square(x@w-y).sum()+np.square(w).sum())


def adam(x,y,n):
    w=np.zeros((x.shape[1],y.shape[1]))
    m=np.zeros_like(w)
    v=m.copy()
    for i in range(1,n+1):
        g=x.T@(x@w-y)+w
        m=.9*m+.1*g
        v=.999*v+.001*g*g
        w-=.03*(m/(1.-.9**i))/(np.sqrt(v/(1.-.999**i))+1.e-8)
    return w


def advance(x,y,z,penalty,old,tool):
    f=frame(x,z,y,penalty,old)
    code,b=tool(f)
    require(code==0,"HIA border")
    return np.array(f.parse(b))


def select(x,y,candidates,old,selected):
    k=y.shape[1]
    c=x.T@candidates
    g=candidates.T@y-c.T@old[:,:k]
    h=1.+np.square(candidates).sum(0)-(c*(old[:,k:]@c)).sum(0)
    require(np.min(h)>1.-1.e-8,"pivot")
    criterion=(g*g).sum(1)/h
    criterion[selected]=-np.inf
    j=int(np.argmax(criterion))
    require(np.isfinite(criterion[j]),"no feature")
    return j,float(criterion[j])


def refit(x,y):
    s=x.T@x+np.eye(x.shape[1])
    return np.linalg.solve(s,x.T@y)


def grow(raw,labels,names,method,tool,inspect=False):
    require(method in ("native","rebuild"),"operation")
    start=now()
    base,pool=features(raw,labels,names)
    y=np.eye(len(names))[labels]
    k=len(names)
    x=base[:,:1].copy()
    init=np.r_[y.sum(0),1.][None,:]/(1+len(x))
    old=init
    feature=now()-start
    selected=[]
    states=[]
    estimates=[]
    elapsed=0
    ranking=0
    worst=dict(inverse=0.,coef=0.,predict=0.,gain=0.)
    for t in range(23):
        t0=now()
        if t<15:
            z=base[:,1+t]
        else:
            j,gain=select(x,y,pool,old,selected)
            z=pool[:,j]
            selected.append(j)
            estimates.append(gain)
        ranking+=now()-t0
        if inspect and t>=15:
            before=objective(x,old[:,:k],y)
        t0=now()
        augmented=np.column_stack((x,z))
        if method=="native":
            nxt=advance(x,y,z,1.,old,tool)
        else:
            nxt=prepare(augmented,y,1.)
        x,old=augmented,nxt
        elapsed+=now()-t0
        if inspect:
            exact=prepare(x,y,1.)
            w,v=old[:,:k],exact[:,:k]
            require(old[:,k:].tobytes()==old[:,k:].T.tobytes(),"symmetry")
            for key,gap in [("inverse",old[:,k:]-exact[:,k:]),("coef",w-v),
                            ("predict",x@(w-v))]:
                err=float(np.abs(gap).max())
                require(err<1.e-8,key)
                worst[key]=max(worst[key],err)
            if t>=15:
                delta=abs(before-objective(x,w,y)-gain)
                require(delta<1.e-8,"improvement")
                worst["gain"]=max(worst["gain"],delta)
            if t>=14:
                states.append((list(selected),w.copy(),v.copy()))
    end=now()
    receipt=dict(selected=selected,estimates=estimates,design=sha256(x.tobytes()).hexdigest(),
                 state=sha256(old.tobytes()).hexdigest(),ns=dict(features=feature,search=ranking,
                 updates=elapsed,total=end-start))
    if inspect:
        receipt.update(max_error=worst)
    return x,y,old[:,:k],receipt,states


def trial(raw,labels,names,tool):
    x,y,w,first,states=grow(raw,labels,names,"native",tool,True)
    models={"base":states[0][1],"native":w,"bp16":adam(x,y,16),"bp128":adam(x,y,128)}
    models["refit"]=refit(x,y)
    n=[]
    for rep in range(3):
        labels_order=["native","rebuild","refit","bp16","bp128"]
        if rep%2:
            labels_order.reverse()
        values={}
        for name in labels_order:
            if name in ("native","rebuild"):
                _,_,v,row,_=grow(raw,labels,names,name,tool)
                require(row["selected"]==first["selected"] and row["design"]==first["design"]
                        and np.max(np.abs(v-w))<1.e-8,"timed model")
                if name=="native":
                    require(first["state"]==row["state"],"native replay")
                values[name]=row["ns"]
            else:
                t=now()
                v=refit(x,y) if name=="refit" else adam(x,y,int(name[2:]))
                ns=now()-t
                require(v.tobytes()==models[name].tobytes(),"timed head")
                values[name]=ns
        n.append(dict(order=labels_order,ns=values))
    first.pop("ns")
    first.update(timing=n,objective={k:objective(x[:,:len(v)],v,y) for k,v in models.items()})
    return first,models,states
