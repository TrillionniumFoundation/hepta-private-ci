"""Exact rational enclosures for the least-favorable prior, risk and Q32 constants."""
from fractions import Fraction as F
from itertools import product
from math import comb,isqrt
import json
import sys

P=F(3,4)
Q=2**32
D=10**32


def check(b):
    if not b:
        raise ValueError("two-observation certificate")


def root(x):
    j=isqrt(x.numerator*D**2//x.denominator)
    lo,hi=F(j,D),F(j+1,D)
    check(0<=lo<=hi and lo*lo<=x<hi*hi)
    return lo,hi


def terms(t):
    v=t*t+2*t/3
    y=(3*v-(1-P)**2)/2
    u=root(v)
    z=root(y)
    return u,(1-z[1],1-z[0])


def residual(t):
    v,w=terms(t)
    return 2*t+P-1+2*w[0]-3*v[1],2*t+P-1+2*w[1]-3*v[0]


def bounds():
    a,b=F(18,100),F(20,100)
    check(residual(a)[0]>0 and residual(b)[1]<0)
    for i in range(64):
        t=(a+b)/2
        lo,hi=residual(t)
        check(lo>0 or hi<0)
        if lo>0:
            a=t
        else:
            b=t
    left,right=terms(a),terms(b)
    r=(a,b)
    v=left[0][0],right[0][1]
    w=right[1][0],left[1][1]
    z=(1-b,1-a)
    check(0<a<=b<v[0]<=v[1]<F(1,2)<w[0]<=w[1]<P<z[0]<=z[1]<1)
    check(v[1]+w[1]<1 and v[0]>1-P)
    return r,v,w,z


def inverse():
    # B[j,k] gives the likelihood of a particular four-bit string at k/4.
    B=[[F(k,4)**j*F(4-k,4)**(4-j) for k in range(5)] for j in range(5)]
    I=[[F(i==j) for j in range(5)] for i in range(5)]
    A=[b+unit for b,unit in zip(B,I,strict=True)]
    for j in range(5):
        pivot=A[j][j]
        A[j]=[v/pivot for v in A[j]]
        for i in range(5):
            if i==j:
                continue
            v=A[i][j]
            A[i]=[x-v*y for x,y in zip(A[i],A[j],strict=True)]
    R=[r[5:] for r in A]
    check([[sum(B[i][k]*R[k][j] for k in range(5)) for j in range(5)] for i in range(5)]==I)
    return R


def prior(spans):
    weights=[(F(1),F(1))]
    for a,b in spans:
        x,y=weights[-1]
        weights.append((x*a/(1-a),y*b/(1-b)))
    masses=[]
    for row in inverse():
        lo=sum(c*v[int(c<0)] for c,v in zip(row,weights,strict=True))
        hi=sum(c*v[int(c>=0)] for c,v in zip(row,weights,strict=True))
        check(0<lo<=hi)
        masses.append((lo,hi))
    s=sum(x for x,y in masses)
    t=sum(y for x,y in masses)
    return [(x/t,y/s) for x,y in masses]


def encode(span):
    a,b=span
    x=int(a*Q+F(1,2))
    check(2*x-1<2*a*Q<=2*b*Q<2*x+1)
    return x


def coefficients(values):
    # E[(forecast-theta)^2] with a fourth independent bit. The last product has mean theta^2.
    total=[F(0)]*5
    for a,b,c,d in product(range(2),repeat=4):
        t=values[a][b+c]
        total[a+b+c+d]+=t*t-2*t*d+c*d
    return [v/comb(4,i) for i,v in enumerate(total)]


def cover(span):
    lo,hi=span
    scale=10**18
    return [lo*scale//1,-((-hi*scale)//1)]


def certificate():
    spans=bounds()
    weights=prior(spans)
    r,v,w,z=[encode(t) for t in spans]
    p=int(P*Q)
    stages=[[r,v,p],[v,w,z]]
    out=[[F(t,Q) for t in seq] for seq in stages]
    risk=coefficients(out)
    lo,hi=[t*t for t in spans[0]]
    check(min(risk)>=lo-F(1,Q) and max(risk)<=hi+F(1,Q))
    check(max(risk)<F(1,16) and F(1,16)<F(7,64))
    # If the two validation bits coincide, compute a separate risk at theta=1/4.
    t=F(1,4)
    duplicate=sum((t if a else 1-t)*(t if b else 1-t)*(out[a][2*b]-t)**2
                  for a,b in product(range(2),repeat=2))
    check(duplicate>F(1,16))
    return dict(scale=10**18,heads=list(map(cover,spans)),mass=list(map(cover,weights)),
                real=cover((lo,hi)),q32=stages,risk=list(map(str,risk)),worst_bound=cover((max(risk),max(risk))),
                duplicate=str(duplicate),parent=p)


if __name__=="__main__":
    sys.stdout.write(json.dumps(certificate(),sort_keys=True,separators=(",",":"))+"\n")
