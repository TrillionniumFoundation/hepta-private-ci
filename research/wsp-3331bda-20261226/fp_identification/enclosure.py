"""Exact integer enclosures for the normalized, real-valued E6 state-to-bank map."""
import os
for k in ('OPENBLAS_NUM_THREADS','MKL_NUM_THREADS','OMP_NUM_THREADS'):
    os.environ[k]='1'
from fractions import Fraction as F
from math import factorial
import numpy as np

BITS=240
S=1<<BITS
ORDER=40
SQUARES=10
SPLIT=1<<(2+SQUARES)
if not __debug__:
    raise RuntimeError('assertions required')


def ceil(a,b):
    return -((-a)//b)


class Interval:
    """Closed interval in multiples of 1/S."""
    __slots__=('lo','hi')
    def __init__(self,lo,hi):
        assert isinstance(lo,int) and isinstance(hi,int) and lo<=hi
        self.lo,self.hi=lo,hi

    @staticmethod
    def point(x):
        if isinstance(x,Interval):
            return x
        v=F(x)*S
        assert v.denominator==1
        return Interval(v.numerator,v.numerator)

    def __neg__(self):
        return Interval(-self.hi,-self.lo)

    def __add__(self,y):
        z=Interval.point(y)
        return Interval(self.lo+z.lo,self.hi+z.hi)

    __radd__=__add__

    def __sub__(self,y):
        return self+(-Interval.point(y))

    def __rsub__(self,y):
        return -self+y

    def __mul__(self,y):
        if type(y) is int and y>=0:
            return Interval(self.lo*y,self.hi*y)
        z=Interval.point(y)
        p=(self.lo*z.lo,self.hi*z.lo,self.lo*z.hi,self.hi*z.hi)
        return Interval(min(p)//S,ceil(max(p),S))

    __rmul__=__mul__

    def __truediv__(self,y):
        if type(y) is int:
            assert y>0
            return Interval(self.lo//y,ceil(self.hi,y))
        assert y.lo>0
        lo=y.hi if self.lo>=0 else y.lo
        hi=y.lo if self.hi>=0 else y.hi
        return Interval((S*self.lo)//lo,ceil(S*self.hi,hi))

    def mid(self):
        return (self.lo+self.hi)//2

    def radius(self):
        return self.hi-self.mid()

    def maximum(self):
        return max(abs(self.lo),abs(self.hi))


def gaussian(z):
    """Integral from 0 to z of exp(-u^2/2), and value of that integrand at z."""
    x=z*z/2
    assert x.lo>=0 and x.hi<=150*S
    a=b=u=v=Interval.point(1)
    for i in range(1,513):
        a=a*x/i
        b=b*x*2/(2*i+1)
        u+=a
        v+=b
    # Both remaining term ratios are < 1/2. Positive tail <= last term.
    u+=Interval(0,a.hi)
    v+=Interval(0,b.hi)
    e=Interval.point(1)/u
    return z*(v/u),e


def conditional(m,w):
    def primitive(c):
        z=(c-m)/w
        integral,pdf=gaussian(z)
        return integral,-pdf/w,-pdf*z/w
    a,am,aw=primitive(-1)
    b,bm,bw=primitive(1)
    result=[(Interval.point(0),)*3]
    for j in range(-29,30,2):
        v,vm,vw=primitive(F(j,32))
        c=(v-a)/(b-a)
        result.append((c,(vm-am-c*(bm-am))/(b-a),(vw-aw-c*(bw-aw))/(b-a)))
    result.append((Interval.point(1),Interval.point(0),Interval.point(0)))
    return [tuple(y-x for x,y in zip(l,r)) for l,r in zip(result,result[1:])]


class Ball:
    """Integer matrix with an additive radius in induced infinity norm (max row sum)."""
    def __init__(self,a,r):
        assert a.dtype==object and type(r) is int and r>=0
        self.a,self.r=a,r
        self.n=max(abs(a).sum(1))
        assert type(self.n) is int

    @classmethod
    def enclose(cls,z):
        m=np.array([[x.mid() for x in row] for row in z],dtype=object)
        return cls(m,max(sum(x.radius() for x in row) for row in z))

    def __add__(self,y):
        return Ball(self.a+y.a,self.r+y.r)

    def __truediv__(self,d):
        assert d>0
        return Ball(self.a//d,ceil(self.r,d)+self.a.shape[1])

    def __matmul__(self,y):
        r=ceil(self.n*y.r+self.r*(y.n+y.r),S)+y.a.shape[1]
        return Ball((self.a@y.a)//S,r)

    def entry(self,j):
        assert len(self.a)==1
        v=self.a[0,j]
        return Interval(v-self.r,v+self.r)


def generator(x,d,probabilities):
    k,p0,p1,r,ml,mh,w=x
    p=p0+(p1-p0)*d
    a=[[[Interval.point(0) for _ in range(33)] for _ in range(33)] for _ in range(8)]
    for i in range(31):
        l=i-1 if i else 31
        h=i+1 if i<30 else 32
        a[0][i][l],a[0][i][h],a[0][i][i]=k*(1-p),k*p,-k
        a[1][i][l],a[1][i][h],a[1][i][i]=1-p,p,Interval.point(-1)
        for j,t in ((2,1-d),(3,d)):
            a[j][i][l],a[j][i][h]=-k*t,k*t
    for side,probs in enumerate(probabilities):
        pos=31+side
        for j,(val,dm,dw) in enumerate(probs):
            a[0][pos][j]=r*val
            a[4][pos][j]=val
            a[5+side][pos][j]=r*dm
            a[7][pos][j]=r*dw
        a[0][pos][pos]=-r
        a[4][pos][pos]=Interval.point(-1)
    return [Ball.enclose(q) for q in a]


def times(x,y):
    return [x[0]@y[0]]+[a@y[0]+x[0]@b for a,b in zip(x[1:],y[1:],strict=True)]


def matrix_exponential(a):
    # Simultaneously bound the top two blocks of exp([[X,H],[0,X]]).
    x=[v/SPLIT for v in a]
    for h in x[1:]:
        assert 4*(x[0].n+x[0].r+h.n+h.r)<=S
    I=Ball(np.eye(33,dtype=object)*S,0)
    zero=Ball(np.zeros((33,33),dtype=object),0)
    result=[I]+[zero]*7
    for n in range(ORDER,0,-1):
        result=[v/n for v in times(x,result)]
        result[0]=result[0]+I
    remainder=ceil(2*S,4**(ORDER+1)*factorial(ORDER+1))
    result=[Ball(v.a,v.r+remainder) for v in result]
    for _ in range(SQUARES):
        result=times(result,result)
    return result


def bank(mass,schedule,matrices):
    initial=Ball.enclose([[Interval.point(float(p)) for p in mass]])
    zero=Ball(np.zeros((1,33),dtype=object),0)
    z=[initial]+[zero]*7
    u=list(range(-15,16))+[-16,16]
    mask=Ball(np.array([[S*int(i>j) for j in (-8,0,8)] for i in u],dtype=object),0)
    output=[[] for _ in range(8)]
    for step,(dt,d) in enumerate(schedule,1):
        z=times(z,matrices[dt,d])
        if step in (1,2,6):
            for i,row in enumerate(z):
                tail=row@mask
                output[i].extend(tail.entry(j) for j in range(3))
    return output


def evaluate(coords,roots,taps):
    x=[Interval(v,v) for v in coords]
    probs=[conditional(m,x[-1]) for m in x[4:6]]
    tables={}
    for d in (-1,0,1):
        p=matrix_exponential(generator(x,d,probs))
        r=times(p,p)
        s=times(r,p)
        for dt,t in ((.25,p),(.5,r),(.75,s),(1.5,times(s,s))):
            tables[dt,d]=t
    out=[]
    cache={}
    for pair in taps:
        i,j=divmod(int(pair),48)
        if i not in cache:
            cache[i]=bank(roots.prior[i],roots.schedule[i],tables)
        w=[Interval.point(float(z)) for z in roots.projection[j]]
        assert sum(v.maximum() for v in w)<32*S
        out.append([sum(e*f for e,f in zip(w,row,strict=True)) for row in cache[i]])
    return [a[0] for a in out],[a[1:] for a in out]


def inverse(j):
    """Rational inverse of the midpoint and exact orientation sign."""
    rows=[[F(v.mid(),S) for v in row]+[F(i==k) for k in range(7)] for i,row in enumerate(j)]
    assert len(rows)==7
    sign=1
    for i in range(7):
        p=rows[i][i]
        assert p
        sign*=1 if p>0 else -1
        rows[i]=[v/p for v in rows[i]]
        for k in range(7):
            if k!=i:
                a=rows[k][i]
                rows[k]=[v-a*w for v,w in zip(rows[k],rows[i])]
    return [r[7:] for r in rows],sign
