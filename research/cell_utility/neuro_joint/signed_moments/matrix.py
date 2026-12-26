"""Canonical Q24 readout statistics and a binary64 accumulation control."""
from dataclasses import dataclass

import numpy as np
from scipy.linalg import cho_factor, cho_solve

from ..amplitude.signals import Q,check
from ..amplitude.optimizer import RIDGE

LIMIT=16_384
BASE=1<<12
KINDS=("lag","zero","join")
MODES=("float_full","float_delta","exact_full","exact_delta")


def grid(batch,kind):
    if kind=="lag":
        z=batch if batch.ndim==2 else batch[:,1]
    elif kind=="zero":
        z=np.rint((batch[:,0]+batch[:,3])*(Q//2))/Q
    elif kind=="join":
        z=batch.reshape(len(batch),256)
    else:
        raise ValueError("unknown fixed readout")
    return np.column_stack((z,np.ones(len(z))))


def integer_moments(z,y,binary):
    """Consecutive matrix products fit in the integer-exact range of binary64."""
    if binary:
        check(np.all((z==0.) | (z==1.)))
        return (z.T@z).astype(np.int64)*(Q*Q),(z.T@y).astype(np.int64)*Q
    ticks=z*Q
    check(np.all((ticks>=0)&(ticks<=Q)) and np.array_equal(ticks,np.rint(ticks)))
    top=np.floor(ticks/BASE)
    pieces=np.column_stack((top,ticks-BASE*top))
    matrix=(pieces.T@pieces).astype(np.int64)
    width=z.shape[1]
    mixed=matrix[:width,width:]
    gram=matrix[:width,:width]*(BASE*BASE)+(mixed+mixed.T)*BASE+matrix[width:,width:]
    return gram,(ticks.T@y).astype(np.int64)


@dataclass(frozen=True)
class Table:
    gram: np.ndarray
    rhs: np.ndarray
    n: int

    @property
    def exact(self):
        return self.gram.dtype==np.int64

    @property
    def bytes(self):
        return self.gram.nbytes+self.rhs.nbytes+8

    def combine(self,other,sign):
        count=self.n+sign*other.n
        check(sign in (-1,1) and 0<=count<=LIMIT and self.exact==other.exact)
        check(self.gram.shape==other.gram.shape and self.rhs.shape==other.rhs.shape)
        # Assumes authenticated disjoint additions or subtraction of an existing subset.
        # The numeric table alone cannot check ownership or membership.
        return Table(self.gram+sign*other.gram,self.rhs+sign*other.rhs,count)

    def real(self):
        if self.exact:
            return self.gram/(Q*Q),self.rhs/Q
        return self.gram,self.rhs

    def solve(self):
        check(0<self.n<=LIMIT)
        g,b=self.real()
        a=g.copy()
        a.flat[::len(a)+1]+=RIDGE
        w=cho_solve(cho_factor(a,lower=True),b)
        loss=float(self.n-2*w@b+w@(a@w))
        return w,loss,float(np.max(np.abs(a@w-b)))


def form(z,y,exact,binary=False):
    n=len(y)
    check(y.shape==(n,) and 0<n<=LIMIT and z.ndim==2 and len(z)==n)
    check(np.all(np.abs(y)==1))
    if exact:
        g,b=integer_moments(z,y,binary)
    else:
        g,b=z.T@z,z.T@y
    return Table(g,b,n)


def fit(kind,mode,x,y,prior=None,remove=None,insert=None):
    check(kind in KINDS and mode in MODES)
    exact=mode.startswith("exact")
    def block(a,b):
        return form(grid(a,kind),b,exact,kind=="lag")
    if prior is None or mode.endswith("full"):
        table=block(x,y)
    else:
        check(prior.exact==exact and remove is not None)
        old,rows=remove
        table=prior.combine(block(old[0][rows],old[1][rows]),-1)
        if insert is not None and len(insert):
            table=table.combine(block(x[insert],y[insert]),1)
    check(table.n==len(y))
    w,loss,normal=table.solve()
    return table,w,loss,normal
