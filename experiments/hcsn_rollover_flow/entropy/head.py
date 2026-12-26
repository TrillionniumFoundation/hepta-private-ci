"""One regularized hard-label CE. Explicit candidate writes and head gradients."""
import os
for key in ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "MKL_NUM_THREADS", "BLIS_NUM_THREADS"):
    os.environ[key] = "1"
import numpy as np
from scipy.linalg import cholesky, solve_triangular as tri
from scipy.optimize import brentq, minimize
from scipy.special import wrightomega
from dataclasses import dataclass

TOL, REF = 1e-3, 1e-8


def loss(z, y, mass):
    z = z - np.max(z, axis=1, keepdims=True)
    p = np.exp(z)
    s = p.sum(axis=1, keepdims=True)
    p /= s
    ce = mass @ (np.log(s[:, 0]) - (y*z).sum(1))
    return ce, (p-y)*mass[:, None]


@dataclass
class Data:
    x: object   # None means identity. Optimize nonempty groups only.
    y: np.ndarray
    mass: np.ndarray

    def __post_init__(self):
        self.c = self.y.shape[1]
        self.d = len(self.y) if self.x is None else self.x.shape[1]
        assert self.mass.shape == (len(self.y),) and self.mass.min() > 0
        assert abs(self.mass.sum()-1)<1e-12 and np.max(abs(self.y.sum(1)-1))<1e-12
        assert self.y.min()>=0

    def logits(self, w):
        return w if self.x is None else self.x@w

    def back(self, e):
        return e if self.x is None else self.x.T@e

    def eval(self, w, lam):
        ce, r = loss(self.logits(w), self.y, self.mass)
        grad = self.back(r)+lam*w
        return ce + .5*lam*(w*w).sum(), grad, (grad*grad).sum()/(2*lam)

    def factor(self, lam):
        # Exact derivative metric at uniform predictions on the centered subspace.
        if self.x is None:
            v = np.sqrt(self.mass[:,None]/self.c+lam)
            return lambda a: a/v, lambda a: a/v
        h = self.x.T@(self.mass[:,None]*self.x)/self.c
        h.flat[::len(h)+1] += lam
        l = cholesky(h,lower=True,check_finite=False)
        return (lambda a: tri(l,a,lower=True,check_finite=False),
                lambda a: tri(l,a,lower=True,trans='T',check_finite=False))

    def write(self, lam, calibrate=False):
        left, right = self.factor(lam)
        w = right(left(self.back((self.y-1/self.c)*self.mass[:,None])))
        count = 0
        if calibrate:
            z, penalty = self.logits(w), lam*(w*w).sum()
            def slope(t):
                nonlocal count
                count += 1
                return (loss(z*t,self.y,self.mass)[1]*z).sum()+t*penalty
            if slope(0.)<0:
                upper=1.
                while slope(upper)<0:
                    upper*=2.
                w = w*brentq(slope,0.,upper)
        # No parameters are changed using this gradient.
        return w, count, self.eval(w,lam)

    def group(self, lam):
        if self.x is not None:
            raise ValueError('The separable formula requires disjoint groups')
        tau = lam/self.mass[:,None]
        lo = np.full_like(tau,np.log(self.c))
        hi = lo + self.y.max(1,keepdims=True)/tau
        z = self.y/tau-np.log(tau)
        t = lo.copy()
        # Invert log p + p/tau = q/tau - log Z. Newton on log Z.
        for it in range(1,61):
            omega = wrightomega(z-t)
            p = tau*omega
            gap = p.sum(1,keepdims=True)-1
            if np.max(abs(gap)) < 1e-12:
                break
            lo, hi = np.where(gap>0,t,lo), np.where(gap>0,hi,t)
            cand = t + gap/(p/(1+omega)).sum(1,keepdims=True)
            t = np.where(abs(gap)<1e-12,t,
                         np.where((cand>lo)&(cand<hi),cand,.5*(lo+hi)))
        else:
            raise ArithmeticError('Group normalization')
        w = (self.y-p)/tau
        w -= w.mean(1,keepdims=True)
        result = self.eval(w,lam)
        assert result[2] < REF
        return w, it, result

    def bp(self,lam,tol):
        left,right = self.factor(lam)
        class Found(Exception):
            pass
        evaluations = 0
        def fun(v):
            nonlocal evaluations
            evaluations += 1
            w = right(v.reshape(self.d,self.c))
            w -= w.mean(1,keepdims=True)
            out = self.eval(w,lam)
            if out[2] <= tol:
                raise Found(w,evaluations,out)
            return out[0],left(out[1]-out[1].mean(1,keepdims=True)).ravel()
        try:
            res = minimize(fun,np.zeros(self.d*self.c),method='L-BFGS-B',jac=True,
                           options=dict(ftol=1e-15,gtol=1e-14,maxiter=400))
        except Found as done:
            return done.args
        raise ArithmeticError((res.message, self.eval(right(res.x.reshape(self.d,self.c)),lam)[2]))


def audit(data,w,lam,record):
    # Extended precision recalculation, not used for selection or the time budget.
    x = None if data.x is None else data.x.astype(np.longdouble)
    z = w.astype(np.longdouble) if x is None else x@w.astype(np.longdouble)
    z -= z.max(1,keepdims=True)
    p = np.exp(z)
    p /= p.sum(1,keepdims=True)
    logs = np.log(p)
    r = (p-data.y)*data.mass[:,None]
    a = r if x is None else x.T@r
    h = -(data.mass[:,None]*p*logs).sum()
    lower = h-(a*a).sum()/(2*lam)
    primal = -(data.mass[:,None]*data.y*logs).sum()+lam*(w.astype(np.longdouble)**2).sum()/2
    err = max(abs(primal-record[0]),abs((primal-lower)-record[2]))
    assert err < 1e-10*(1+abs(record[2]))
    return float(err)
