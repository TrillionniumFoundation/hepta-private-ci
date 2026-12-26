"""Simultaneous certification under any single post-observation member removal."""
from fractions import Fraction as F
from math import comb
from functools import lru_cache
import json
from ..support import FULL,terms,check
from ..power import tails

B=4096
Q=terms(FULL)["breakeven"]
U=1<<144
D=10**15
ALPHA=F(1,1000)
RESERVE=F(1,10**15)


def up(x,y):
    return (x+y-1)//y


@lru_cache(maxsize=128)
def rank(n,b,k):
    """P(kth retained position <= t), outward-rounded numerator pairs over U."""
    check(1<=k<=n and b>=1)
    tot=n+b
    den=comb(tot,b)
    count=comb(tot-k,b)
    acc=0
    out=[]
    for t in range(k,k+b+1):
        acc+=count
        out.append((acc*U//den,up(acc*U,den)))
        top=t*(b+k-t)
        bottom=(t+1-k)*(tot-t)
        if t<k+b:
            count,r=divmod(count*top,bottom)
            check(r==0)
    check(acc==den)
    return tuple(out)


@lru_cache(maxsize=12)
def binomial(n,q):
    """Lower and upper relative masses, mode fixed to U. Include both tails."""
    check(0<q<1)
    a=q.numerator
    b=q.denominator-a
    mid=(n+1)*a//(a+b)
    pm=[None]*(n+1)
    pm[mid]=U,U
    for step in (1,-1):
        i=mid
        low=high=U
        while 0<=i+step<=n:
            if step==1:
                x,y=(n-i)*a,(i+1)*b
            else:
                x,y=i*b,(n+1-i)*a
            low=low*x//y
            high=up(high*x,y)
            i+=step
            pm[i]=low,high
    lo=[0]
    hi=[0]
    for x,y in pm:
        lo.append(lo[-1]+x)
        hi.append(hi[-1]+y)
    return pm,lo,hi


def union(m,b,k,q,fail):
    """Bounds over all leave-one-out tests, integrating over their shared total."""
    check(m>=2 and type(fail) is bool)
    n=(m-1)*b
    pm,lo,hi=binomial(m*b,q)
    if fail:
        x,y=lo[k],hi[k]
    else:
        x,y=lo[-1]-lo[k+b],hi[-1]-hi[k+b]
    x*=U
    y*=U
    for t,(l,h) in enumerate(rank(n,b,k)[:-1],k):
        if fail:
            l,h=U-h,U-l
        # Conditional negative association of fixed-size sampling on disjoint blocks.
        lower=U-up((U-l)**m,U**(m-1))
        upper=min(U,m*h)
        check(0<=lower<=upper<=U)
        a,c=pm[t]
        x+=lower*a
        y+=upper*c
    return F(x,U*hi[-1]),min(F(1),F(y,U*lo[-1]))


def shown(bounds):
    a,b=bounds
    return [a*D//1,up(b.numerator*D,b.denominator)]


def assess(m,k,b=B):
    n=(m-1)*b
    check(2*k>n)
    false=union(m,b,k,Q,False)
    missed=union(m,b,k,FULL,True)
    return dict(m=m,keep=k,full=up(k*m,m-1),false=shown(false),miss=shown(missed))
