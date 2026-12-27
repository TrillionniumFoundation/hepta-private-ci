"""Fetch immutable public test inputs and generate exact tanh enclosures."""
from pathlib import Path
import sys
from runpy import run_path
from math import isqrt,comb
from functools import lru_cache
import json

HERE=Path(__file__).resolve().parent
OLD=HERE.parent/'e6_minimum'
sys.path.insert(0,str(OLD))
from core import (F,BASE,O,H,LIMIT,CTX,np,check,get,joint_check,joint_read,present,
                  digest,tag,features,R,forward)
from first import first
from search import solve_hidden
from certify_lower import STATES,TARGET,RIVAL,rays,verify_states,only_one_neuron,omitted
from extra import newray
from relax import config as weak_ray
audit=run_path(str(OLD/'audit.py'))

S=36
U=1<<S
RAD=F(5,8)
A=12
Q=1<<152


def floor(x):
    return x.numerator//x.denominator


def ceil(x):
    return -floor(-x)


def ceilroot(n):
    m=isqrt(n)
    return m+(m*m<n)


@lru_cache(maxsize=131072)
def tanh_bounds(value,precision=Q,steps=48):
    """Monotone integer intervals after first-order Taylor plus double angle."""
    x=F(value)
    if x<0:
        lo,hi=tanh_bounds(-x,precision,steps)
        return -hi,-lo
    assert x<=128
    w=x*precision/(1<<steps)
    aa=floor(w)
    b=ceil(w)
    d=precision*precision
    a=aa-(aa**3+3*d-1)//(3*d)
    assert 0<=a<=b<=precision
    for _ in range(steps):
        a=2*a*d//(d+a*a)
        b=-((-2*b*d)//(d+b*b))
        assert 0<=a<=b<=precision
    return F(a,precision),F(b,precision)


def anchors():
    for k in range((8<<A)+1):
        lo,hi=tanh_bounds(F(k,1<<A),1<<125,32)
        v=round((lo+hi)*U/2)
        assert v-1<=lo*U<=hi*U<=v+1
        yield v


@lru_cache(maxsize=2)
def sample(key):
    if key=='627':
        p,t,c=get()
        record=json.loads((OLD/'upper.json').read_text())
        receipt,values=record['receipt'],record['delta']
    else:
        assert key=='10'
        index,p,t,c=first()
        assert index==10
        record=json.loads((OLD/'first.json').read_text())['construct'][-1]
        receipt,values=record['direct'],record['values']
    verify_states(p,t,c)
    slots=[i*86+j for i,j in receipt['locations']]
    x=solve_hidden(c,slots,values)[0]
    proof=joint_check(p,t,x)
    assert proof and all(receipt[k]==v for k,v in proof.items())
    assert np.count_nonzero(x[196:])==len(slots)
    return p,t,c,x,receipt


@lru_cache(maxsize=2)
def reference(key):
    p,t,c,*_=sample(key)
    X,Z,hs=audit['exact_inputs'](p,t,c)
    # Recompute all start values with a different interval construction.
    for z,h in zip(Z,hs,strict=True):
        for v,w in zip(z,h[:-1],strict=True):
            a,b=tanh_bounds(v)
            assert w-F(1,10**12)<=a<=b<=w+F(1,10**12)
    return X,Z,hs


def array(x):
    return [list(map(F,row)) for row in x]


def rows_bounds(Y,Z):
    for i in range(48):
        lower=F()
        upper=F()
        intervals=[tanh_bounds(z[i]) for z in Z]
        for a in range(4):
            lo=hi=F(O[a,i])
            for row,(x,y) in zip(Y,intervals,strict=True):
                lo+=min(row[a]*x,row[a]*y)
                hi+=max(row[a]*x,row[a]*y)
            lower+=max(0,lo,-hi)**2
            upper+=max(hi,-lo)**2
        yield lower,upper
