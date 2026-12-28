"""Update class directions and pooled within-action scatter without backpropagation."""
from dataclasses import dataclass
from itertools import product
import numpy as np

from cell_kernel import normalize
from massive_match_fit import MULTIPLIER,EPOCHS
from massive_panel import digest,require
from menu_direct import Residual,decision,winner

SMOOTH=(.5,1.,2.,4.,8.,16.)
WEIGHTS=(0.,1.,4.,16.)
MIX=(0.,.5)
WIDTHS=(0,32,64)


def presentations(x,p,width):
    require(type(width) is int and width in (0,3) and p.shape[0]==64 and p.shape[1]>=3,"options")
    normalize(x)
    z=x@p
    require(np.isfinite(z).all(),"menu")
    return np.argsort(-z+1e-10*np.arange(z.shape[1]),axis=1,kind="stable")[:,:width].copy()


def confirmed(options,selection,k):
    require(options.ndim==2 and options.shape[1] in (0,3) and type(k) is int and k>=3
            and selection.shape==(len(options),) and np.issubdtype(options.dtype,np.integer)
            and np.issubdtype(selection.dtype,np.signedinteger)
            and ((selection>=-1)&(selection<options.shape[1])).all()
            and ((options>=0)&(options<k)).all()
            and (np.diff(np.sort(options.astype(int),axis=1),axis=1)>0).all(),"responses")
    y=np.full(len(options),-1,dtype=int)
    take=selection>=0
    y[take]=options[take,selection[take]]
    return y


def combine(old,sources,additional,k):
    require(old.shape==sources.shape==additional.shape and old.ndim==1
            and all(np.issubdtype(v.dtype,np.signedinteger) for v in (old,sources,additional))
            and ((sources>=0)&(sources<=7)).all()
            and np.array_equal(old>=0,sources!=0) and
            all(((v>=-1)&(v<k)).all() for v in (old,additional)),"provenance")
    both=(old>=0)&(additional>=0)
    require(np.array_equal(old[both],additional[both]),"two approved answers disagree")
    return np.maximum(old,additional),sources.astype(int)|(8*(additional>=0))


@dataclass(frozen=True)
class Moments:
    xx:np.ndarray
    sums:np.ndarray
    count:np.ndarray

    def merge(self,other,sign=1):
        require(type(sign) is int and sign in (-1,1) and
                self.count.shape==other.count.shape,"moments")
        n=self.count+sign*other.count
        require((n>=0).all(),"withdrawal counts")
        return Moments(self.xx+sign*other.xx,self.sums+sign*other.sums,n)

    def scatter(self):
        return self.xx-(self.sums/np.maximum(self.count,1))@self.sums.T


def collect(x,y,k):
    require(type(k) is int and k>=2 and y.shape==(len(x),)
            and np.issubdtype(y.dtype,np.integer) and ((y>=0)&(y<k)).all(),"classes")
    u=normalize(x)
    return Moments(u.T@u,u.T@np.eye(k)[y],np.bincount(y.astype(int),minlength=k))


@dataclass(frozen=True)
class Metric:
    p:np.ndarray
    counts:np.ndarray
    w:np.ndarray

    def act(self,x):
        return decision(x@self.p,normalize(x)@self.w,self.counts,None)


def directions(t,p,weight,smooth):
    require(weight in WEIGHTS and smooth in SMOOTH and p.shape==(64,len(t.count))
            and np.isfinite(p).all() and (p[-1]==0).all()
            and np.max(abs(np.linalg.norm(p[:-1],axis=0)-.25))<1.e-10,"prior")
    metric=np.eye(63)+(weight*63/max(1,int(t.count.sum())))*t.scatter()
    centers=4*smooth*p[:-1]+t.sums
    v=np.linalg.solve(metric,centers)
    lengths=(centers*v).sum(axis=0)
    require(np.isfinite(lengths).all() and (lengths>0).all(),"degenerate centroid")
    return v/np.sqrt(lengths)


def from_stats(t,p,params):
    weight,smooth,mix=params
    require(mix in MIX,"blend")
    w=directions(t,p,weight,smooth)
    return Metric(p,t.count,(1-mix)*w+mix*(4*p[:-1]))


def fit(x,y,p,params):
    return from_stats(collect(x,y,p.shape[1]),p,params)


@dataclass(frozen=True)
class Gradient:
    p:np.ndarray
    counts:np.ndarray
    net:Residual
    scale:int

    def act(self,x):
        z=self.net.scores(x,x@(self.scale*self.p))
        return decision(x@self.p,z,self.counts,None)


def network(k,width):
    require(width in WIDTHS,"width")
    if width==32:
        return Residual(k)
    model=Residual(k)
    if width==0:
        model.key="L"
        model.params=[np.zeros((64,k))]
    else:
        model.params=[np.random.default_rng(9300).normal(size=(64,width))/8,
                      np.zeros((width,k)),np.zeros(k)]
    model.m=[np.zeros_like(v) for v in model.params]
    model.v=[np.zeros_like(v) for v in model.params]
    return model


def gradient(x,y,p,params):
    width,scale,step=params
    require(len(y)>0 and scale in MULTIPLIER and step in EPOCHS,"optimizer")
    k=p.shape[1]
    m=network(k,width)
    m.reach(x,x@(scale*p),np.eye(k)[y],step)
    return Gradient(p,np.bincount(y.astype(int),minlength=k),m,scale)


def select(train,dev,truth,which):
    x,y,p=train
    k=p.shape[1]
    prior=winner(dev@p)
    rows=[]
    def add(params,model):
        a=model.act(dev)[0]
        rows.append(dict(params=list(params),hits=int((a==truth).sum()),
                         lost=int(((prior==truth)&(a!=truth)).sum()),
                         changes=int((a!=prior).sum()),actions=digest(a.tolist())))
    if which=="metric":
        t=collect(x,y,k)
        for weight,smooth in product(WEIGHTS,SMOOTH):
            v=directions(t,p,weight,smooth)
            for mix in MIX:
                add((weight,smooth,mix),Metric(p,t.count,(1-mix)*v+mix*(4*p[:-1])))
    else:
        require(which=="bp" and len(y)>0,"arm")
        c=np.bincount(y.astype(int),minlength=k)
        hot=np.eye(k)[y]
        for width,scale in product(WIDTHS,MULTIPLIER):
            m=network(k,width)
            base=x@(scale*p)
            for step in EPOCHS:
                m.reach(x,base,hot,step)
                add((width,scale,step),Gradient(p,c,m,scale))
    require(len(rows)==48,"equal development grids")
    return dict(rows=rows,best=min(rows,key=lambda r:(-r["hits"],r["lost"],r["changes"],r["params"])))
