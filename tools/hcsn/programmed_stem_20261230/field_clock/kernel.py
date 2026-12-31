"""Declared finite state dynamics and bounded rational uniformization. No sampling, labels or scorer."""
from dataclasses import dataclass
from fractions import Fraction as F
from functools import lru_cache
from itertools import product
from math import factorial,lcm
import numpy as np

S=tuple(product(range(4),range(2),range(2)))  # status, ready A, spike B
N=len(S)
I=np.eye(N,dtype=object)
ORDER=(0,2,4,8,12,16,24)
TIMES=(F(0),F(1,4),F(1,2),F(1))
NU=2
CAP=8192

def need(b):
    if not b:raise ValueError('outside declared finite contract')
def rational(x):
    need(type(x) in (int,F))
    x=F(x)
    need(x.denominator<=1<<20)
    return x
def bits(x):
    if type(x) is F:return max(x.numerator.bit_length(),x.denominator.bit_length())
    return int(x).bit_length()
def guard(*xs):
    m=max(map(bits,xs))
    need(m<=CAP)
    return m

@dataclass(frozen=True)
class Mode:
    w:F=F(0)
    k:int=0
    f:F=F(1,32)
    r:F=F(3,4)
    def __post_init__(self):
        need(type(self.k)==int and self.k in (-1,0,1))
        for x in (self.w,self.f,self.r):rational(x)
        need(-F(1,4)<=self.w<=F(1,4) and 0<=self.f<=F(1,2) and 0<=self.r<=1)
    def tag(self):
        return dict(w=str(self.w),k=self.k,f=str(self.f),r=str(self.r))
def index(m,a,b):return 4*m+2*a+b
def generator(mode,direction='w'):
    need(type(mode)==Mode and direction in ('w','f'))
    q=np.full((N,N),F(0),dtype=object)
    d=q.copy()
    for i,(m,a,b) in enumerate(S):
        def add(j,z,dz=F(0)):
            need(i!=j and z>=0)
            q[i,j]+=z
            q[i,i]-=z
            d[i,j]+=dz
            d[i,i]-=dz
        if m==3:continue
        if m==1:
            add(index(2,1,0),mode.r)
            continue
        z=F(9,16)+mode.w+F(5*a,32)
        u=F(5,8) if a else F(1,2)
        v=F(3,4)*(1-z if b else z)
        dv=F(3,4)*(1-2*b) if direction=='w' else F(0)
        couple=mode.k==(1 if a==b else -1)
        c=u*v if couple else F(0)
        dc=u*dv if couple else F(0)
        add(index(m,1-a,b),u-c,-dc)
        add(index(m,a,1-b),v-c,dv-dc)
        add(index(m,1-a,1-b),c,dc)
        add(index(m+1,a,b),mode.f*F(1+b,2),F(1+b,2) if direction=='f' else F(0))
    need(all(sum(row)==0 for row in q) and all(sum(row)==0 for row in d))
    need(max(-q[i,i] for i in range(N))<=NU)
    return q,d

def norm(a):return max(sum(map(abs,row)) for row in a)
def tv(p,q):return sum(abs(a-b) for a,b in zip(p,q,strict=True))/2

@lru_cache(maxsize=28,typed=True)
def weights(t,J):
    need(type(J)==int and type(t) in (int,F) and t in TIMES and J in ORDER)
    t=F(t)
    x=t*NU
    # Taylor remainder: odd 39 gives a lower bound, even 40 an upper bound.
    lower=sum((-x)**j/factorial(j) for j in range(40))
    upper=lower+x**40/factorial(40)
    need(0<=lower<=upper<=1)
    coeff=[x**n/factorial(n) for n in range(J+1)]
    lo=tuple(lower*c for c in coeff)
    width=tuple((upper-lower)*c for c in coeff)
    need(sum(lo)<=1)
    tail=min(F(1),x**(J+1)/factorial(J+1))
    deriv=min(F(1),x**J/factorial(J))
    e=min(F(1),tail+sum(width))
    de=(x*deriv+sum(i*w for i,w in enumerate(width)))/NU
    return lo,e,de,tail,deriv,sum(width)

@dataclass(frozen=True)
class Packet:
    rows:tuple
    tangent:tuple
    eps:F
    deps:F
    work_bits:int
    def __post_init__(self):
        need(len(self.rows)==len(self.tangent)==N)
        need(all(len(row)==N and min(row)>=0 and sum(row)==1 for row in self.rows))
        need(all(len(row)==N and sum(row)==0 for row in self.tangent))

def uniform(mode,t=F(1),J=24,direction='w'):
    t=rational(t)
    need(type(J)==int and type(mode)==Mode)
    return _evaluate(mode,t,J,direction)
@lru_cache(maxsize=96)
def _evaluate(mode,t,J,direction):
    q,d=generator(mode,direction)
    lo,ep,de,*_=weights(t,J)
    r=I+q/NU
    dr=d/NU
    need(min(r.flat)>=0 and all(sum(row)==1 for row in r))
    scale=lcm(*(v.denominator for v in [*r.flat,*dr.flat]))
    need(scale<=1<<24)
    scaled=lambda a:np.array([[int(val*scale) for val in row] for row in a],dtype=object)
    R,B=scaled(r),scaled(dr)
    # The same scale converts both the transition power and its derivative into exact integer arrays.
    coeff=[z/(scale**n) for n,z in enumerate(lo)]
    denom=lcm(*(v.denominator for v in coeff), (1-sum(lo)).denominator)
    peak=guard(denom,ep,de)
    p=I.copy()*int((1-sum(lo))*denom)
    tangent=I.copy()*0
    a=I.copy()
    da=a*0
    for j,w in enumerate(coeff):
        factor=int(w*denom)
        need(F(factor,denom)==w)
        p+=a*factor
        tangent+=da*factor
        if j<J:
            da,a=da@R+a@B,a@R
        peak=max(peak,guard(*p.flat,*tangent.flat,*a.flat,*da.flat))
    exact=lambda table:tuple(tuple(F(int(z),denom) for z in row) for row in table)
    return Packet(exact(p),exact(tangent),ep,norm(d)*de,peak)

def root(table):
    # Initial ready=1, initial spike not observed before the first decision.
    return tuple((5*x+3*y)/8 for x,y in zip(table[index(0,1,0)],table[index(0,1,1)],strict=True))

def condense(row,fn):return sum(p*fn(*s) for p,s in zip(row,S,strict=True))

def record():
    return dict(states=[list(x) for x in S],nu=NU,orders=list(ORDER),times=[str(v) for v in TIMES],
        exp_degrees=[39,40],bits_cap=CAP,terminal_index=list(range(12,16)))
