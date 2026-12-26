"""Direction recombination and exact upper bounds for a ridge objective on binary rows."""
from fractions import Fraction as F

import numpy as np
from scipy.linalg import solve_triangular

from prefix import require
from quadratic import N,RIDGE

Q = 1<<24
H = 1<<36
TOLS = (100,1000,10000)


def columns(op):
    s,b = op.counts
    data = np.zeros((len(b),len(op.parts)))
    for j,(ix,a,_,_) in enumerate(op.parts):
        data[ix,j] = a
    require(np.array_equal(s,data.sum(axis=1)) and (s>=b).all() and (b>=0).all()
            and (data[N]>0).all() and (data<=data[N]).all(),"supports")
    return data


def integers(v):
    require(np.isfinite(v).all() and np.max(abs(v))<2**53 and np.array_equal(np.rint(v),v),
            "non-integral or out of range")
    return list(map(int,v))


def exact(w,b,a,s,lam=RIDGE,bias=N):
    """Inputs w and a are the quantized integers W and their product AW, not real-valued w and Aw."""
    require(w.shape==b.shape==a.shape==(s.shape[0],) and 0<=bias<len(w)
            and type(lam) is int and lam>0,"shape")
    v,rhs,ap = map(integers,(w,b,a))
    ss = [integers(row) for row in s]
    n = ss[bias]
    require(min(n)>0 and all(0<=x<=size for row in ss for x,size in zip(row,n))
            and all(0<=x<=min(rhs[bias],sum(row)) for x,row in zip(rhs,ss))
            and all(sum(row)-x<=sum(n)-rhs[bias] for x,row in zip(rhs,ss)),"counts")
    limit = (sum(n)+lam)*sum(map(abs,v))
    require(limit<2**53 and max(map(abs,ap))<=limit,"integer accumulation")
    r = [y*Q-x for y,x in zip(rhs,ap)]
    numerator = rhs[bias]*Q*Q+sum(x*(u-2*Q*y) for x,u,y in zip(v,ap,rhs))
    obj = F(numerator,2*Q*Q)
    base = F(sum(x*x for x in r),2*lam*Q*Q)
    require(obj>0,"zero or impossible objective")
    # Numerical search for a witness is optional. Its validity only uses integers below.
    sf = s.astype(float)
    c = np.linalg.solve(sf.T@sf+lam*np.diag(sf[bias]),sf.T@(np.asarray(r,dtype=float)/Q))
    z = [round(float(t)*H) for t in c]
    rem = [x*H-Q*sum(si*zi for si,zi in zip(row,z)) for x,row in zip(r,ss)]
    penalty = sum(ni*zi*zi for ni,zi in zip(n,z))
    tighter = F(sum(x*x for x in rem)+lam*Q*Q*penalty,2*lam*Q*Q*H*H)
    if tighter>base:
        tighter,z = base,[0]*len(n)
    return obj,base,tighter,limit,z


def relative(obj,u):
    require(obj>0 and u>=0,"bound domain")
    return dict(absolute=str(u),relative=str(u/(obj-u)) if obj>u else None,
                passes=[d for d in TOLS if (d+1)*u<=obj])


def remap(s):
    # ||v||^2_M^-1 with M = lam*I + S diag(1/n) S'. The common 1/lam
    # factor can be dropped from both terms of the least squares problem.
    basis,r = np.linalg.qr(s/np.sqrt(s[N]),mode="reduced")
    l = np.linalg.cholesky(np.eye(len(r))+r@r.T/RIDGE)
    def apply(v):
        projected = basis.T@v
        return v+basis@(solve_triangular(l,projected,lower=True)-projected)
    return apply


def combine(p,ap,b,transform=None):
    y,v = (b,ap) if transform is None else (transform(b),transform(ap))
    beta,_,rank,_ = np.linalg.lstsq(v,y,rcond=None)
    w = p@beta
    require(np.isfinite(w).all() and rank>0,"subspace solve")
    return w
