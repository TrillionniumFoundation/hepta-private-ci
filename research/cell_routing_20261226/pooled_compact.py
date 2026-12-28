"""Exact row-space implementation of the frozen within-class readout.

Local factors reveal feature information. This is an in-process reference
for public fixtures only.
"""
from dataclasses import dataclass
from math import sqrt

import numpy as np

from massive_panel import require
from pooled_edit import Pooled
from wide_edit import unit,validate
from wide_source import pin


def contrasts(u):
    """A Helmert basis without its mean row, applied without a square matrix."""
    if len(u)<=1:
        return np.empty((0,u.shape[1]),dtype=np.float64)
    j=np.arange(1,len(u),dtype=np.float64)[:,None]
    return (np.cumsum(u[:-1],axis=0)-j*u[1:])/np.sqrt(j*(j+1))


def solve(rows,rhs,reg):
    # Solve on the smaller space. Woodbury keeps null-space components.
    m,d=rows.shape
    require(rhs.ndim==2 and rhs.shape[1]==d and reg>0 and np.isfinite(reg),"shape")
    if m==0:
        return rhs/reg
    if m>=d:
        return np.linalg.solve(rows.T@rows+reg*np.eye(d),rhs.T).T
    reduced=np.linalg.solve(rows@rows.T+reg*np.eye(m),rows@rhs.T)
    return (rhs-reduced.T@rows)/reg


def local(u,y,p,params):
    mode,reg,beta=params
    require(mode=="within" and reg>0 and beta>0,"within")
    validate(u,y,p)
    k=len(p)
    counts=np.bincount(y,minlength=k)
    total=np.eye(k)[y].T@u
    # With enough demonstrations use the cheaper feature-space path directly.
    if len(u)-int((counts!=0).sum())>=u.shape[1]:
        g=u.T@u-total.T@(total/np.maximum(counts[:,None],1))
        w=np.linalg.solve(g+reg*np.eye(len(g)),(total+beta*p).T).T
    else:
        rows=np.vstack([contrasts(u[y==i]) for i in range(k)])
        w=solve(rows,total+beta*p,reg)
    return Pooled(p,counts,unit(w))


@dataclass(frozen=True)
class Block:
    worker:int
    basis:tuple
    count:np.ndarray
    sums:np.ndarray
    rows:np.ndarray

    def payload_size(self):
        # Array data only. Count supplies label order and the row partition.
        return self.count.nbytes+self.sums.nbytes+self.rows.nbytes


def encode(worker,u,y,p,origin):
    validate(u,y,p)
    require(u.dtype==p.dtype==np.float64 and type(worker) is int and worker>=0,"worker")
    count=np.bincount(y,minlength=len(p)).astype(np.int64)
    groups=[u[y==i] for i in np.flatnonzero(count)]
    rows=np.vstack([contrasts(group) for group in groups])
    sums=np.stack([group.sum(0) for group in groups])
    return Block(worker,(pin(p),pin(origin)),count,sums,rows)


def assemble(parts,workers,p,origin,params):
    mode,reg,beta=params
    k,d=p.shape
    require(mode=="within" and reg>0 and beta>0,"within")
    require(len(parts)==len(workers)>0 and len(set(workers))==len(workers)
            and set(workers)=={b.worker for b in parts},"membership")
    basis=(pin(p),pin(origin))
    totals=np.zeros_like(p)
    n=np.zeros(k,dtype=np.int64)
    rows=[]
    for block in sorted(parts,key=lambda b:b.worker):
        a=block.count
        require(block.basis==basis and a.shape==(k,) and a.dtype==np.int64
                and (a>=0).all(),"basis or count")
        ids=np.flatnonzero(a)
        require(len(ids)>0 and block.sums.shape==(len(ids),d) and
                block.rows.shape==(sum(map(int,a))-len(ids),d) and
                all(arr.dtype==np.float64 and np.isfinite(arr).all()
                    for arr in (block.sums,block.rows)),"factor shape")
        rows.append(block.rows)
        for i,h in zip(ids,block.sums,strict=True):
            m,r=int(n[i]),int(a[i])
            if m:
                # Parallel centered sum of squares identity. Each merge adds
                # exactly one direction between the two class means.
                rows.append((totals[i]/m-h/r)*sqrt(m*r/(m+r)))
            totals[i]+=h
            n[i]+=r
    factors=np.vstack(rows)
    require(len(factors)==int(n.sum())-int((n>0).sum()),"row dimension")
    w=solve(factors,totals+beta*p,reg)
    return Pooled(p,n,unit(w))


def rebuild(raw,labels,names,placement,workers,params,origin=None):
    # Each active worker supplies the count and unnormalized feature sum.
    # Re-evaluate unit vectors after an origin change. No stale factors reused.
    groups=[placement==j for j in workers]
    require(len(set(workers))==len(workers)>0 and all(g.any() for g in groups),"cohort")
    if origin is None:
        origin=sum((raw[g].sum(0) for g in groups),np.zeros(raw.shape[1]))/sum(
            int(g.sum()) for g in groups)
    p=unit(names-origin)
    blocks=[encode(j,unit(raw[g]-origin),labels[g],p,origin) for j,g in zip(workers,groups,strict=True)]
    return assemble(blocks,workers,p,origin,params),origin,blocks
