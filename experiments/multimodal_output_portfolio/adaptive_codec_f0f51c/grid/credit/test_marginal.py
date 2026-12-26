"""Directional derivatives, finite risk identity, optimizer and wire prices."""

import json
from pathlib import Path

import numpy as np

import holdout as h
import marginal as m


def check():
    g=np.random.default_rng(418973)
    n=128
    data=dict(
        request=(np.arange(n)[:,None]*2+[0,1,1]).ravel(),root=np.tile([0,2,1,3],n//2),
        prob=np.tile([1.,1/8,7/8],n),signal=np.repeat(np.arange(2*n//4)%4,4),
        label=g.integers(4,size=3*n),quality=g.random((3*n,4)),
    )
    data["quality"][:,0]=0
    y=g.integers(4,size=3*n)
    before,t,w=m.cells(data,y)
    wrong,gain,_,_=m.receipts(data)
    for bit in (0,1):
        q=data["quality"].copy()
        q[:,0]=bit
        r=q[:,:4].sum(1)/8+q[:,:4].min(1)/2-(data["request"]%2)/128
        if not np.allclose(-np.expm1(-4*r)/4,wrong+bit*gain,atol=1e-15,rtol=0):
            raise ArithmeticError("utility")
    q=(data["root"]*4+data["signal"])[data["request"]]
    b=np.bincount(q,weights=data["prob"])

    def J(change):
        p=wrong+gain*((y==data["label"])+change)
        v=(np.bincount(q,weights=p*data["prob"])/b).reshape(4,4)
        h1=(v*(1-v)).mean(1)
        return np.mean(h1*(1-h1))

    if abs(J(0)-before["J"])>2e-14:
        raise ArithmeticError("mass")
    x=g.normal(size=(3*n,25))
    logits=g.normal(size=(3*n,4))
    param=g.normal(size=x.shape[1]*4)
    args=(x,logits,data["label"],w["W"]/w["W"].sum(),.1)
    _,grad=m.objective(param,*args)
    eps=1e-5
    errors=np.zeros(3)
    for _ in range(64):
        delta=g.normal(size=len(y))
        a=(J(eps*delta)-J(-eps*delta))/(2*eps)
        actual,u,_=m.cells(data,g.integers(4,size=len(y)))
        stats=m.decomposition(t,u)
        e=g.normal(size=len(param))
        d=(m.objective(param+eps*e,*args)[0]-m.objective(param-eps*e,*args)[0])/(2*eps)
        errors=np.maximum(errors,[
            abs(a-w["W"]@delta/(2*n)),abs(actual["J"]-before["J"]-stats["change"]),
            abs(d-e@grad),
        ])
    if np.any(errors>[1.e-9,1.e-13,1.e-8]):
        raise ArithmeticError(errors)
    _,report=m.optimize(x,logits,data["label"],w["W"],.1)
    if not report["eligible"]:
        raise ArithmeticError("optimizer")
    print(json.dumps(dict(
        trials=64,errors=errors.tolist(),solver=report,source=h.rg.sha(Path(__file__)),
        implementation=h.rg.sha(Path(m.__file__)),
    )))


if __name__=="__main__":
    check()
