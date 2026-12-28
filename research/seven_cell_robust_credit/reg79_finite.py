"""Finite-population minimax with mandatory incumbent and strict Brier selection."""
from fractions import Fraction as F
from math import isqrt
import sys
from lineage_source import check,wire

P=F(3,4)
Q=1<<32
D=10**60
BINS=64


def root(x):
    check(x>=0)
    a=isqrt((D*D*x.numerator)//x.denominator)
    return F(a,D),F(a+1,D)


def values(t,h):
    lo,hi=root(t*t+F(1,9)+h/3)
    c,d=root((3*t*t-(1-P)**2)/2)
    return (lo-F(1,3),hi-F(1,3)),(1-d,1-c)


def fun(t,h):
    r,w=values(t,h)
    return [2*x+P-1+2*y-3*t for x,y in zip(r,w,strict=True)]


def middle(h):
    a,b=F(2,5),F(43,100)
    check(fun(a,h)[0]>0 and fun(b,h)[1]<0)
    for _ in range(110):
        t=(a+b)/2
        left,right=fun(t,h)
        if left>0:
            a=t
        else:
            check(right<0)
            b=t
    return a,b


def box(lower,upper):
    a,b=middle(lower)[0],middle(upper)[1]
    r1,w1=values(a,lower)
    r2,w2=values(b,upper)
    r=(r1[0],r2[1])
    v=(a,b)
    w=(w2[0],w1[1])
    z=(1-r[1],1-r[0])
    check(0<r[0]<=r[1]<1-P<v[0]<=v[1]<F(1,2)<w[0]<=w[1]<P<z[0]<=z[1]<1)
    check(v[1]+w[1]<1 and w[0]+z[0]>1)
    return r,v,w,z


def inverse():
    prob=[F(j,4) for j in range(5)]
    m=[[t**i*(1-t)**(4-i) for t in prob] for i in range(5)]
    a=[row+[F(i==j) for j in range(5)] for i,row in enumerate(m)]
    for i in range(5):
        a[i]=[v/a[i][i] for v in a[i]]
        for j in range(5):
            if j!=i:
                a[j]=[x-a[j][i]*y for x,y in zip(a[j],a[i],strict=True)]
    inv=[row[5:] for row in a]
    for i in range(5):
        for j in range(5):
            check(sum(m[i][k]*inv[k][j] for k in range(5))==int(i==j))
    return inv


def weights(inv,cells):
    lower=[F(1)]
    upper=[F(1)]
    for a,b in cells:
        lower.append(lower[-1]*a/(1-a))
        upper.append(upper[-1]*b/(1-b))
    result=[sum(x*(lower[j] if x>=0 else upper[j]) for j,x in enumerate(row)) for row in inv]
    check(min(result)>0)
    return result


def exact():
    inv=inverse()
    cuts=[F(i,7*BINS) for i in range(BINS+1)]
    minima=[]
    for lo,hi in zip(cuts[:-1],cuts[1:],strict=True):
        minima.append(weights(inv,box(lo,hi)))
    least=[int(min(row)*10**8) for row in zip(*minima,strict=True)]
    check(min(least)>0)
    cases=[]
    for n in (10,11,16,32,64,128,207,500,1000,None):
        h=F(1,n-3) if n else F(0)
        cells=box(h,h)
        rounded=[]
        for a,b in cells:
            low,high=[int(x*Q+F(1,2)) for x in (a,b)]
            check(low==high)
            rounded.append(low)
        r,v,w,z=rounded
        check(z+r==Q and 0<r<Q//4<v<Q//2<w<3*Q//4<z<Q and v+w<Q)
        cases.append(dict(n=n,intervals=[[str(x),str(y)] for x,y in cells],
                          q32=rounded,risk=[str(t*t) for t in cells[0]]))
    return dict(cases=cases,bins=BINS,grid_scale=10**8,lower=least,
                inverse=[[str(t) for t in row] for row in inv])


if __name__=="__main__":
    sys.stdout.buffer.write(wire(exact()))
