"""Two-menu frozen readouts. Only training and development enter selection."""
from dataclasses import dataclass
from itertools import product
from math import sqrt

import numpy as np

from cell_kernel import normalize
from massive_match_fit import BP
from massive_panel import require

STRENGTH=(.125,.25,.5,1.,2.,4.)
MIX=(0.,.5,1.)
THRESHOLD=(0.,1/32,1/16,1/8,1/4)
ARMS=("prior","ridge","bp","direct")


@dataclass(frozen=True)
class Totals:
    gram:np.ndarray
    cross:np.ndarray
    n:np.ndarray

    def combine(self,other,sign=1):
        require(type(sign) is int and abs(sign)==1 and self.n.shape==other.n.shape,"combine")
        n=self.n+sign*other.n
        require((n>=0).all(),"count")
        return Totals(self.gram+sign*other.gram,self.cross+sign*other.cross,n)

    def directions(self):
        return self.cross/(1+self.n),np.linalg.solve(self.gram+np.eye(63),self.cross)


def collect(x,y,k):
    require(y.shape==(len(x),) and np.issubdtype(y.dtype,np.integer)
            and ((0<=y)&(y<k)).all(),"labels")
    u=normalize(x)
    return Totals(u.T@u,u.T@np.eye(k)[y],np.bincount(y.astype(int),minlength=k))


def winner(z):
    require(z.ndim==2 and np.isfinite(z).all() and z.shape[1]>=2,"scores")
    return (z-1.e-10*np.arange(z.shape[1])).argmax(axis=1)


def decision(prior,total,counts,threshold):
    require(prior.shape==total.shape and counts.shape==(prior.shape[1],)
            and np.issubdtype(counts.dtype,np.integer) and (counts>=0).all(),"dimensions")
    a=winner(prior)
    b=winner(total)
    change=(counts[a]>0)&(counts[b]>0)
    if threshold is not None:
        require(threshold in THRESHOLD,"threshold")
        i=np.arange(len(b))
        change&=(total[i,b]-total[i,a])*np.sqrt(counts[b])>threshold
    fallback=(a!=b)&~change
    return np.where(fallback,a,b),fallback


def margin(prior,total,pred,fallback):
    z=np.where(fallback[:,None],prior,total)
    i=np.arange(len(pred))
    top=z[i,pred].copy()
    z[i,pred]=-np.inf
    return top-z.max(axis=1)


class Residual(BP):
    """Same initialized hidden layer, gradients, optimizer and seed as the earlier B."""
    def __init__(self,k):
        self.key="B"
        self.step=0
        rng=np.random.default_rng(9300)
        self.params=[rng.normal(size=(64,32))/8,np.zeros((32,k)),np.zeros(k)]
        self.m=[np.zeros_like(v) for v in self.params]
        self.v=[np.zeros_like(v) for v in self.params]


@dataclass(frozen=True)
class Model:
    kind:str
    p:np.ndarray
    counts:np.ndarray
    w:object
    threshold:object

    def act(self,x):
        base=x@self.p
        if self.kind=="prior":
            total=base
        elif self.kind=="direct":
            total=base+normalize(x)@self.w
        elif self.kind=="bp":
            total=self.w.scores(x,x@(64*self.p))
        else:
            require(self.kind=="ridge","arm")
            total=x@self.w
        pred,back=decision(base,total,self.counts,self.threshold)
        return pred,margin(base,total,pred,back)


def head(p,totals,params):
    beta,rho,t=params
    require(beta in STRENGTH and rho in MIX and t in THRESHOLD,"parameters")
    c,h=totals.directions()
    return Model("direct",p,totals.n,beta*((1-rho)*c+rho*h),t)


def fit(kind,x,y,p,params):
    k=p.shape[1]
    require(p.shape==(64,k) and kind in ARMS,"prior")
    if kind=="direct":
        return head(p,collect(x,y,k),params)
    counts=np.bincount(y.astype(int),minlength=k)
    if kind=="bp":
        w=Residual(k)
        w.reach(x,x@(64*p),np.eye(k)[y],16)
    elif kind=="ridge":
        w=np.linalg.solve(x.T@x+64*np.eye(64),x.T@np.eye(k)[y]+128*p)
    else:
        w=None
    return Model(kind,p,counts,w,None)


def rank(row):
    beta,rho,t,g,h,m=row
    return g-sqrt(h),g,-m,-beta,-rho,t


def select(x,y,p,dev,target):
    k=p.shape[1]
    totals=collect(x,y,k)
    c,h=totals.directions()
    prior=dev@p
    a=winner(prior)
    correct=a==target
    u=normalize(dev)
    rows=[]
    for beta,rho in product(STRENGTH,MIX):
        z=prior+u@(beta*((1-rho)*c+rho*h))
        for t in THRESHOLD:
            action,_=decision(prior,z,totals.n,t)
            hit=action==target
            rows.append([beta,rho,t,int(hit.sum()-correct.sum()),int((hit!=correct).sum()),
                         int((action!=a).sum())])
    best=max(rows,key=rank)
    return dict(prior=int(correct.sum()),params=best[:3],gain=best[3],grid=rows)
