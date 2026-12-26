"""Exact profit envelopes and one-dimensional interval measures."""
from fractions import Fraction as F
from ..direct_repeated.study import check


def profit(vector,prices):
    gain,wire,rounds,cost = vector
    x,y,z = prices
    return gain-wire*x-rounds*y-cost*z


def dominates(a,b):
    return a[0]>=b[0] and all(v<=u for v,u in zip(a[1:],b[1:],strict=True))


def pareto(rows):
    good = []
    for row in sorted(set(rows),key=lambda x:(-x[0],*x[1:])):
        if not any(dominates(a,row) for a in good):
            good.append(row)
    return good


def support(vectors):
    # x-byte intercept, signed slope in the round price.
    return sorted({(F(g,b),-F(r,b)) for g,b,r,c in vectors if g>0})


def upper(lines):
    if not lines:
        return []
    result = []
    for a,m in lines:
        left,right = F(0),-a/m
        for b,n in lines:
            if m>n:
                left = max(left,(b-a)/(m-n))
            elif m<n:
                right = min(right,(b-a)/(m-n))
            elif b>a:
                left = right
                break
        if left<right:
            result.append((left,right,a,m))
    result.sort()
    check(result[0][0]==0,"origin")
    for i,(lo,hi,a,m) in enumerate(result):
        check(all(a+m*t==max(b+n*t for b,n in lines) for t in (lo,(lo+hi)/2,hi)),"envelope")
        if i:
            check(lo==result[i-1][1],"no gap")
    check(result[-1][2]+result[-1][3]*result[-1][1]==0,"right intercept")
    return result


def widths(rows,price):
    old = 0
    lengths = [0]*3
    score = []
    for right,row in rows:
        value = profit(row,price)
        lengths[(value>0)-(value<0)+1] += right-old
        old = right
        score.append(value)
    return dict(lengths=lengths,least=min(score),greatest=max(score))


def panel(rows):
    values = [v for _,v in rows]
    check(values and all(v[1]>0 and v[2]>0 for v in values),"positive wire and rounds")
    good = pareto(values)
    robust = pareto([tuple(-x for x in v) for v in values])
    bad = [tuple(-x for x in v) for v in robust]
    hull = upper(support(good))
    a,b = (hull[0][2],hull[-1][1]) if hull else (F(0),F(0))
    check(a==max([F(0)]+[F(g,w) for g,w,r,c in values]) and
          b==max([F(0)]+[F(g,r) for g,w,r,c in values]),"axis intercepts")
    probes = {}
    for name,x,y in (("zero",0,0),("byte_half",a/2,0),("round_half",0,b/2),
                     ("byte_full",a,0),("round_full",0,b),("joint",a/2,b/2)):
        price = (x,y,0)
        v = widths(rows,price)
        check(v["greatest"]==max(profit(t,price) for t in good) and
              v["least"]==min(profit(t,price) for t in bad),"extremes")
        probes[name] = v
    check(probes["joint"]["greatest"]<=0,"two half intercepts")
    return dict(candidates=len(set(values)),good=good,bad=bad,hull=hull,x=a,y=b,probes=probes,
                impossible_uniform=any(g<=0 and c>=0 for g,w,r,c in bad))
