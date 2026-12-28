"""Contrast incidence and principal subproblems. Scalar accounting uses four logical peers."""
from collections import defaultdict
from dataclasses import dataclass
from itertools import combinations
from math import sqrt
import numpy as np

from cell_kernel import normalize
from massive_panel import require
from menu_direct import Model,winner
from rival_edit import factors


@dataclass(frozen=True)
class Interactions:
    u:np.ndarray
    v:np.ndarray
    label:np.ndarray
    gap:np.ndarray
    first:np.ndarray
    last:np.ndarray
    product:np.ndarray
    peers:np.ndarray

    def take(self,mask):
        require(mask.dtype==bool and mask.shape==(len(self.u),),"active rows")
        idx=mask.cumsum()-1
        keep=mask[self.first]&mask[self.last]
        return Interactions(self.u[mask],self.v[mask],self.label[mask],self.gap[mask],
                            idx[self.first[keep]],idx[self.last[keep]],self.product[keep],
                            self.peers[mask])

    def multiply(self,x,ridge):
        i,j=self.first,self.last
        n=len(x)
        require(n==len(self.u),"vector")
        diagonal=(ridge+2*np.sum(self.u*self.u,axis=1))*x
        return (diagonal+np.bincount(i,self.product*x[j],minlength=n)
                +np.bincount(j,self.product*x[i],minlength=n))

    def fit(self,p,params):
        margin,ridge,anchor,guard=params
        require(anchor==0 and ridge>0,"principal deletion needs fixed identity metric")
        d=np.maximum(0,margin-self.gap)
        coeff,steps,res=cg(lambda x:self.multiply(x,ridge),d)
        w=self.u.T@(coeff[:,None]*self.v)
        n=np.bincount(self.label.astype(int),minlength=p.shape[1])
        return Model("direct",p,n,w,guard),steps,res

    def traffic(self):
        a,b=self.first,self.last
        other=self.peers[a]!=self.peers[b]
        need=set()
        for i,j in zip(a[other],b[other],strict=True):
            need.add((int(i),int(self.peers[j])))
            need.add((int(j),int(self.peers[i])))
        n=len(self.u)
        seen,c=np.unique(self.peers,return_counts=True)
        total=int((n*n-c@c)//2)
        return dict(vertices=n,arcs=len(a),cross=int(other.sum()),dense_cross=total,
                    scalars=len(need),broadcast=n*(len(seen)-1),largest=int(max(c,default=0)))


def build(x,y,p,peers):
    require(peers.shape==(len(y),) and set(peers)<={1,2,4,8},"peers")
    u,v,gap,_=factors(x,y,p)
    # Index endpoints by action. Opposite signs, reversed edges, parallel
    # edges and a shared endpoint on either side all contribute.
    postings=defaultdict(list)
    for i,row in enumerate(v):
        for a in np.flatnonzero(row):
            postings[int(a)].append((i,row[a]))
    pairs=defaultdict(float)
    for group in postings.values():
        for (i,si),(j,sj) in combinations(group,2):
            pairs[i,j]+=si*sj
    first=np.array([i for i,j in pairs],int)
    last=np.array([j for i,j in pairs],int)
    coefficient=np.array(list(pairs.values()),float)
    require(np.isin(abs(coefficient),[1,2]).all(),"nonzero signed multiplicity")
    prod=np.einsum("ij,ij->i",u[first],u[last])*coefficient
    return Interactions(u,v,y,gap,first,last,prod,peers)


def cg(apply,d):
    x=np.zeros_like(d,dtype=float)
    r=d.astype(float).copy()
    direction=r.copy()
    rr=float(r@r)
    for j in range(4*len(d)+25):
        if rr<=1.e-24:
            norm=float(np.linalg.norm(d-apply(x)))
            require(norm<2.e-11,"actual residual")
            return x,j,norm
        t=apply(direction)
        value=direction@t
        require(value>0,"positive definite")
        step=rr/value
        x+=step*direction
        r-=step*t
        old,rr=rr,float(r@r)
        direction=r+(rr/old)*direction
    raise ValueError("no convergence")


def stable(head,residual,ridge,x):
    prior=x@head.p
    z=prior+normalize(x)@head.w
    a=winner(prior)
    b=winner(z)
    rows=np.arange(len(x))
    ranked=z-1.e-10*np.arange(z.shape[1])
    top=ranked[rows,b].copy()
    ranked[rows,b]=-np.inf
    gap=top-ranked.max(axis=1)
    guard=(a!=b)&(head.counts[a]>0)&(head.counts[b]>0)
    adjusted=(z[rows,b]-z[rows,a])-head.threshold/np.sqrt(np.maximum(1,head.counts[b]))
    active=np.where(guard,np.minimum(gap,abs(adjusted)),gap)
    return int((active>residual/sqrt(2*ridge)).sum()),float(active.min())
