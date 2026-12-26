"""Exact integer dynamic program over consecutive user-history agreement counts."""
from dataclasses import dataclass
from itertools import product
from math import lcm

import numpy as np

from ..student_personal import menu as u,moments as m

WEIGHT=8*u.SCALE
CAP=WEIGHT//50
MODES=("open","bernstein","endpoint")
BAD=-(1<<52)


@dataclass
class Choices:
    codes:np.ndarray
    totals:np.ndarray
    reward:np.ndarray
    errors:np.ndarray


def history(mu):
    values=[p for k in range(4) for p in m.history(mu,3,k)]
    scale=lcm(*(p.denominator for p in values))
    m.check(sum(values)==1 and all(p>=0 for p in values) and 0<scale<=1<<31)
    return np.array([int(p*scale) for p in values],np.int64).reshape(4,2)


def menu(table):
    """Each row maps eight equally likely contexts to one tree each."""
    m.check(table.shape==(8,3,2,4))
    codes=np.asarray(list(product(range(3),repeat=8)),dtype=np.int64)
    total=table[np.arange(8),codes].sum(axis=1)
    ok,cover,err,q=np.moveaxis(total,2,0)
    m.check(np.all(ok+err<=cover) and np.all(cover<=WEIGHT) and np.all(q<=2*WEIGHT))
    utility=10*(ok-err)-(WEIGHT-cover)-q
    _,first=np.unique(np.c_[utility,err],axis=0,return_index=True)
    idx=np.sort(first)
    return Choices(codes[idx],total[idx],utility[idx],err[idx])


def supported(errors,k,mode,cap):
    plus,minus=errors.T
    if mode=="open":
        return np.arange(len(errors))
    if mode=="endpoint":
        return np.flatnonzero((plus<=cap)&(minus<=cap))
    m.check(mode=="bernstein")
    # Other endpoint contributing to each coefficient is nonnegative.
    return np.flatnonzero(((k+1)*plus<=4*cap)&((4-k)*minus<=4*cap))


def beta4(pairs):
    """Four times each coefficient, positive convention in column zero."""
    m.check(pairs.shape[1:]==(4,2))
    beta=np.zeros((len(pairs),5),np.int64)
    beta[:,1:]+=pairs[:,:,0]*np.arange(1,5)
    beta[:,:4]+=pairs[:,:,1]*np.arange(4,0,-1)
    return beta


def predecessor(scores,prev_plus,cut):
    """Best predecessor with bounded positive-side risk. First on ties in sorted order."""
    order=np.argsort(prev_plus,kind="stable")
    sorted_scores=scores[:,order]
    prefix=np.maximum.accumulate(sorted_scores,axis=1)
    strict=np.c_[np.ones(len(scores),bool),sorted_scores[:,1:]>prefix[:,:-1]]
    hits=np.maximum.accumulate(np.where(strict,np.arange(len(order)),-1),axis=1)
    end=np.searchsorted(prev_plus[order],cut,side="right")-1
    valid=end>=0
    selected=order[hits[:,np.maximum(end,0)]]
    return np.where(valid,prefix[:,np.maximum(end,0)],BAD),selected


def optimal(weight,menu,mode,cap=CAP):
    """One exact integer objective per row, with different row denominators permitted."""
    n=len(weight)
    m.check(weight.shape==(n,4,2) and weight.dtype==np.int64 and np.all(weight>=0)
            and np.all(weight<=1<<31) and np.all(weight.sum(axis=(1,2))<=1<<31)
            and np.abs(menu.reward).max()<=12*WEIGHT)
    rows=np.arange(n)
    nodes=[]
    back=[]
    for k in range(4):
        idx=supported(menu.errors,k,mode,cap)
        m.check(len(idx)>0)
        value=weight[:,k,:]@menu.reward[idx].T
        if k:
            if mode=="bernstein":
                cut=(4*cap-(4-k)*menu.errors[idx,1])//k
                best,origin=predecessor(scores,menu.errors[nodes[-1],0],cut)
                back.append(origin)
                value=np.where(best==BAD,BAD,best+value)
            else:
                top=scores.argmax(axis=1)
                value+=scores[rows,top,None]
                back.append(np.broadcast_to(top[:,None],value.shape))
        nodes.append(idx)
        scores=value
    j=scores.argmax(axis=1)
    winner=scores[rows,j]
    m.check(np.all(winner>BAD))
    paths=[nodes[-1][j]]
    for k in range(2,-1,-1):
        j=back[k][rows,j]
        paths.append(nodes[k][j])
    path=np.column_stack(paths[::-1])
    m.check(np.array_equal(winner,(weight*menu.reward[path]).sum(axis=(1,2))))
    if mode!="open":
        m.check(np.max(beta4(menu.errors[path]))<=4*cap)
    if mode=="endpoint":
        m.check(menu.errors[path].max()<=cap)
    return path,winner
