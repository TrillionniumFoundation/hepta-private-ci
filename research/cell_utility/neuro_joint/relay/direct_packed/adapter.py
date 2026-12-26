"""Vectorized two-orientation layouts with lazy materialization of arbitrary integers."""
from collections import Counter
import sys
from time import perf_counter_ns

import numpy as np

from ..direct_line.dyadic import Rows,integers,prepare
from ..direct_native.operations import Native
from ..direct_shards.wire import N
from ..model import check


PAIR = np.dtype([("index","<u2"),("value","<i8")],align=False)
TOP = (1<<63)-1


def packed(n,row,col,v,peak,width):
    # Input is row-major with at most width entries in each row.
    counts = np.bincount(row,minlength=n)
    ends = np.cumsum(counts,dtype="<u4")
    pairs = np.empty(len(v),PAIR)
    pairs["index"],pairs["value"] = col,v
    if peak*width<=TOP:
        # Skip empty rows. Equal starts in reduceat otherwise mean one entry.
        starts = (ends-counts)[counts>0]
        bound = int(np.add.reduceat(np.abs(v),starts).max(initial=0))
    else:
        # Includes -2**63, whose absolute value does not fit signed int64.
        cursor,values = 0,v.tolist()
        bound = 0
        for end in ends.tolist():
            bound = max(bound,sum(map(abs,values[cursor:end])))
            cursor = end
    return ends.tobytes(),pairs.tobytes(),bound


def convert(a,y):
    check(a.shape==(len(y),N) and np.isfinite(a).all() and np.isin(y,(0,1)).all()
          and np.array_equal(a,a.astype("<f4")),"training rows")
    if not 1<=len(y)<=512 or not 1<=N<=512:
        return None,None,0
    i,j = np.nonzero(a)
    if len(i)>66048:
        return None,None,0
    unique,reverse = np.unique(a[i,j],return_inverse=True)
    table,e = integers(unique)
    if min(table,default=0)<-(1<<63) or max(table,default=0)>TOP:
        return None,None,0
    peak = max(map(abs,table),default=0)
    values = np.asarray(table,dtype="<i8")[reverse]
    forward = packed(len(y),i,j,values,peak,N)
    p = np.argsort(j,kind="stable")
    backward = packed(N,j[p],i[p],values[p],peak,len(y))
    return forward,backward,e


class Packed(Native):
    def __init__(self,a,y,call):
        self.cost,self.clock = Counter(),Counter()
        t = perf_counter_ns()
        self.a,self.y,self.call = a,y,call
        self.backing = None
        self.forward,self.backward,self.exp = convert(a,y)
        self.labels = tuple(y.astype(int).tolist())
        self.clock["conversion"] = perf_counter_ns()-t
        self.cost["retained_bytes"] = sum(len(v[0])+len(v[1]) for v in
                                           (self.forward,self.backward) if v is not None)

    def fallback(self):
        if self.backing is None:
            t = perf_counter_ns()
            self.backing = prepare(self.a,self.y)
            self.clock["materialization"] += perf_counter_ns()-t
        return self.backing

    def residual(self,x,subtract=True):
        h,m = integers(x)
        check(len(h)==N,"model width")
        values = self.product(self.forward,h,"forward")
        if values is None:
            return self.fallback().residual(x,subtract)
        scale = self.exp+m
        if subtract:
            values = [v-(label<<scale) for v,label in zip(values,self.labels,strict=True)]
        return values,scale

    def gradient(self,residual):
        r,e = residual
        check(len(r)==len(self.y),"residual height")
        values = self.product(self.backward,r,"backward")
        if values is None:
            return self.fallback().gradient(residual)
        return [v<<(447-self.exp-e) for v in values]


def kept(rows):
    # Count only the retained matrix and label representation once by identity.
    # Do not count input arrays, call handles, timers or adapter shells.
    seen = set()
    def visit(v):
        if v is None or id(v) in seen:
            return 0
        seen.add(id(v))
        n = sys.getsizeof(v)
        if isinstance(v,tuple):
            n += sum(map(visit,v))
        if isinstance(v,Rows):
            return visit(v.a)+visit(v.exponent)+visit(v.labels)
        return n

    total = 0
    for item in rows:
        if isinstance(item,Packed):
            total += visit(item.forward)+visit(item.backward)+visit(item.exp)+visit(item.labels)
            total += visit(item.backing)
        elif isinstance(item,Native):
            total += visit(item.forward)+visit(item.backward)+visit(item.source)
        else:
            total += visit(item)
    return total
