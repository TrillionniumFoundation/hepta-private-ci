"""Sufficient obstructions on an uncountable interval of shared edit scales."""
from fractions import Fraction
import numpy as np

if __package__:
    from .rank import dyadic
else:
    from rank import dyadic


def required(ok):
    if not ok:
        raise ValueError("invalid or inconclusive certificate")


def line(x,h,d):
    n,k = dyadic(x)
    w,q = dyadic(d)
    y,r = dyadic(h)
    # Both states are represented with the same denominator k*q*r.
    return y*(k*q),(n@w)*r


def bound(x,h,d,v,allowed):
    # A strict loss of the old winner for s>t occurs exactly when a
    # competitor closes a positive deficit with a strictly larger slope.
    required(type(allowed) is int and 0<=allowed<len(x))
    u,_ = dyadic(v)
    z,r = line(x,h,d)
    base,slopes = z@u.T,r@u.T
    crossings = []
    for i,(f,g) in enumerate(zip(base,slopes,strict=True)):
        a = int(f.argmax())
        required(np.count_nonzero(f==f[a])==1)
        rivals = [(Fraction(f[a]-f[j],g[j]-g[a]),j)
                  for j in range(len(v)) if g[j]>g[a]]
        if rivals:
            t,j = min(rivals)
            crossings.append((t,i,a,j))
    required(len(crossings)>allowed)
    hits = sorted(crossings)[:allowed+1]
    return hits[-1][0],[dict(crossing=str(t),row=i,old=a,rival=j) for t,i,a,j in hits]


def possible(x,h,d,v,ids,t):
    required(isinstance(t,Fraction) and t>=0 and len(x)==len(h)>0)
    required(len(set(ids))==len(ids) and len(ids)>0 and min(ids)>=0 and max(ids)<len(v))
    other = np.delete(np.arange(len(v)),ids)
    required(len(other)>0)
    # Find a candidate non-action. Rounding errors here can only weaken the bound.
    rivals = other[np.argmax(h@v[other].T,axis=1)]
    u,_ = dyadic(v)
    z,r = line(x,h,d)
    def gap(a):
        return a@u[ids].T-(a*u[rivals]).sum(axis=1,keepdims=True)
    return (gap(z)>=0)|(gap(z*t.denominator+r*t.numerator)>=0)
