"""Binary-grid interval operations. No directed-floating-point assumptions for endpoint arithmetic."""
from fractions import Fraction as Q
from math import factorial,ceil,nextafter,inf
import numpy as np
BITS=256
S=1<<BITS
class I:
    __slots__='lo','hi'
    def __init__(self,lo,hi):
        assert type(lo)==type(hi)==int and lo<=hi
        self.lo,self.hi=lo,hi
    def __add__(a,b):return I(a.lo+b.lo,a.hi+b.hi)
    def __radd__(a,b):
        assert b==0
        return a
    def __neg__(a):return I(-a.hi,-a.lo)
    def __sub__(a,b):return I(a.lo-b.hi,a.hi-b.lo)
    def __mul__(a,b):
        candidates=(a.lo*b.lo,a.lo*b.hi,a.hi*b.lo,a.hi*b.hi)
        return I(min(candidates)>>BITS,-((-max(candidates))>>BITS))
    def inv(a):
        assert a.lo*a.hi>0
        return I(S*S//a.hi,-((-S*S)//a.lo))
    def __truediv__(a,b):return a*b.inv()
    def __abs__(a):
        if a.lo>=0:return a
        if a.hi<=0:return -a
        return I(0,max(-a.lo,a.hi))
    def cap(a):return I(a.hi,a.hi)
    def width(a):return a.hi-a.lo

def ratio(n,d):
    assert d>0
    return I((int(n)*S)//int(d),-((-int(n)*S)//int(d)))
def val(x):
    if isinstance(x,I):return x
    if hasattr(x,'as_integer_ratio'):return ratio(*x.as_integer_ratio())
    return ratio(int(x),1)
def point(x):
    out=val(x)
    assert out.lo==out.hi
    return out
def upper(k):
    r=k/S
    n,d=r.as_integer_ratio()
    return nextafter(r,inf) if n*S<k*d else r
def lower(k):return -upper(-k)
def span(x):return [lower(x.lo),upper(x.hi)]
def arr(data):
    a=np.asarray(data)
    return np.array([point(x) for x in a.flat],dtype=object).reshape(a.shape)
Z=val(0)
U=val(1)
def empty(n,m):return np.full((n,m),Z,dtype=object)
def eye(n):
    a=empty(n,n)
    np.fill_diagonal(a,U)
    return a
def mag(a):return max(abs(v).hi for v in a.flat)
def cap(a):
    return np.array([e.cap() for e in a.flat],dtype=object).reshape(a.shape)
def norm_inf(A):
    rows=np.abs(A).sum(1)
    return I(max(x.lo for x in rows),max(x.hi for x in rows))
def inverse(A):
    # Natural interval extension of row elimination on positive pivots.
    n=len(A)
    assert A.shape==(n,n)
    W=np.concatenate((A,eye(n)),axis=1)
    for k in range(n):
        assert W[k,k].lo>0
        pivot=W[k,k].inv()
        for j in range(k+1,2*n):W[k,j]=W[k,j]*pivot
        W[k,k]=U
        for i in range(n):
            if k==i:continue
            factor=W[i,k]
            for j in range(k+1,2*n):W[i,j]=W[i,j]-factor*W[k,j]
            W[i,k]=Z
    R=W[:,n:]
    delta=A@R-eye(n)
    assert all(x.lo<=0<=x.hi for x in delta.flat)
    return R
def tanh_float(x):
    arg=Q(2)*Q(x)
    n,d=arg.numerator,arg.denominator
    rho=abs(arg)
    assert rho<=5
    m=96
    den=num=1
    for k in range(m,0,-1):
        den*=k*d
        num=den+n*num
    tail=rho**(m+1)/factorial(m+1)/(1-rho/(m+2))
    w=ceil(tail*S)
    center=ratio(num,den)
    E=I(center.lo-w,center.hi+w)
    return (E-U)/(E+U)
def expm(a):
    n=len(a)
    assert a.shape==(n,n)
    ratios=[[x.as_integer_ratio() for x in row] for row in a]
    d=max(q for row in ratios for p,q in row)
    B=[[int(p*(d//q)) for p,q in row] for row in ratios]
    rho=Q(max(sum(abs(x) for x in row) for row in B),d)
    assert rho<Q(21,10)
    m=44
    sparse=[[(j,x) for j,x in enumerate(row) if x] for row in B]
    Y=[[int(i==j) for j in range(n)] for i in range(n)]
    den=1
    for k in range(m,0,-1):
        den*=k*d
        Y=[[int(i==j)*den+sum(c*Y[r][j] for r,c in sparse[i]) for j in range(n)] for i in range(n)]
    tail=rho**(m+1)/factorial(m+1)/(1-rho/(m+2))
    rad=ceil(tail*S)
    return np.array([[ratio(x,den)+I(-rad,rad) for x in row] for row in Y],dtype=object)


def expm_range(A):
    # Fixed-grid natural interval extension of the positive-degree Taylor recurrence.
    n=len(A)
    rho=Q(norm_inf(A).hi,S)
    assert rho<Q(21,10)
    m=44
    B=eye(n)
    E=eye(n)
    nz=[[(j,x) for j,x in enumerate(row) if x.lo or x.hi] for row in A]
    for k in range(m,0,-1):
        ko=ratio(1,k)
        prev=B
        B=eye(n)
        for i,row in enumerate(nz):
            if not row:continue
            for j in range(n):
                B[i,j]=E[i,j]+sum((x*prev[l,j] for l,x in row),Z)*ko
    tail=rho**(m+1)/factorial(m+1)/(1-rho/(m+2))
    rad=ceil(tail*S)
    return B+I(-rad,rad)
