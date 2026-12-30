"""Exact first-passage counts to 40 by prefix/suffix factorization."""
from bisect import bisect_left
from fractions import Fraction as F
from math import comb
from collections import Counter


def fixed(n,k):
    return sum(F((d+1)**k*(d-1)**(n-k), d**n) for d in (2,4,8,16,32,64,128))


def step(n,k,sign):
    d = 2**(n+1).bit_length()
    num = d*max(0,2*k-n)//(2*n) if n else 0
    return d+sign*num


def ceiling(a,b):
    return -((-a)//b)


def first_passage(N=40, split=17):
    assert split <= 20 <= N
    needed, cut = {}, {}
    # At n the adaptive capital is a positive integer divided by den[n].
    # min over both possible continuations gives the least numerator for
    # which some remaining suffix could ever cross the barrier.
    den = [1]
    for t in range(1,N+1):
        den.append(den[-1] << t.bit_length())
    for n in range(N,split-1,-1):
        for k in range(n+1):
            threshold = (320-fixed(n,k))*den[n]
            own = ceiling(threshold.numerator,threshold.denominator) if n>=20 else 321*den[n]
            cut[n,k] = own
            v = own
            if n<N:
                for sign in (-1,1):
                    w = step(n,k,sign)
                    v = min(v,ceiling(needed[n+1,k+(sign>0)],w))
            needed[n,k] = v
    prefixes = [[1]]
    for t in range(split):
        layer = [[] for _ in range(t+2)]
        for k,values in enumerate(prefixes):
            for sign in (-1,1):
                w = step(t,k,sign)
                layer[k+(sign>0)].extend(v*w for v in values)
        prefixes = layer
    counts = Counter()
    visited = 0
    def suffix(n,k,scale,alive):
        nonlocal visited
        visited += 1
        top = values[alive-1]*scale
        if top < needed[n,k]:
            return
        if n>=20 and top>=cut[n,k]:
            remain = bisect_left(values,ceiling(cut[n,k],scale),0,alive)
            counts[n,k] += alive-remain
            alive = remain
        if alive and n<N:
            suffix(n+1,k,scale*step(n,k,-1),alive)
            suffix(n+1,k+1,scale*step(n,k,1),alive)

    for k,values in enumerate(prefixes):
        assert len(values)==comb(split,k)
        values.sort()
        suffix(split,k,1,len(values))
    return dict(split=split,visited=visited,counts=[[n,k,c] for (n,k),c in sorted(counts.items())])


def probability(record, n, p):
    return sum(count*p**k*(1-p)**(t-k) for t,k,count in record['counts'] if t<=n)


if __name__ == '__main__':
    result = first_passage()
    print(result)
    for d in (0,2,5,10,20):
        print(d,float(probability(result,40,F(100+d,200))))
