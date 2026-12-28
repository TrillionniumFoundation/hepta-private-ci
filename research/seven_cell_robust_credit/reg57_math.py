"""Rational sandwich on minimax excess Brier loss with arbitrary dependence of the two B bits."""
from fractions import Fraction as F
from itertools import product
from math import isqrt
import sys

from lineage_source import check,wire

Q=1<<32
H=F(1,2)
SCALE=10**21
X=F("0.03066935873184068")
W=F("0.5279909312864191")


def rounded(v):
    return (2*v.numerator*Q+v.denominator)//(2*v.denominator)


def enclose(lo,hi):
    check(lo<=hi)
    return [lo*SCALE//1,-((-hi*SCALE)//1)]


def risk(r,t,y,s):
    # y is the common mean and P(B=01)=P(B=10)=s.
    check(0<=s<=min(y,1-y))
    value=F(0)
    q=[r,t,1-t,1-r]
    for a,b,c in product(range(2),repeat=3):
        mass=[1-y-s,s,s,y-s][2*b+c]
        value+=(y if a else 1-y)*mass*(q[a+b+c]-y)**2
    return value


def prior(x,w):
    # Conditional on A=0. A=1 follows from complementation.
    a=(1-w)*(1-x)*(1-2*x)
    b=(1-w)*2*x
    c=(1-w)*x*(1-2*x)
    m=a+w/2
    n=c+w/2
    r=(w/4+a*x)/m
    beta=2*x*(1-x)
    gamma=(w/4+c*(1-x))/n
    t=(b*beta+n*(1-gamma))/(b+n)
    check(0<x<H and 0<w<1 and m+b+n==1)
    check(0<beta<t<1-gamma<H and 0<r<t)
    # Orthogonal projection of (beta, gamma) onto v+u>=1 in the (b,n) metric.
    check(b*(t-beta)==n*(1-t-gamma)>0)
    check(t-r>0 and min((v-H)**2 for v in (r,t,1-t))==(t-H)**2)
    lb=w*risk(r,t,H,0)+(1-w)*(risk(r,t,x,x)+risk(r,t,1-x,x))/2
    return r,t,lb,dict(m=str(m),b=str(b),n=str(n),beta=str(beta),gamma=str(gamma))


def worst(r,t):
    u=1-t
    A=t*t+u*u-2*r*r-2*r
    B=2*t*t-r*r-u*u
    C=4*(r+u-2*t)
    def endpoint(y):
        return r*r+A*y*(1-y)+y*(B+C*y*(1-y))
    def slope(y):
        return A+B+2*(C-A)*y-3*C*y*y
    # For each dependence endpoint the risk is a polynomial of degree <=3 on [0,1/2].
    for i in range(9):
        y=F(i,16)
        for s in (0,y/2,y):
            expected=r*r+A*y*(1-y)+s*(B+C*y*(1-y))
            check(risk(r,t,y,s)==expected==risk(r,t,1-y,s))
    check(A>0 and C<0 and slope(0)>0 and slope(H)<0)
    lo,hi=F(0),H
    for _ in range(112):
        y=(lo+hi)/2
        if slope(y)>0:
            lo=y
        else:
            hi=y
    check(slope(lo)>0>=slope(hi))
    dup=r*r+A/4
    high=endpoint(lo)+(hi-lo)*(abs(A+B)+abs(C-A)+3*abs(C)/4)
    lower=max(dup,endpoint(lo))
    upper=max(dup,high)
    check(upper-lower<F(1,10**30))
    return lower,upper,dict(coeff=list(map(str,[A,B,C])),critical=enclose(lo,hi),
                            duplicate=enclose(dup,dup),envelope=enclose(lower,upper))


def certificate():
    r,t,lb,law=prior(X,W)
    _,ub,interval=worst(r,t)
    check(lb<=ub<lb+F(1,10**16))
    q=[rounded(x) for x in (r,t)]
    _,qub,quant=worst(*[F(i,Q) for i in q])
    check(lb<=qub<lb+F(1,10**9))
    # Independent direct benchmark for unrestricted correlation with no tournament.
    d=isqrt(2*Q*Q)
    check(d*d<2*Q*Q<(d+1)**2)
    direct=(d-Q+1)//2
    check((2*direct+Q-1)**2<2*Q*Q<(2*direct+Q+1)**2)
    # For a fixed 3/4 incumbent, [1/4,1/2,3/4] for both A rows.
    for i in range(33):
        y=F(i,32)
        for s in (0,min(y,1-y)):
            loss=(1-y-s)*(F(1,4)-y)**2+2*s*(H-y)**2+(y-s)*(F(3,4)-y)**2
            check(loss==F(1,16)-s/8)
    return dict(scale=SCALE,prior=[str(X),str(W)],posterior=law,
                exact_table=list(map(str,[r,t])),real=interval,minimax=enclose(lb,ub),
                q32=q,quantized=quant,free_edge=direct,fixed="1/16")


if __name__=="__main__":
    sys.stdout.buffer.write(wire(certificate()))
