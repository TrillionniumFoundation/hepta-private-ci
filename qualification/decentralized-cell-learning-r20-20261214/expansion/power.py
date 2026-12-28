"""Positive-score V2 frontier. Rational interval exponentiation avoids giant powers."""
from fractions import Fraction as F
from functools import lru_cache
from math import prod
BETS=tuple(F(1,1<<j) for j in range(1,8))
P=1<<120
TARGET=8*40*P
ONE=(P,P)

def ratio(x):
    return int(x*P),-int((-x*P)//1)

def mul(a,b):
    assert a[0]>=0 and b[0]>=0
    return a[0]*b[0]//P,-((-a[1]*b[1])//P)

def power(a,n):
    v=ONE
    while n:
        if n&1:
            v=mul(v,a)
        n>>=1
        a=mul(a,a)
    return v

def capital(n,g):
    """Interval for sum of the eight capitals in units of 2^-120."""
    assert n>=0 and type(g) is F and 0<=g<=1
    x=g/2
    fixed=[power(ratio(1+b*x),n) for b in BETS]
    adaptive=ONE
    t=1
    while t<n:
        d=1<<(t+1).bit_length()
        end=min(n,d-1)
        # t completed clusters, all previous scores x, floor of x/2.
        bet=F((x*d)//2,d)
        adaptive=mul(adaptive,power(ratio(1+bet*x),end-t))
        t=end
    a,b=zip(*fixed,adaptive)
    return sum(a),sum(b)

def entirely_after(n,g):
    lo,hi=capital(n,g)
    assert hi<TARGET or lo>=TARGET
    return lo>=TARGET

def first(g):
    n=20
    while not entirely_after(n,g):
        n*=2
    a,b=19,n
    while a+1<b:
        m=(a+b)//2
        if entirely_after(m,g):
            b=m
        else:
            a=m
    before=capital(b-1,g)
    after=capital(b,g)
    limit=capital(4096,g)
    assert before[1]<TARGET<=after[0]
    return dict(effect=str(g),necessary=b,within_existing_cap=b<=4096,
                before_units=before,at_units=after,at_cap_units=limit,at_cap_approx=limit[0]/(8*P))

def break_even():
    N=1<<22
    a,b=0,N
    while a+1<b:
        m=(a+b)//2
        if entirely_after(4096,F(m,N)):
            b=m
        else:
            a=m
    before,after=capital(4096,F(a,N)),capital(4096,F(b,N))
    assert before[1]<TARGET<=after[0]
    return dict(low=str(F(a,N)),high=str(F(b,N)),low_units=before,high_units=after)

def constant_checks(v):
    n=0
    # All adaptive denominator changes through 256 observations.
    for g in (F(1,5000),F(1,10),F(1,7),F(1,2),F(1)):
        x=g/2
        state=(F(1),)*8
        total=F(0)
        for i in range(256):
            state,total,mix=v.advance_mixture_capital(state,i,total,x)
            lo,hi=capital(i+1,g)
            assert lo<=8*P*mix<=hi
            n+=1
    return n

def study(v):
    return dict(threshold=40,units='each bound encloses 8 * mixture * 2^120',
        threshold_units=TARGET,maximum_clusters=4096,normalizer=2,minimum_clusters=20,
        gain_grid=[first(F(k,10000)) for k in (2,4,10,50,100,200,500,1000)],
        threshold_at_4096=break_even(),direct_prefix_checks=constant_checks(v))
