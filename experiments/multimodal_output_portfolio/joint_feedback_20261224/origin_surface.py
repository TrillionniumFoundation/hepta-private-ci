"""Fit initial values then search the whole three-head adjustment lattice."""
from itertools import product
import numpy as np
from scipy.spatial.distance import cdist

from optional_motion import Reduce,U,V,first
from tree_policy import require

GRID=np.array(list(product(np.arange(5)/4.,repeat=3)))
CENTER=np.array(list(product((-2.,0.,2.),repeat=3)))


def feature(x,local):
    if not local:
        return np.column_stack((np.ones(len(x)),x))
    delta=x[:,None]-CENTER
    weights=np.prod(np.maximum(0.,1.-.5*abs(np.clip(x,-2.,2.)[:,None]-CENTER)),2)
    require(abs(weights.sum(1)-1.).max()<2.e-15,"partition")
    # Shared intercept, 27 local constants and 27 local, unclipped tangent planes.
    return np.column_stack((np.ones(len(x)),weights,(delta*weights[...,None]).reshape(len(x),-1)))


class Calibration:
    def __init__(self,x,y,w,m,s):
        require(x.shape==y.shape==(len(w),3) and w.min()>0. and abs(w.sum()-1.)<1.e-12,"fit")
        self.x,self.y,self.w=x,y,w
        self.m,self.s=m,s
        self.knots=self.encode(x)
        self.coeff=[]
        for local in (False,True):
            a=feature(self.knots,local)
            l=np.eye(a.shape[1])*.001
            l[0,0]=0.
            lhs=(a.T*w)@a+l
            rhs=(a.T*w)@y
            u=np.linalg.solve(lhs,rhs)
            require(abs(lhs@u-rhs).max()<1.e-11,"ridge")
            self.coeff.append(u)

    def encode(self,x):
        return np.arcsinh((x-self.m)/self.s)

    def predict(self,x,local=True):
        return (feature(self.encode(x),local)@self.coeff[int(local)]).clip(0.,1.)

    def nearest(self,x,k=64):
        allrows=[]
        z=self.encode(x)
        for lo in range(0,len(z),32):
            d=cdist(z[lo:lo+32],self.knots)
            radius=np.partition(d,k-1,axis=1)[:,k-1]
            # Softened inverse Euclidean distance with .1 as its lower denominator.
            a=np.where(d<=radius[:,None],self.w/np.maximum(.1,d),0.)
            allrows.append((a@self.y)/a.sum(1)[:,None])
        return np.concatenate(allrows).clip(0.,1.)


class Market:
    def __init__(self,features,w):
        require(abs(w.sum()-1.)<1.e-12 and w.min()>0.,"mass")
        self.w=w
        self.b=.15+.6*features[:,np.arange(4),[12,13,14,13]].astype(float).clip(0.,1.)
        self.fine=features.copy()
        self.coarse=features.copy()
        self.coarse[:,2,12:14]=0.
        self.g=[]
        self.groups=[]
        for t in range(4):
            c=self.coarse[:,:t+1].reshape(len(w),-1)
            group=np.unique(c,axis=0,return_inverse=True)[1]
            self.g.append(Reduce(group,w))
            self.groups.append(group)
        self.inverse=[self.b[first(g),j] for j,g in enumerate(self.groups)]

    def value(self,y):
        require(y.ndim==3 and y.shape[1:]==(len(self.w),4),"panel")
        for t in (3,2,1,0):
            z=U(y[:,:,t],self.b[:,t])
            if t<3:
                z=(z+(3.-t)*U(v,self.b[:,t]))/(4.-t)
            v=V(self.g[t](z),self.inverse[t])[:,self.groups[t]]
        return V(U(v,.45)@self.w,.45)

    def scalar(self,y,paid=None):
        require(y.shape==(len(self.w),4),"scalar")
        def u(x,b):
            return x-b*(np.hypot(x-.6,.35)-.35)
        def v(z,b):
            d=z-.6-.35*b
            return .6+(d+b*np.sqrt(d*d+.35**2*(1.-b*b)))/(1.-b*b)
        for t in range(3,-1,-1):
            g=self.groups[t]
            if t==3 and paid is not None:
                code=self.fine.reshape(len(g),-1)
                fine=np.unique(code,axis=0,return_inverse=True)[1]
                g=np.where(paid,fine+g.max()+1,g)
            b=self.b[:,t]
            a=u(y[:,t],b)
            if t<3:
                a=(a+(3-t)*u(child,b))/(4-t)
            projected=np.bincount(g,self.w*a)[g]/np.bincount(g,self.w)[g]
            child=v(projected,b)
        return float(v(np.sum(u(child,.45)*self.w),.45))


def net_quality(text,physical,fee):
    overall=1.-(text+physical.sum(-1))/8.-.5*np.maximum(text,physical.max(-1))-fee
    return overall


def increment(level,order,residual):
    start=level[:,None,:]
    proposal=(start+residual).clip(0.,1.)
    return (order*(proposal-start)).cumsum(1)


def surface(market,x,level,scale,target):
    step=increment(level,x.order,x.offset)
    diff=level[:,None]-target[:,None]
    costs=np.square(diff[None]+np.arange(5)[:,None,None,None]/4.*step)/scale
    mse=np.einsum("kith,i->kh",costs,market.w)/4.
    each=tuple(np.argmin(mse,axis=0))
    j=int(np.ravel_multi_index(each,(5,5,5)))
    values=[]
    for start in range(0,125,8):
        keys=(GRID[start:start+8]*4).astype(int)
        err=np.stack([costs[keys[:,k],:,:,k] for k in range(3)],-1)
        values.extend(market.value(net_quality(x.text,err,x.fee)))
    best=int(np.argmax(values))
    actual=net_quality(x.text,np.square(diff+GRID[best]*step)/scale,x.fee)
    gap=float(abs(market.scalar(actual)-values[best]))
    require(gap<2.e-10 and len(values)==125 and np.isfinite(values).all(),"recursive repricing")
    return dict(mse=j,recursive=best,values=list(map(float,values)),loss=mse.tolist(),check=gap)
