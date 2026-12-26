"""Two restricted orientations of the projected reply, with exact fallback."""
from collections import Counter
from fractions import Fraction as F
import sys
from time import perf_counter_ns

import numpy as np

from ..direct_line.dyadic import integers,prepare
from ..direct_native.operations import Native
from ..direct_packed.adapter import TOP,packed
from ..direct_schur.exact import P,projected
from ..direct_shards.wire import N
from ..model import check


METHODS = ("integer","rectangular","inline","c")
REPEATS = 3


def contract(a,y):
    check(a.shape==(len(y),N) and np.isfinite(a).all() and np.array_equal(a,a.astype("<f4"))
          and np.isin(a[:,:P],(0.,1.)).all() and np.isin(y,(0.,1.)).all(),"dyadic design")


def entries(matrix):
    i,j = np.nonzero(matrix)
    unique,back = np.unique(matrix[i,j],return_inverse=True)
    table,e = integers(unique)
    return i,j,table,back,e


def rows(matrix):
    i,j,table,back,e = entries(matrix)
    data = [[] for _ in matrix]
    for row,col,k in zip(i.tolist(),j.tolist(),back.tolist(),strict=True):
        data[row].append((col,table[k]))
    return tuple(tuple(row) for row in data),e


def array(matrix):
    n,d = matrix.shape
    if not (1<=n<=512 and 1<=d<=512):
        return None,0
    i,j,table,back,e = entries(matrix)
    peak = max(map(abs,table),default=0)
    if len(i)>66048 or peak>TOP:
        return None,0
    values = np.asarray(table,"<i8")[back]
    return packed(n,i,j,values,peak,d),e


def product(items,codes):
    return [sum(value*codes[j] for j,value in row) for row in items]


def data_size(value):
    seen = set()
    def count(v):
        if id(v) in seen:
            return 0
        seen.add(id(v))
        return sys.getsizeof(v)+(sum(count(k) for k in v) if isinstance(v,tuple) else 0)
    return count(value)


class Rectangle(Native):
    def __init__(self,a,y,call):
        contract(a,y)
        self.cost,self.clock = Counter(),Counter()
        self.a,self.y,self.call = a,y,call
        self.labels = tuple(y.astype(int).tolist())
        self.backing = None
        build = rows if call is None else array
        self.forward,self.exp = build(a[:,65:])
        self.backward,scale = build(a[:,:P].T)
        check(scale==0,"binary history")

    def storage(self):
        n = data_size((self.forward,self.backward,self.exp,self.labels))
        if self.backing is not None:
            n += self.backing.storage()
        return n

    def exact(self,v):
        if self.backing is None:
            self.backing = Rectangle(self.a,self.y,None)
        return self.backing.products(v)

    def products(self,v):
        codes,e = integers(v)
        if self.call is None:
            t = product(self.forward,codes)
            c = product(self.backward,t)
        else:
            t = self.product(self.forward,codes,"forward")
            if t is None:
                return self.exact(v)
            c = self.product(self.backward,t,"backward")
            if c is None:
                return self.exact(v)
        return t,c,self.exp+e

    def reduce(self,v):
        tick = perf_counter_ns()
        t,c,e = self.products(v)
        done = perf_counter_ns()
        scale = 1<<e
        label = sum(a*b for a,b in zip(t,self.labels,strict=True))
        square = sum(a*a for a in t)
        result = [F(a,scale) for a in c]+[F(label,scale),F(square,scale*scale)]
        stop = perf_counter_ns()
        self.clock.update(products=done-tick,host=stop-done)
        return result


class Original:
    def __init__(self,a,y):
        contract(a,y)
        self.source = prepare(a,y)
        self.cost,self.clock = Counter(),Counter()

    def reduce(self,v):
        return projected(self.source,v)

    def storage(self):
        return data_size((self.source.a,self.source.exponent,self.source.labels))


def reference(source,v):
    w = np.zeros(N)
    w[65:] = v
    t,e = source.residual(w,False)
    c = []
    for j in range(P):
        c.append(sum(z for row,z in zip(source.a,t,strict=True) if any(k==j for k,_ in row)))
    return t,c,e


def make(method,a,y,calls):
    if method=="integer":
        return Original(a,y)
    if method=="rectangular":
        return Rectangle(a,y,None)
    check(method in ("inline","c"),"backend")
    return Rectangle(a,y,calls[method])
