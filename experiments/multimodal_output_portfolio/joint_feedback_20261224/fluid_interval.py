"""Binary64 enclosing arithmetic for fixed recorded coefficients. No BLAS reductions or libm log."""
from fractions import Fraction
import numpy as np


def down(x):
    return np.nextafter(x,-np.inf)


def up(x):
    return np.nextafter(x,np.inf)


def between(a):
    return a if isinstance(a,I) else I(a)


class I:
    __array_priority__=10000

    def __init__(self,a,b=None):
        self.l=np.asarray(a,dtype=float)
        self.h=np.asarray(b,dtype=float) if b is not None else self.l

    def checked(self):
        if not (np.isfinite(self.l).all() and np.isfinite(self.h).all() and (self.l<=self.h).all()):
            raise ValueError("invalid enclosure")
        return self

    def __getitem__(self,i):
        return I(self.l[i],self.h[i])

    def __neg__(self):
        return I(-self.h,-self.l)

    def __add__(self,y):
        b=between(y)
        return I(down(self.l+b.l),up(self.h+b.h))

    __radd__=__add__

    def __sub__(self,y):
        b=between(y)
        return I(down(self.l-b.h),up(self.h-b.l))

    def __rsub__(self,y):
        return between(y)-self

    def __mul__(self,y):
        b=between(y)
        m=self.l*b.l
        n=self.h*b.h
        a=self.l*b.h
        d=self.h*b.l
        return I(down(np.minimum(np.minimum(a,d),np.minimum(m,n))),
                 up(np.maximum(np.maximum(a,d),np.maximum(m,n))))

    __rmul__=__mul__

    def inv(self):
        if np.any((self.l<=0.)&(self.h>=0.)):
            raise ValueError("zero divisor")
        return I(down(1./self.h),up(1./self.l))

    def __truediv__(self,y):
        return self*between(y).inv()

    def __rtruediv__(self,y):
        return self.inv()*y

    def sq(self):
        a=self.l*self.l
        b=self.h*self.h
        return I(np.where((self.l<=0.)&(self.h>=0.),0.,np.maximum(0.,down(np.minimum(a,b)))),
                 up(np.maximum(a,b)))

    def sqrt(self):
        if np.any(self.l<0.):
            raise ValueError("negative root")
        return I(np.maximum(0.,down(np.sqrt(self.l))),up(np.sqrt(self.h)))

    def maximum(self,y):
        b=between(y)
        return I(np.maximum(self.l,b.l),np.maximum(self.h,b.h))

    def minimum(self,y):
        b=between(y)
        return I(np.minimum(self.l,b.l),np.minimum(self.h,b.h))

    def max(self,axis=-1):
        return I(self.l.max(axis),self.h.max(axis))

    def sum(self,axis=-1):
        a,b=np.moveaxis(self.l,axis,-1),np.moveaxis(self.h,axis,-1)
        while a.shape[-1]>1:
            if a.shape[-1]%2:
                fill=np.zeros((*a.shape[:-1],1))
                a,b=np.concatenate((a,fill),-1),np.concatenate((b,fill),-1)
            a=down(a[...,0::2]+a[...,1::2])
            b=up(b[...,0::2]+b[...,1::2])
        return I(a[...,0],b[...,0])

    def cumsum(self,axis):
        out=[]
        for x,y in zip(np.moveaxis(self.l,axis,0),np.moveaxis(self.h,axis,0)):
            v=I(x,y)
            out.append(v if not out else out[-1]+v)
        return stack(out,axis)

    def log(self):
        return I(logpoint(self.l).l,logpoint(self.h).h)


def stack(arr,axis):
    return I(np.stack([a.l for a in arr],axis),np.stack([a.h for a in arr],axis))


def cat(arr,axis):
    return I(np.concatenate([a.l for a in arr],axis),np.concatenate([a.h for a in arr],axis))


# For 1<=m<=2, z=(m-1)/(m+1) lies in [0,1/3].
# ln(m) = 2*z*(1+z^2/3+...), all terms nonnegative.
N=22
REMAINDER=1.e-20
if not (2*Fraction(1,3)**(2*N+1)/((2*N+1)*(1-Fraction(1,9))) < Fraction.from_float(REMAINDER)):
    raise ArithmeticError("tail")


def series(m):
    z=(m-1)/(m+1)
    square=z.sq()
    t=I(1)/(2*N-1)
    for k in reversed(range(N-1)):
        t=t*square+I(1)/(2*k+1)
    return 2*z*t+I(0.,REMAINDER)


LN2=series(I(2.))


def logpoint(x):
    if np.any(x<=0.) or not np.isfinite(x).all():
        raise ValueError("log support")
    v,e=np.frexp(x)
    return series(I(v*2.))+(e-1)*LN2


class Groups:
    """Pairwise sums over a fixed partition with positive counts."""
    def __init__(self,g):
        order=np.argsort(g,kind="stable")
        self.order=order
        self.steps=[]
        self.size=np.bincount(g)
        if np.any(self.size<=0):
            raise ValueError("missing group")
        k=g[order]
        while len(k)>len(self.size):
            start=np.r_[True,k[1:]!=k[:-1]]
            index=np.arange(len(k))
            keep=index[(index-np.maximum.accumulate(np.where(start,index,0)))%2==0]
            pair=keep[(np.r_[k[:-1]==k[1:],False])[keep]]
            self.steps.append((keep,pair,np.searchsorted(keep,pair)))
            k=k[keep]
        if not np.array_equal(k,np.arange(len(self.size))):
            raise ValueError("partition")

    def sum(self,x):
        a,b=x.l[self.order],x.h[self.order]
        for keep,paired,target in self.steps:
            u,v=a[keep],b[keep]
            u[target]=down(a[paired]+a[paired+1])
            v[target]=up(b[paired]+b[paired+1])
            a,b=u,v
        return I(a,b)

    def mean(self,x):
        return self.sum(x)/self.size
