"""Bounds for a world-dependent choice between paired root evaluation laws.

All arithmetic used in the witnesses is integer or rational. No raw-world input.
"""
from fractions import Fraction as F
from functools import lru_cache
from hashlib import sha256
import json
from math import isqrt

from massive_panel import require
from root_sign_bounds import BETS, HOME, LAWS, LIMIT, PROPOSALS, SCALE, inputs

N = 32768
TARGET = F(1,10000)
TICKS = 10**34
REVIEW = {
    "ROOT_TERMINAL_RESULTS.zh.md":"08b4fcfdd2d2a4c2c6d4aee9cfb4be4821903e0965f4ebb7517b1b437552a200",
    "root_scope_actor.py":"aedc62539e49de8143ee7b62dda4b061de6a63c75d96761b4b65c25710684c78",
}
CHANGED = dict(zip(PROPOSALS,(808,595,690,954)))


def floor(x, k=TICKS):
    return F((x*k)//1,k)


def ceil(x, k=TICKS):
    return -floor(-x,k)


def sqrt_up(x):
    require(x>=0,"negative radicand")
    t = isqrt((x*TICKS**2)//1)
    return F(t+(t*t<x*TICKS**2),TICKS)


def unit_log(x):
    """ln x for 1 <= x <= 2 by 40 positive atanh terms with interval recurrence."""
    require(type(x) in (int,F) and 1<=x<=2,"reduction")
    x = F(x)
    t = (x-1)/(x+1)
    a,b = (t*TICKS)//1, -((-t*TICKS)//1)
    lo = hi = 0
    for j in range(1,81,2):
        lo += a//j
        hi += (b+j-1)//j
        a,b = (a*t*t)//1, -((-b*t*t)//1)
    return F(2*lo,TICKS),F(2*hi+3*b,TICKS)


LN2 = unit_log(F(2))


@lru_cache(maxsize=128)
def logs(x):
    require(type(x) in (int,F) and x>0,"positive exact log input")
    x = F(x)
    j = x.numerator.bit_length()-x.denominator.bit_length()
    if x<F(2)**j:
        j -= 1
    a,b = unit_log(x/F(2)**j)
    return a+min(j*k for k in LN2),b+max(j*k for k in LN2)


def moments(n,m,s,t,f,c):
    """Given c <= the full test product, recover an upper bound on sum x^2."""
    require(type(n) is int and type(m) is int and 0<m<=n,"counts")
    require(all(type(x) in (int,F) for x in (s,t,f,c)) and -2*m<s<2*m
            and -2<t<2 and 0<f<1 and c>0,"moment input")
    d,u = F(f)/(2+t),F(s)/m
    at = 1+d*(u-t)
    z = d*(2-u)/at
    # log(1+v) <= v - h*v^2 on -1 < v <= z.
    h = (z-logs(1+z)[1])/(z*z)
    gap = m*logs(at)[1]+(n-m)*logs(1-d*t)[1]-logs(c)[0]
    require(gap>=0 and h>0,"moment feasibility")
    return min(4*m,ceil(s*u+gap*(at/d)**2/h))


def coupling(m,s,q):
    """m is an upper bound on the size of the common union of supports."""
    require(type(m) is int and m>0 and len(s)==len(q)==2,"pair")
    require(all(type(x) in (int,F) for x in (*s,*q)),"exact pair")
    require(all(x*x<=m*y<=4*m*m for x,y in zip(s,q)),"moment pair")
    spread = sum(sqrt_up(m*y-x*x) for x,y in zip(s,q))
    upper = sqrt_up((s[0]-s[1])**2+spread**2)
    return max(F(-2*m),floor((sum(s)-upper)/2)),min(s)


def polynomial(r,t,f):
    """Lower quadratic for log factor, with double contact at r and contact at -2."""
    require(-2<r<=2 and -2<t<2 and 0<f<1,"quadratic input")
    d = F(f)/(2+t)
    a = d/(1+d*(r-t))
    g,h = logs(1+d*(r-t))
    k = (h-logs(1-f)[0]-a*(2+r))/(2+r)**2
    require(k>0,"positive curvature")
    return g,a,k


def witness(n,m,s,q,t,f,pair):
    """Lower log-product for one coordinate, or its paired pointwise minimum."""
    if pair:
        l,u = coupling(m,s,q)
        total = sum(s)
        v = sum(q)-(total-l)**2/m
    else:
        l=u=s[0]
        v=q[0]
    # A downward-rounded l can be just outside the feasible moment cone.
    # Any tangent in (-2,2] works. Adjust its location only, never the bound.
    require(-2*m<=l<=u<=2*m,"support")
    r = F(0) if l==-2*m else min(F(2),ceil((max(v,l*l/m)+2*l)/(l+2*m),10**12))
    if not pair:
        require(l*l<=m*v,"invalid fixed moment")
    g,a,k = polynomial(r,t,f)
    if pair:
        # The lower polynomial summed over the m slots is convex in sum(min).
        p = max(l,min(u,total-m*(r+a/(2*k))))
        v = sum(q)-(total-p)**2/m
    else:
        p = l
    fixed = (n-m)*logs(1-F(f)*t/(2+t))[0]
    return floor(fixed+m*g+a*(p-m*r)-k*(v-2*r*p+m*r*r))


def reaches(n,m,s,q,t,pair):
    # One nonnegative component suffices. Never replace the divisor seven by one.
    threshold = logs(len(BETS)*LIMIT)[1]
    return any(witness(n,m,s,q,t,f,pair)>=threshold for f in reversed(BETS))


def find(n,m,s,q,pair):
    lo,hi=-SCALE,SCALE
    require(reaches(n,m,s,q,-1,pair) and not reaches(n,m,s,q,1,pair),"bracket")
    while hi-lo>1:
        mid=(lo+hi)//2
        if reaches(n,m,s,q,F(mid,SCALE),pair):
            lo = mid
        else:
            hi = mid
    per_bet = [witness(n,m,s,q,F(lo,SCALE),f,pair) for f in BETS]
    require(max(per_bet)>=logs(len(BETS)*LIMIT)[1],"lower witness")
    return dict(units=lo,bet=str(BETS[per_bet.index(max(per_bet))]),
                log_lower=str(floor(max(per_bet),10**12)))


def sources():
    verified = inputs()
    for name,digest in REVIEW.items():
        require(sha256((HOME/name).read_bytes()).hexdigest()==digest,"review source")
    report = (HOME/"ROOT_TERMINAL_RESULTS.zh.md").read_text(encoding="utf-8")
    require("实际侧别变化次数为B17=808、BallDirect=595、BallAdam=690、FullMLP=954。" in report,
            "paired support source")
    raw = json.loads((HOME/"STATISTICS.public.json").read_bytes())["coordinates"]
    rows = {(r["law"],r["coordinate"]):r for r in raw}
    for name in PROPOSALS:
        m = CHANGED[name]
        s,q = [],[]
        for law in LAWS:
            row = rows[law,name]
            mean,signs = verified[law,name]
            require(signs["positive"]+signs["negative"]==m and signs["zero"]==N-m,
                    "nonzero counts match reported side changes")
            require(row["component_cap"]=="70000" and row["rounding"]=="Decimal ROUND_FLOOR"
                    and len(row["component_lower"])==len(BETS),"lower source")
            s.append(N*mean)
            q.append(moments(N,m,s[-1],TARGET,BETS[0],F(row["component_lower"][0])))
        yield name,m,s,q


def produce():
    report = {}
    for name,m,s,q in sources():
        l,u=coupling(m,s,q)
        a,b=m,min(2*m,N)
        if l>0:
            while a+1<b:
                j=(a+b)//2
                if coupling(j,s,q)[0]>0:
                    a=j
                else:
                    b=j
            a=b if coupling(b,s,q)[0]>0 else a
        report[name]=dict(
            reported_support=m, sum_sq_upper=[str(ceil(x,10**10)) for x in q],
            fixed_laws={law:find(N,m,[x],[y],False) for law,x,y in zip(LAWS,s,q)},
            paired_empirical_lower_units=(l*SCALE)//N,
            paired_empirical_upper_units=-((-u*SCALE)//N),
            positive_sufficient_union_limit=a if l>0 else None,
            paired_diagnostic=find(N,m,s,q,True))
    return dict(rows=report,review=REVIEW,scale=SCALE,count=N,
                source_bet=str(BETS[0]),new_worlds=0,new_confirmatory_claim=False,
                paired_requires_reported_support=True,production_eligible=False)


if __name__=="__main__":
    print(json.dumps(produce(),sort_keys=True,indent=2))
