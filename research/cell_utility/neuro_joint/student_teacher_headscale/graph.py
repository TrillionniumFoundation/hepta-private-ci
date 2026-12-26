"""Monotone bounded readout potentials. No dependence on test-time vocabulary flags."""
import numpy as np

from ..student_teacher_headstep import run as r

c,b,m,check=r.c,r.b,r.m,r.check
LIMIT=c.CAP
NONE=1<<54


def systems(keys,d):
    deltas=[]
    pairs=[]
    for (_,x),_ in keys:
        y=[m.r.dot(v,d) for v in x]
        i=y.index(max(y))
        for j,opponent in enumerate(x):
            if i==j:
                continue
            deltas.append([u-v for u,v in zip(x[i],opponent,strict=True)])
            pairs.append((i,j,y[i]-y[j]))
    matrix=np.asarray(deltas,dtype=np.int64)
    coeff=np.asarray(pairs,dtype=np.int64)
    check(coeff[:,2].min()>=0 and coeff[:,2].max()<=204)
    return matrix,coeff


def deficits(base,system):
    matrix,terms=system
    needed=(terms[:,0]>terms[:,1]).astype(np.int64)-base@matrix.T
    return needed


def pure(base,d,system):
    need=deficits(base,system)
    gain=system[1][:,2]
    positive=gain>0
    possible=(need[:,~positive]<=0).all(axis=1)
    t=np.maximum(0,(-((-need[:,positive])//gain[positive])).max(axis=1,initial=0))
    return np.where(possible&(t<=c.bound(base,d)),t,-1)


def reduce_arcs(system,base):
    demand=deficits(base,system)
    kind=system[1]
    i=np.lexsort(kind.T[::-1])
    ordered=kind[i]
    starts=np.flatnonzero(np.r_[True,(ordered[1:]!=ordered[:-1]).any(axis=1)])
    endpoints=ordered[starts]
    changes=np.flatnonzero(np.r_[True,(endpoints[1:,:2]!=endpoints[:-1,:2]).any(axis=1)])
    return endpoints[changes,:2],changes,endpoints[:,2],np.maximum.reduceat(demand[:,i],starts,axis=1)


def graph(arcs,t,cap=LIMIT):
    ends,changes,gain,demand=arcs
    n=len(t)
    g=np.full((n,7,7),NONE,dtype=np.int64)
    idx=np.arange(7)
    g[:,idx,idx]=0
    a=ends[:,0]
    b=ends[:,1]
    g[:,a,b]=np.minimum.reduceat(t[:,None]*gain-demand,changes,axis=1)
    g[:,idx[:-1],idx[1:]]=np.minimum(g[:,idx[:-1],idx[1:]],0)
    g[:,6,0]=np.minimum(g[:,6,0],cap)
    return g


def closure(g):
    # With 7 pivots and at most 204*(2*8Q)+2*85*4*8Q+1 per finite edge, even
    # a negative cycle expanded by 2**7 remains strictly smaller than the sentinel.
    check((204*2*LIMIT+2*85*4*LIMIT+1)*128<NONE)
    d=g.copy()
    for k in range(7):
        l=d[:,:,k,None].copy()
        h=d[:,None,k,:].copy()
        d=np.minimum(d,np.where((l==NONE)|(h==NONE),NONE,l+h))
    return np.all(d.diagonal(axis1=1,axis2=2)>=0,axis=1),d[:,0,:]


def solve(arcs,maximum):
    check(maximum.min()>=0 and maximum.max()<=2*LIMIT)
    ready,_=closure(graph(arcs,maximum))
    low=-np.ones(len(maximum),dtype=np.int64)
    high=maximum.copy()
    while (high-low>1).any():
        active=high-low>1
        mid=(high+low)//2
        ok,_=closure(graph(arcs,mid))
        low=np.where(active&~ok,mid,low)
        high=np.where(active&ok,mid,high)
    ok,potential=closure(graph(arcs,high))
    check(np.array_equal(ok,ready))
    if ok.any():
        valid=potential[ok]
        check((valid[:,0]==0).all() and (np.diff(valid,axis=1)<=0).all() and valid[:,6].min()>=-LIMIT)
        check((valid[:,None,:]-valid[:,:,None]<=graph(arcs,high)[ok]).all())
    return np.where(ok,high,-1),np.where(ok[:,None],potential,0)
