"""Unit-norm readouts in a mixed linear/quadratic feature space and matched BP."""
from dataclasses import dataclass
from itertools import product
import numpy as np

from massive_match_fit import BP,EPOCHS,MULTIPLIER
from massive_panel import digest,require
from menu_direct import decision,winner

POWER=(0.,.25,.5,.75)
SMOOTH=(.25,.5,1.,2.,4.,8.)
MIX=(0.,.5)
HIDDEN=(0,32,64)


def unit(x):
    r=np.linalg.norm(x,axis=1,keepdims=True)
    require(x.ndim==2 and x.shape[1]>0 and np.isfinite(r).all() and (r>0).all(),"nonzero vectors")
    return x/r


def validate(u,y,p):
    require(u.ndim==p.ndim==2 and u.shape[1]==p.shape[1] and len(p)>=2 and len(u)>0 and
            y.shape==(len(u),) and np.issubdtype(y.dtype,np.signedinteger) and
            ((y>=0)&(y<len(p))).all(),"training")
    for q in (u,p):
        require(np.isfinite(q).all() and np.max(abs(np.linalg.norm(q,axis=1)-1))<1e-8,"unit norm")


def anchors(u,y,p):
    validate(u,y,p)
    # Group rows once for both the within-class norms and the inference sums.
    ix=np.argsort(y,kind="stable")
    v=u[ix]
    count=np.bincount(y,minlength=len(p))
    classes=np.flatnonzero(count)
    start=(count.cumsum()-count)[classes]
    norms=np.zeros((2,len(p)))
    cross=np.zeros_like(norms)
    sums=np.zeros_like(p)
    for j,i in zip(classes,start,strict=True):
        rows=v[i:i+count[j]]
        sums[j]=rows.sum(axis=0)
        h=rows@rows.T
        t=rows@p[j]
        norms[:,j]=h.sum(),np.square(h).sum()
        cross[:,j]=t.sum(),np.square(t).sum()
    return count,classes,start,v,sums,norms,cross


@dataclass(frozen=True)
class Readout:
    p:np.ndarray
    count:np.ndarray
    classes:np.ndarray
    start:np.ndarray
    vectors:np.ndarray
    w:np.ndarray
    factor:np.ndarray
    beta:float

    def scores(self,x):
        out=x@self.w.T
        if self.vectors.size:
            for i in range(0,len(x),256):
                q=x[i:i+256]
                nonlinear=self.beta*np.square(q@self.p.T)
                nonlinear[:,self.classes]+=np.add.reduceat(np.square(q@self.vectors.T),self.start,axis=1)
                out[i:i+len(q)]+=nonlinear*self.factor
        return out

    def act(self,x):
        return decision(x@self.p.T,self.scores(x),self.count,None)[0]


def readout(t,p,params):
    rho,beta,mix=params
    require(rho in POWER and beta in SMOOTH and mix in MIX,"direct grid")
    count,classes,start,v,sums,norms,cross=t
    weights=np.array([1-rho,rho])
    size=beta**2+weights@(norms+2*beta*cross)
    require((size>1e-12).all(),"positive anchor norm")
    scale=(1-mix)/np.sqrt(size)
    w=mix*p+(1-rho)*scale[:,None]*(sums+beta*p)
    return Readout(p,count,classes,start,v if rho else np.empty((0,v.shape[1])),w,rho*scale,beta)


def direct(u,y,p,params):
    return readout(anchors(u,y,p),p,params)


def network(d,k,width):
    require(width in HIDDEN and k>=2 and d>=2,"shape")
    m=BP("L",64)
    m.params=[np.zeros((d,k))]
    if width:
        m.key="B"
        m.params=[np.random.default_rng(9300).normal(size=(d,width))/np.sqrt(d),
                  np.zeros((width,k)),np.zeros(k)]
    m.m=[np.zeros_like(q) for q in m.params]
    m.v=[np.zeros_like(q) for q in m.params]
    return m


def bp_rows(u):
    return np.column_stack([4*u,np.ones(len(u))])


@dataclass(frozen=True)
class Backprop:
    p:np.ndarray
    count:np.ndarray
    net:BP
    multiplier:int

    def act(self,x):
        initial=x@self.p.T
        fitted=self.net.scores(bp_rows(x),self.multiplier*initial)
        return decision(initial,fitted,self.count,None)[0]


def gradient(u,y,p,params):
    validate(u,y,p)
    width,scale,n=params
    require(scale in MULTIPLIER and n in EPOCHS,"BP grid")
    m=network(u.shape[1]+1,len(p),width)
    m.reach(bp_rows(u),scale*(u@p.T),np.eye(len(p))[y],n)
    return Backprop(p,np.bincount(y,minlength=len(p)),m,scale)


def choose(u,y,p,x,truth):
    validate(u,y,p)
    initial=x@p.T
    prior=winner(initial)
    grids={"edit":[],"bp":[]}
    def log(kind,params,actions):
        grids[kind].append(dict(params=list(params),hits=int((actions==truth).sum()),
            lost=int(((prior==truth)&(actions!=truth)).sum()),changes=int((actions!=prior).sum())))
    t=anchors(u,y,p)
    count,classes,start,v,sums,_,_=t
    # Reuse both Gram sums for all 48 development choices.
    part=x@sums.T
    sq=np.zeros_like(part)
    for i in range(0,len(x),256):
        sq[i:i+256,classes]=np.add.reduceat(np.square(x[i:i+256]@v.T),start,axis=1)
    for rho,beta,mix in product(POWER,SMOOTH,MIX):
        params=(rho,beta,mix)
        size=beta**2+np.array([1-rho,rho])@(t[-2]+2*beta*t[-1])
        z=(1-rho)*(part+beta*initial)+rho*(sq+beta*np.square(initial))
        pred=decision(initial,(1-mix)*z/np.sqrt(size)+mix*initial,count,None)[0]
        log("edit",params,pred)
    train=bp_rows(u)
    offset=u@p.T
    onehot=np.eye(len(p))[y]
    for width,scale in product(HIDDEN,MULTIPLIER):
        m=network(train.shape[1],len(p),width)
        for n in EPOCHS:
            m.reach(train,scale*offset,onehot,n)
            log("bp",(width,scale,n),Backprop(p,count,m,scale).act(x))
    best={}
    for key,fitter in (("edit",direct),("bp",gradient)):
        rows=grids[key]
        require(len(rows)==48,"budget")
        top=min(rows,key=lambda r:(-r["hits"],r["lost"],r["changes"],r["params"]))
        a=fitter(u,y,p,top["params"]).act(x)
        require(int((a==truth).sum())==top["hits"] and int((a!=prior).sum())==top["changes"]
                and int(((a!=truth)&(prior==truth)).sum())==top["lost"],"consistent selection")
        best[key]=dict(**top,actions=digest(a.tolist()))
    return dict(grids=grids,best=best,prior=int((prior==truth).sum()),size=len(x))
