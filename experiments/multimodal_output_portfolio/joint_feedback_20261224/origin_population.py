"""Build the training, cross-fitting and development panels without personal output exports."""
from collections import namedtuple
from pathlib import Path
from types import SimpleNamespace
import os

import numpy as np
import torch

from origin_plans import panel,prepare,read,subset,Signals,require,PRICES,check_sources,fingerprint
from origin_surface import Market,net_quality,increment
from late_eval import apply,panels,weights
from lombard_blind import coverage,collect
from lombard_source import GROUPS
from lombard_lock import verify

Rows=namedtuple("Rows","features x y prior elapsed")
Actor=namedtuple("Actor","text fee order offset off_order off_text raw pay send")


@torch.no_grad()
def batch(units,raw):
    code,train,state,meta=units
    p=panel(code,train,raw)
    modes=Signals(p)
    active=read("origin-plans.json")
    check_sources(active)
    table,_=apply(active,modes,"plans")
    idx=p.tree.groups[-1]
    scale=p.scale.double().numpy()
    arr=Rows(p.features[idx].numpy(),p.encoder.double().numpy(),p.y.double().numpy(),
             -p.base.double().log().numpy()/scale[0],np.broadcast_to(np.array([0.,.25,.5,1.])/256.,(len(raw),4)))
    rules=[]
    require(np.array_equal(Market(arr.features,np.ones(len(raw))/len(raw)).b,.15+.6*modes.bit),"signals")
    for lo in (4,12,20):
        net=subset(p,lo,code["Origin"])
        net.load_state_dict({k:v[lo:lo+4] for k,v in state.items()})
        require(fingerprint(net)==meta["final"][lo:lo+4],"actual state")
        arm=[]
        for hidden in (True,False):
            net.blind=hidden
            buy,z,res=net.deliver(p,True,"on")
            y,e,fee,order=net.price(p,True,"on")
            _,eo,fo,offline=net.price(p,True,"off")
            require(torch.equal(fee,fo),"identical charges")
            off=offline[1].numpy()
            require(torch.equal(order[1],buy[1,idx]) and
                    np.array_equal(off.sum(1),order[1].numpy().sum(1)) and
                    np.array_equal(off@np.array([4.,8.,8.,16.]),order[1].numpy()@np.array([4.,8.,8.,16.])),
                    "inventory")
            k=lo+1
            require(meta["fits"][k][1:]==["paired","learned","recursive"],"fit")
            pay=np.column_stack([r["optional"][0][k,modes.g[2]] for r in table])
            send=pay&np.column_stack([r["optional"][1][k,modes.r[2]] for r in table])
            a=Actor(e[1,:,:,0].numpy(),fee[1].numpy(),order[1,:,:,1:].numpy(),
                    (res[1,idx]-p.start).double().numpy(),off[:,:,1:],eo[1,:,:,0].numpy(),y[1].numpy(),pay,send)
            z0=net.initial(p)[1].double().numpy()
            level=z0[:,None]+increment(z0,a.order,a.offset)
            q=net_quality(a.text,np.square(level-arr.y[:,None])/scale[1:],a.fee)
            require(abs(q-a.raw).max()<2.e-4,"reconstruction")
            arm.append(a)
        require(np.array_equal(arm[0].order,arm[1].order) and
                np.array_equal(arm[0].text[:,:2],arm[1].text[:,:2]),"paid signal")
        rules.append(arm)
    return SimpleNamespace(rows=arr,book=rules,scale=scale[1:],
          ols=p.ols.double().numpy(),start=p.start.double().numpy(),mu=p.origin_mean.double().numpy())


def change(z,op):
    return SimpleNamespace(rows=op(z.rows), book=[[op(x) for x in arm] for arm in z.book],
             scale=z.scale,ols=z.ols,start=z.start,mu=z.mu)


def take(z,index):
    return change(z,lambda row:type(row)(*(x[index] for x in row)))


def join(a,b):
    def both(x,y):
        return type(x)(*(np.concatenate([u,v]) for u,v in zip(x,y,strict=True)))
    require(np.array_equal(a.scale,b.scale) and np.array_equal(a.ols,b.ols),"training statistics")
    return SimpleNamespace(rows=both(a.rows,b.rows),book=[[both(x,y) for x,y in zip(left,right,strict=True)]
            for left,right in zip(a.book,b.book,strict=True)],scale=a.scale,ols=a.ols,start=a.start,mu=a.mu)


def first_panel():
    verify()
    raw,ix,rec=collect(Path(os.environ["LOMBARD"]))
    require(coverage(rec)==read("lombard-blind.json")["input"],"same disclosed cohort")
    parts=[[ [ix[speaker,cond,j] for cond in ("p","l") for j in (0,1)] for speaker in group]
             for group in GROUPS]
    index=np.concatenate([a for group in parts for person in group for a in person])
    require(np.array_equal(np.sort(index),np.arange(len(raw))),"partition")
    return raw,parts


def sample(parts,which):
    allidx,weights=[],[]
    for k in which:
        group=parts[k]
        for person in group:
            for ids in person:
                allidx.append(ids)
                weights.append(np.full(len(ids),1./(len(ids)*4*len(group)*len(which))))
    idx=np.concatenate(allidx)
    mass=np.concatenate(weights)
    require(len(np.unique(idx))==len(idx) and abs(mass.sum()-1.)<1.e-12,"probability")
    return idx,mass


def population():
    units=prepare()
    panels0=panels(Path(os.environ["GRID_ROOT"]))
    x,ids=panels0["train"]
    require(np.array_equal(x,units[1]),"GRID")
    a=batch(units,x)
    w=weights(ids)[0]
    dev={k:(batch(units,panels0[k][0]),panels0[k][1]) for k in ("dev","dev_more")}
    raw,part=first_panel()
    b=batch(units,raw)
    return a,w,b,part,dev
