"""Integer enclosures of kernel ridge predictions, independent of the solver's precision."""
from functools import lru_cache
from math import isqrt

import numpy as np

from collect_stats import need

P = 100
Q = 90
HALF = 1<<24


def ceiling_sqrt(n):
    need(type(n) is int and n>=0,"squared norm")
    x = isqrt(n)
    return x+int(x*x<n)


@lru_cache(maxsize=None)
def element(c,a,b):
    """Outward multiples of 2**-P enclosing 1+16c/sqrt(a*b)."""
    need(0<=c<=min(a,b) and max(a,b)<=711,"intersection")
    base = 1<<P
    if not c:
        return base,base
    num = (16*c*base)**2
    x = isqrt(num//(a*b))
    return base+x,base+x+(x*x*a*b<num)


def original(x,n):
    bits = np.asarray(x[:,:-1]!=0,dtype=np.int64)
    sizes = bits.sum(axis=1).tolist()
    counts = bits@bits[:n].T
    lo,hi = (np.empty(counts.shape,dtype=object) for _ in range(2))
    for i,row in enumerate(counts.tolist()):
        for j,v in enumerate(row):
            lo[i,j],hi[i,j] = element(v,sizes[i],sizes[j])
    return lo,hi,1<<P,17


def encoded(x,n,precision):
    """Exact Gram for the represented numbers, including binary64 without quantization."""
    need(1<=n<=len(x) and np.isfinite(x).all() and x.ndim==2,"design")
    if precision:
        need(precision in (8,16) and x.shape[1]<=712 and np.max(np.abs(x))<=4,"fixed range")
        u = 1<<precision
        data = np.rint(u*x).astype(np.int64)
        need(np.array_equal(data/u,x) and x.shape[1]*(4*u)**2<1<<63,"fixed exact")
        K = (data@data[:n].T).astype(object)
        peak = int(np.max((data*data).sum(axis=1)))
    else:
        # Exact dyadics. No bound on a BLAS rounding error is needed.
        ratios = [[float(v).as_integer_ratio() for v in row] for row in x]
        u = max(d for row in ratios for _,d in row)
        data = np.asarray([[a*(u//d) for a,d in row] for row in ratios],dtype=object)
        K = data@data[:n].T
        peak = max(sum(v*v for v in row) for row in data.tolist())
    bound = (peak+u*u-1)//(u*u)
    need(1<=bound<=18,"feature norm")
    return K,K,u*u,bound


def interval(lo,hi,t):
    if lo is hi:
        z = lo@t
        return z,z
    p = np.maximum(t,0)
    m = np.minimum(t,0)
    return lo@p+hi@m,lo@m+hi@p


def correction(s,e,f,scale):
    # For any rounded candidate this refinement only improves the witness.
    # Correctness never depends on convergence, conditioning or rounding mode.
    v = np.asarray((e+f)/(2*scale),np.float64)
    return np.asarray([[round(x) for x in r] for r in np.linalg.solve(s,v)],dtype=object)


def certify(gram,ids,y,n=128):
    lo,hi,u,bound = gram
    need(0<len(ids)==len(y) and 0<=min(ids)<=max(ids)<n and len(set(ids))==len(ids),"subset")
    rows = ids+list(range(n,len(lo)))
    L = lo[np.ix_(rows,ids)]
    H = L if hi is lo else hi[np.ix_(rows,ids)]
    m = len(ids)
    A = L[:m].copy()
    B = A if H is L else H[:m].copy()
    for i in range(m):
        A[i,i] += 4*u
        if A is not B:
            B[i,i] += 4*u
    need(y.shape==(m,4) and np.all((y==0)|(y==1)),"labels")
    s = np.asarray((A+B)/(2*u),np.float64)
    scale = u<<Q
    rhs = y.astype(np.int64).astype(object)*scale
    alpha = correction(s,rhs,rhs,u)
    for step in range(3):
        a,b = interval(A,B,alpha)
        e,f = rhs-b,rhs-a
        if step<2:
            alpha += correction(s,e,f,u)
    radius = []
    for j in range(4):
        r2 = sum(max(int(r)**2,int(t)**2) for r,t in zip(e[:,j],f[:,j],strict=True))
        radius.append(ceiling_sqrt((bound*r2+3)//4))
    test = L[m:]
    left,right = interval(test,test if L is H else H[m:],alpha)
    return left-radius,right+radius,scale


def classify(box,half=False):
    lo,hi,scale = box
    need(np.all(lo<=hi) and scale%(1<<25)==0,"interval")
    threshold = (HALF-int(not half))*(scale>>25)
    positive = lo>=threshold
    negative = hi<threshold
    return np.where(positive,1,np.where(negative,0,-1))


def compare(left,right):
    l,h,a = left
    v,w,b = right
    # Upper bound across all absolute differences, in exact common units.
    num = int(np.max(np.maximum(h*b-v*a,w*a-l*b)))
    den = a*b
    return (num*(10**18)+den-1)//den
