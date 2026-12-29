"""Integer portfolio enforcing simultaneous prefix log-loss guarantees.

Each candidate row means its exact dyadic components divided by their exact
sum. The official forecast is a vector of positive integer masses. The free
component may be any causal distribution, including an approximate readout.
"""
from math import log
import numpy as np


def valid(condition,reason):
    if not condition:
        raise ValueError(reason)


def integer_mass(row):
    # Binary floating point denominators are powers of two.
    ratios=[float(v).as_integer_ratio() for v in row]
    d=max(b for a,b in ratios)
    vals=[a*(d//b) for a,b in ratios]
    valid(min(vals)>0,'strictly positive')
    return vals,sum(vals)


def ceiling(n,d):
    return (n+d-1)//d


def split(residual,prob):
    vals,total=integer_mass(prob)
    allocation=[residual*a//total for a in vals]
    allocation[vals.index(max(vals))]+=residual-sum(allocation)
    return allocation


class Reserve:
    def __init__(self,k,c=6,precision=40):
        valid(type(k) is int and k>=1 and type(c) is int and c>=2,'shape')
        valid(type(precision) is int and precision>=1,'precision')
        self.k,self.c,self.base=k,c,1<<precision
        self.pending=None
        self.reset()

    def reset(self):
        valid(self.pending is None,'pending')
        self.t=1
        self.wallet=[self.base//2]*self.k

    def capacity(self,t):
        return self.k*self.base*t*t

    def bound(self):
        return log(2*self.k)+3/(self.base-1)

    def prepare(self,bank,free):
        """Compute the distribution and every possible successor before reveal."""
        valid(self.pending is None,'await observation')
        bank=np.asarray(bank,dtype=np.float64)
        free=np.asarray(free,dtype=np.float64)
        valid(bank.shape==(self.k,self.c) and free.shape==(self.c,) and
              np.isfinite(bank).all() and np.isfinite(free).all(),'probability')
        rows=[integer_mass(row) for row in bank]
        m,n=self.capacity(self.t),self.capacity(self.t+1)
        valid(min(self.wallet)>0 and sum(self.wallet)<=m,'wallet')
        budget=self.c*m
        reduced=budget-self.c*self.k
        floors=[0]*self.c
        for w,(row,d) in zip(self.wallet,rows,strict=True):
            for y,a in enumerate(row):
                floors[y]+=ceiling(reduced*w*a,m*d)
        left=budget-sum(floors)
        valid(left>=0,'unfunded')
        output=tuple(a+b for a,b in zip(floors,split(left,free),strict=True))
        valid(min(output)>0 and sum(output)==budget,'output')
        successors=[]
        for y,b in enumerate(output):
            nxt=[ceiling((n-self.k)*reduced*w*row[y],m*d*b)
                 for w,(row,d) in zip(self.wallet,rows,strict=True)]
            valid(min(nxt)>0 and sum(nxt)<=n,'overspent')
            successors.append(nxt)
        self.pending=successors
        return output,left

    def reveal(self,y):
        valid(self.pending is not None and type(y) is int and 0<=y<self.c,'observation')
        self.wallet=self.pending[y]
        self.pending=None
        self.t+=1
