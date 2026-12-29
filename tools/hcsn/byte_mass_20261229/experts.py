"""Standalone streaming interface for four frozen empirical predictors.

No historical scores or text files are loaded. Forecasts are immutable.
An emitted observation is never used to change the cell.
"""
from collections import Counter
from dataclasses import dataclass
from types import MappingProxyType
from typing import Mapping
from math import sqrt

NAMES=('wb','maturity','mean','pair')


def _byte(x):
    if type(x) is not int or not 0<=x<256:raise ValueError('byte')
    return x


@dataclass(frozen=True)
class Forecast:
    rows:tuple[tuple[Mapping[int,int],int,tuple[float,...]],...]
    tag:int
    normalizers:tuple[float,...]

    def observed(self,y):
        """Return the four pre-issued probabilities of a now revealed integer byte."""
        _byte(y)
        p=[1./256]*4
        for row,n,z in self.rows:
            empirical=row.get(y,0)/n
            for i,w in enumerate(z):
                p[i]+=w*(empirical-p[i])
        if self.tag>=0:
            weight=1. if self.tag==int(128<=y<192) else 1/1024
            for i in range(1,4):p[i]=weight*p[i]/self.normalizers[i]
        return tuple(p)

    def dense(self):
        """Row order is NAMES. Each row contains probabilities in byte order 0..255."""
        return tuple(zip(*(self.observed(y) for y in range(256)),strict=True))


class Experts:
    __slots__=('history','table','t','fast','slow','total','remaining','trailing')

    def __init__(self):
        self.history=b''
        self.table={}
        self.t=self.total=self.trailing=0
        self.remaining=-1
        self.fast=self.slow=0.

    def consume(self,x):
        _byte(x)
        if self.t>=384:raise ValueError('model is locked to 384 inputs')
        h=self.history
        keys=[h[i:] for i in range(len(h)+1)]
        hit=sum(int(x in self.table[k]) for k in keys if k and k in self.table)
        for k in keys:
            if k not in self.table:self.table[k]=Counter()
            self.table[k][x]+=1
        z=hit/6
        self.fast=(self.fast+z)/2
        self.slow=(31*self.slow+z)/32
        self.total+=hit
        self.t+=1
        if 128<=x<192:
            self.trailing+=1
            if self.trailing>=6:self.remaining=-1
            elif self.remaining>0:self.remaining-=1
        else:
            self.trailing=0
            self.remaining=sum(lo<=x<=244 for lo in (194,224,240))
        self.history=(h+bytes([x]))[-6:]

    def issue(self):
        if not self.t:raise ValueError('empty context')
        u=sqrt(self.t/1536)
        fast=self.fast
        gains=(u,u*(1+.75*(fast-self.total/(6*self.t))),u*(1+.75*(fast-self.slow)))
        rows=[]
        p=[.25]*4
        parent=0
        for i in range(len(self.history),-1,-1):
            key=self.history[i:]
            if key not in self.table:break
            d=self.table[key]
            n=d.total()
            t=len(d)
            a=n*(1-n/parent) if parent else n
            v=tuple(g*a/(g*a+t) for g in (gains if parent else (.75,)*3))
            lam=(n/(n+t),*v)
            continuation=sum(count for x,count in d.items() if 128<=x<192)/n
            for j,g in enumerate(lam):p[j]+=g*(continuation-p[j])
            rows.append((MappingProxyType(dict(d)),n,lam))
            parent=n
        tag=-1 if self.remaining<0 else int(self.remaining>0)
        if tag==0:p=[1-x for x in p]
        den=tuple(x+(1-x)/1024 if tag>=0 else 1. for x in p)
        return Forecast(tuple(rows),tag,den)
