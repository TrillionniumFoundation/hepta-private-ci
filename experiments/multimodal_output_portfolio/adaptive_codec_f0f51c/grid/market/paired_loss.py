"""Tighter omission bounds when two policies actually reuse the same model."""

from dataclasses import dataclass
import math

import numpy as np

import omission

L=math.exp(-4)


@dataclass(frozen=True)
class Root:
    fixed: np.ndarray
    coefficients: np.ndarray


def value(n,s):
    inner=omission.phi(n,s).sum(-1)
    counts=n.sum(-1)
    outer=omission.phi(counts,inner)
    rate=(1-2*inner/np.maximum(counts,1))[:,None]*(1-2*s/np.maximum(n,1))
    return outer,inner,rate


def delta(n,k,a):
    c=a.coefficients
    scale=k[...,None]*c[None]/4
    origin=a.fixed+k/4
    lo=origin-scale.sum(-1)
    hi=origin-scale.sum(-1)*L
    if ((n==0)&((abs(lo)>1e-10)|(abs(hi)>1e-10))).any():
        raise ValueError("empty")
    dl=value(n,hi)[2]
    dh=value(n,lo)[2]
    if (dl<0).any() or (dh<dl-1e-14).any():
        raise ValueError("gradient range")
    return origin,scale,dl[...,None]*scale,dh[...,None]*scale


def at(n,origin,scale,x,r):
    """A center and a nonnegative half-width in shared exponential coordinates."""
    s=origin-(x*scale).sum(-1)
    u=(r*scale).sum(-1)
    v,h,d=value(n,s)
    h_lo=omission.phi(n,s-u).sum(-1)
    h_hi=omission.phi(n,s+u).sum(-1)
    total=n.sum(-1)
    inner_loss=(u*u/np.maximum(n,1)).sum(-1)*(1-2*h/np.maximum(total,1))
    bound=inner_loss+np.maximum(h_hi-h,h-h_lo)**2/np.maximum(total,1)
    return v,d[...,None]*scale,bound,omission.phi(total,h_lo),omission.phi(total,h_hi)


def extremes(n0,add,a,b):
    n=n0+add
    s,c,al,ah=delta(n,add,a)
    t,e,bl,bh=delta(n,add,b)
    # Derivative of A minus B wrt the shared exp(-4*g) is B-rate minus A-rate.
    # A guard around zero leaves ambiguous signs free.
    direction=(bl-ah>1e-13).astype(float)-(al-bh>1e-13).astype(float)
    free=direction==0
    radius=free*((1-L)/2)
    edge=[]
    for sign in (-1,1):
        center=(1+L)/2+(sign*(1-L)/2)*direction
        u,da,ra,ua,ub=at(n,s,c,center,radius)
        v,db,rb,va,vb=at(n,t,e,center,radius)
        linear=(abs(da-db)*radius).sum((1,2))
        if sign<0:
            edge.append(np.maximum(ua-vb,u-v-linear-ra))
        else:
            edge.append(np.minimum(ub-va,u-v+linear+rb))
    if (edge[0]>edge[1]+1e-10).any():
        raise ArithmeticError("negative width")
    return np.column_stack(edge)


def compress(grid):
    """Repeatedly occurring allocations for a single root share one calculation."""
    m=grid.extra
    idx=np.array([
        (a,b,c,d) for a in range(m+1) for b in range(m-a+1)
        for c in range(m-a-b+1) for d in range(m-a-b-c+1)
    ],dtype=np.int64)
    stride=(m+1)**np.arange(4)
    keys=idx@stride
    order=np.argsort(keys)
    lookup=order[np.searchsorted(keys[order],grid.cells@stride)]
    if not np.array_equal(idx[lookup],grid.cells):
        raise ValueError("composition")
    return idx,lookup


def paired(rows,left,right,grid):
    """Mass shape S x 4 x 4, coeff shape S x 4 x 4 x common physical outcome."""
    if (
        rows.shape!=(4,4) or rows.sum()<=0 or (rows<0).any()
        or left[0].shape!=right[0].shape or left[1].shape!=right[1].shape
        or left[1].shape[:3]!=left[0].shape or left[1].ndim!=4
        or left[0].shape[1:]!=(4,4) or len(left[0])==0
    ):
        raise ValueError("pair")
    for mass,kernel in (left,right):
        fee=kernel.sum(-1)
        if (
            not (kernel>=0).all() or not np.isfinite(mass).all()
            or (fee<1-1e-12).any() or (fee>math.exp(2/32)+1e-12).any()
            or (mass<rows*(1-fee)/4-1e-9).any()
            or (mass>rows*(1-L*fee)/4+1e-9).any()
        ):
            raise ValueError("kernel")
    x,lookup=compress(grid)
    curves=np.zeros((2,len(grid.cells),2))
    for b in range(4):
        acc=np.zeros((len(x),2))
        for seed in range(len(left[0])):
            a=Root(left[0][seed,b],left[1][seed,b])
            d=Root(right[0][seed,b],right[1][seed,b])
            if np.array_equal(a.fixed,d.fixed) and np.array_equal(a.coefficients,d.coefficients):
                continue
            for begin in range(0,len(x),1024):
                sl=slice(begin,begin+1024)
                acc[sl]+=extremes(rows[b],x[sl],a,d)
        curves[b//2]+=acc[lookup[:,b%2]]
    curves/=len(left[0])*(rows.sum()+grid.extra*2)
    lower=np.minimum.reduceat(curves[:,:,0],grid.begin,axis=1).sum(0).min()
    upper=np.maximum.reduceat(curves[:,:,1],grid.begin,axis=1).sum(0).max()
    return [float(lower),float(upper)]
