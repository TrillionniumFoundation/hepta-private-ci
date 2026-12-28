"""One-shot fitting of rank-one action gap observations with a soft cost of drift."""
from itertools import product
from math import sqrt
import numpy as np

from cell_kernel import normalize
from massive_panel import require
from menu_direct import Model,decision,winner

MARGINS=(0.,1/16,1/8,1/4,1/2)
RIDGES=(1/16,1.,16.)
ANCHORS=(0.,1.)
GUARDS=(0.,1/16,1/4)


def factors(x,y,p):
    k=p.shape[1]
    require(p.shape==(64,k) and k>=2 and y.shape==(len(x),) and
            np.issubdtype(y.dtype,np.integer) and ((0<=y)&(y<k)).all(),"shape or action")
    u=normalize(x)
    base=x@p
    row=np.arange(len(x))
    other=base.copy()
    require(np.isfinite(other).all(),"base")
    other[row,y]=-np.inf
    rival=(other-1e-10*np.arange(k)).argmax(axis=1)
    v=np.eye(k)[y]-np.eye(k)[rival]
    gap=base[row,y]-base[row,rival]
    return u,v,gap,np.bincount(y.astype(int),minlength=k)


def updates(u,v,gap,anchor,ridge,margins):
    n=len(u)
    require(anchor in ANCHORS and ridge in RIDGES and margins and
            all(t in MARGINS for t in margins),"settings")
    # The metric is I + anchor * U' U. Only admitted rows enter it.
    metric=np.eye(u.shape[1])+anchor*(u.T@u)
    basis=np.linalg.solve(metric,u.T)
    gram=(u@basis)*(v@v.T)
    targets=np.maximum(0,np.asarray(margins)[None,:]-gap[:,None])
    coeff=np.linalg.solve(gram+ridge*np.eye(n),targets)
    return [basis@(a[:,None]*v) for a in coeff.T]


def fit(x,y,p,params):
    m,lam,anchor,t=params
    require(t in GUARDS,"guard")
    u,v,gap,c=factors(x,y,p)
    w,=updates(u,v,gap,anchor,lam,[m])
    return Model("direct",p,c,w,t)


def score(row):
    m,lam,anchor,t,g,h,changes=row
    return g-sqrt(h),g,-changes,lam,anchor,-m,t


def select(x,y,p,dev,truth):
    u,v,gap,c=factors(x,y,p)
    prior=dev@p
    base=winner(prior)
    good=base==truth
    keys=normalize(dev)
    rows=[]
    for anchor,lam in product(ANCHORS,RIDGES):
        weights=updates(u,v,gap,anchor,lam,MARGINS)
        for m,w in zip(MARGINS,weights,strict=True):
            z=prior+keys@w
            for t in GUARDS:
                action,_=decision(prior,z,c,t)
                hit=action==truth
                rows.append([m,lam,anchor,t,int(hit.sum()-good.sum()),int((hit!=good).sum()),
                             int((action!=base).sum())])
    require(len(rows)==90,"development grid")
    pick=max(rows,key=score)
    return dict(prior=int(good.sum()),gain=pick[4],params=pick[:4],grid=rows)
