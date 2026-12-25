"""Exact rational certificates on a disk using four rational quarter-circle charts."""
from fractions import Fraction as F
from functools import lru_cache
from math import comb,lcm
from pathlib import Path
import json
from algebra import add,grad,prod,scale

def poly(raw):
    return {(i,j):F(c,10**12) for i,j,c in raw}

def constant(a):
    return {(0,0):a}

def noises(s):
    return (F(s)/F('.014'))**2

def generator(V,noise):
    r=json.loads(Path(__file__).with_name('drift.json').read_text())
    q=lambda n:F(n,10**15)
    out=[]
    for side in range(2):
        A={(0,1):q(r['scale'][side])}
        B={(0,1):F('-.03')}
        for i,(x,y) in enumerate(r['series'],start=1):
            A[i,0]=q(x[side])
            B[i,0]=q(y[side])
        u=grad(V,0)
        out.append(add(prod(u,A),prod(grad(V,1),B),scale(F(noise)/2,grad(u,0))))
    # Use a symmetric worst absolute coefficient error. Each drift coefficient
    # has its own independent rounding interval, even after convolution.
    lo,hi=out
    central=add(scale(F(1,2),lo),scale(F(1,2),hi))
    error=F(0)
    for n in (0,1):
        dz=sum(abs(c) for c in grad(V,n).values())
        widths=sum(q(pair[n][1]-pair[n][0]) for pair in r['series'])
        if n==0:widths+=q(r['scale'][1]-r['scale'][0])
        error+=dz*widths/2
    return central,error

# Convert a univariate monomial to fixed-degree Bernstein coefficients.
# Each coefficient is multiplied by a positive common denominator.
@lru_cache(None)
def basis(n,i):
    m=lcm(*(comb(n,k) for k in range(n+1)))
    return [comb(k,i)*(m//comb(n,i)) if k>=i else 0 for k in range(n+1)]

@lru_cache(None)
def arc(m,i,j):
    # (1-t^2)^i (2t)^j (1+t^2)^(m-i-j), in degree 2m
    v=[0]*(2*m+1)
    for a in range(i+1):
        for b in range(m-i-j+1):
            coef=(-1)**a*comb(i,a)*comb(m-i-j,b)*(2**j)
            line=basis(2*m,j+2*(a+b))
            for k,s in enumerate(line):v[k]+=coef*s
    return v

def split(v):
    d=len(v)-1
    a=[v[0]<<d];b=[v[d]<<d]
    for k in range(d-1,-1,-1):
        v=[i+j for i,j in zip(v,v[1:])]
        a.append(v[0]<<k);b.append(v[-1]<<k)
    return a,b[::-1]

def positive(table,depth=0):
    if min(map(min,table))>0:return 1
    corners=[row[j] for row in (table[0],table[-1]) for j in (0,-1)]
    if min(corners)<=0 or depth>=18:raise ArithmeticError(("inconclusive Bernstein sign",depth))
    if depth%2 or len(table)==1:
        a,b=zip(*(split(line) for line in table))
    else:
        x,y=zip(*(split(col) for col in zip(*table)))
        a,b=list(zip(*x)),list(zip(*y))
    return positive(a,depth+1)+positive(b,depth+1)

def certify(p,order=0,edge=False):
    # u=r*(1-t^2)/(1+t^2), v=r*2t/(1+t^2) with all sign choices.
    p={key:v for key,v in p.items() if v}
    m=max(sum(key) for key in p)
    assert m>=order and min(sum(key) for key in p)>=order
    norm=lcm(*(v.denominator for v in p.values()))
    n=0 if edge else m-order
    count=0
    for sx in [-1,1]:
        for sy in [-1,1]:
            tab=[[0]*(2*m+1) for _ in range(n+1)]
            for (i,j),v in p.items():
                c=v.numerator*(norm//v.denominator)*(sx**i)*(sy**j)
                row=arc(m,i,j)
                for a,s in enumerate(basis(n,0 if edge else i+j-order)):
                    if not s:continue
                    for b,u in enumerate(row):tab[a][b]+=c*s*u
            count+=positive(tab)
    return count

def original(values):
    V=poly(values['normal'])
    lv,err=generator(V,0)
    r={(0,2):F(1),(2,0):F(1)}
    h=scale(F(1,2),grad(grad(V,0),0))
    vx=grad(V,0)
    tests=[
        (add(V,scale(F('-.6'),r)),2),
        (add(scale(F('1.71'),r),scale(-1,V)),2),
        (add(scale(-1,lv),scale(F('-.0054'),V),scale(-err,r)),2),
        (add(lv,scale(F('.0072'),V),scale(-err,r)),2),
        (add(constant(F('1.94')),scale(-1,h)),0),
        (add(h,constant(F('-.49'))),0),
        (add(scale(F('5.35'),V),scale(-1,prod(vx,vx))),2)]
    return [certify(t,o) for t,o in tests]

def barrier(case):
    Y=poly(case['terms'])
    assert Y.get((0,0))==1
    lv,e=generator(Y,noises(case['sigma']))
    c=F(case['c'])
    r=F(case['rate'])
    drift=add(lv,scale(r,Y))
    if case['mode']=='lower':
        assert 0<c<1
        return [certify(add(Y,constant(-c))),certify(add(scale(-1,drift),constant(-e)))]
    assert case['mode']=='upper' and c>1
    return [certify(add(constant(c),scale(-1,Y))),certify(add(drift,constant(-e))),
            certify(scale(-1,Y),edge=True)]
