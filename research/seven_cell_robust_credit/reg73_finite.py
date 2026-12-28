"""Finite-population benefit of a third observation for a fixed Jeffreys forecast."""
from fractions import Fraction as F
from itertools import product
from math import comb,isqrt
import sys
from lineage_source import check,wire,digest

N=207


def falling(n,r):
    m=1
    for i in range(r):
        m*=n-i
    return m


def payoff(s,d,c):
    check(s in range(3) and d in range(2) and c in range(2))
    old=4*(2*s+1)
    new=3*(2*s+2*d+1)
    gain=(old-24*c)**2-(new-24*c)**2
    check(F(gain,576)==(F(2*s+1,6)-c)**2-(F(2*s+2*d+1,8)-c)**2)
    return gain


def calculation(n,k):
    check(n>=4 and 0<=k<=n)
    probability=falling(n,4)
    expected=0
    count=0
    conditional=[0]*3
    masses=[0]*3
    for a,b,d,c in product((0,1),repeat=4):
        j=a+b+d+c
        mass=falling(k,j)*falling(n-k,4-j)
        check(mass>=0)
        v=payoff(a+b,d,c)
        expected+=v*mass
        count+=mass
        conditional[a+b]+=v*mass
        masses[a+b]+=mass
    check(count==probability)
    expected=F(expected,576*probability)
    average=F(0)
    for s in range(3):
        if not masses[s]:
            continue
        pi=F(comb(k,s)*comb(n-k,2-s),comb(n,2))
        check(pi==F(masses[s],count))
        p=F(k-s,n-2)
        q=F(2*s+1,6)
        prediction=(7*(p-q)**2-(1+F(8,n-3))*p*(1-p))/16
        check(prediction==F(conditional[s],576*masses[s]))
        average+=pi*prediction
    check(average==expected)
    # Independent unconditional risk from sample-mean variance and finite-population covariance.
    u=F(k,n)
    def risk(m):
        b=(F(1,2)-u)/(m+1)
        var=u*(1-u)
        return var+b*b+F(m*(n-m),(n-1)*(m+1)**2)*var+F(2*m,(m+1)*(n-1))*var
    check(risk(2)-risk(3)==expected)
    v=u*(1-u)
    closed=F(7,576)-F(n,72*(n-1))*v
    check(expected==closed)
    return expected



Q=1<<32


def nearest(z):
    return (2*z.numerator+z.denominator)//(2*z.denominator)


def forecast(n,m,values):
    estimates=[]
    for k in range(n+1):
        risk=F(0)
        for s,q in enumerate(values):
            pi=F(comb(k,s)*comb(n-k,m-s),comb(n,m))
            if pi:
                oracle=F(k-s,n-m)
                risk+=pi*(q-oracle)**2
        estimates.append(risk)
    return estimates


def saddle(n,m):
    check(0<m<n-1)
    scale=1<<144
    square=m*(n-m)*scale**2
    r=isqrt(square//(n-1))
    check(r*r*(n-1)<=square<(r+1)**2*(n-1))
    def slope(root):
        return (1-root/(n-m))/(m+root)
    low=slope(F(r+1,scale))
    high=slope(F(r,scale))
    check(0<low<high<F(1,m))
    def signs(alpha):
        a=(1-m*alpha)**2
        b=F(m*(n-m),n-1)*(alpha+F(1,n-m))**2
        return a-b
    check(signs(low)>=0>=signs(high))
    def row(x):
        return [F(1,2)+x*(s-F(m,2)) for s in range(m+1)]
    def quantize(x):
        return [nearest(Q*z) for z in row(x)]
    table=quantize(low)
    check(table==quantize(high))
    floor=(1-m*high)**2/4
    ceil=(1-m*low)**2/4
    check(ceil-floor<F(1,2**136))
    quant=forecast(n,m,[F(z,Q) for z in table])
    check(floor<=max(quant)<=ceil+F(1,Q))
    # A separate hypergeometric check of the algebra at both bracket endpoints.
    for x in (low,high):
        data=forecast(n,m,row(x))
        for k,cost in enumerate(data):
            u=F(k,n)
            check(cost==(1-m*x)**2/4-signs(x)*u*(1-u))
    direct=forecast(n,m,[F(2*s+1,2*m+2) for s in range(m+1)])
    return dict(m=m,q=table,low=str(floor),high=str(ceil),max_grid=str(max(quant)),
                gap_limit=str(max(quant)-floor),argmax=[k for k,x in enumerate(quant) if x==max(quant)],
                max_jeffreys=str(max(direct)),improved=sum(x<y for x,y in zip(quant,direct,strict=True)),
                t_range=[str(1/high-m),str(1/low-m)],rows=digest([[str(x),str(y)] for x,y in zip(quant,direct,strict=True)]))


def run():
    rows=[]
    for n in [*range(4,41),N]:
        for k in range(n+1):
            a=calculation(n,k)
            check(a>=F(7,576)-F(n,288*(n-1))>0)
            rows.append([n,k,str(a)])
    target=[calculation(N,k) for k in range(N+1)]
    check(all(x==y for x,y in zip(target,reversed(target),strict=True)))
    tables=[saddle(N,m) for m in (2,3)]
    return dict(n=N,low=str(min(target)),high=str(max(target)),rows=digest(rows),
                states=len(rows),checks=16*len(rows),policy=tables,
                per_case=[[s,d,c,payoff(s,d,c)] for s,d,c in product(range(3),range(2),range(2))])


if __name__=="__main__":
    sys.stdout.buffer.write(wire(run()))
