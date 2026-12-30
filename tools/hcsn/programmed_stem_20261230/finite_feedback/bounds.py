"""Exact finite ledger tail inversion without asymptotic approximations."""
from functools import lru_cache
from math import comb
DEN=20*64*3*2

def demand(ok):
    if not ok:
        raise ValueError('invalid certificate input')

def tail(M,K,n,x):
    return sum(comb(K,i)*comb(M-K,n-i)
               for i in range(max(x,n-M+K),min(n,K)+1))

@lru_cache(maxsize=131072)
def lower(M,n,x,den=DEN):
    demand(all(type(v)is int for v in (M,n,x,den)) and den>1 and 0<=x<=n<=M)
    if x==0 or M==n:
        return x
    lo,hi=x-1,x+M-n
    total=comb(M,n)
    while lo+1<hi:
        mid=(lo+hi)//2
        if tail(M,mid,n,x)*den>total:
            hi=mid
        else:
            lo=mid
    return hi

def bound(M,n,g,l,den=DEN):
    demand(all(type(v)is int and v>=0 for v in (M,n,g,l)) and g+l<=n<=M)
    low=lower(M,n,g,den)
    high=M-lower(M,n,n-l,den)
    minimum=g-l-(M-n)
    demand(minimum<=low-high<=g-l+(M-n))
    return dict(observed=n,better=g,worse=l,observed_gain=g-l,unknown=M-n,minimum=minimum,
                confidence=low-high,minimum_gains=low,maximum_losses=high)

def choose(records,native):
    """Partial feedback only. Index zero keeps the parent."""
    out={}
    for method in ('minimum','confidence','observed_gain'):
        options=[]
        for i,row in enumerate(records,1):
            delta=row[method]
            ok=native.accept(delta,row['better']-row['worse'],row['new_false'])
            demand(ok==(delta>0 and row['better']>row['worse'] and not row['new_false']))
            if ok:
                options.append((-delta,row['observed']+row['unknown'],i))
        out[method]=min(options)[2] if options else 0
    return out
