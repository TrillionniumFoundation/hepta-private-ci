"""Rank-limited edits with exact input constraints, rebased from unprojected moments."""
from dataclasses import dataclass
import numpy as np

from massive_panel import require


@dataclass(frozen=True)
class Stats:
    gram: np.ndarray
    rhs: np.ndarray
    counts: np.ndarray
    size: int

    def combine(self, other, sign=1):
        require(type(sign) is int and sign in (-1,1),"operation")
        c = self.counts + sign*other.counts
        n = self.size+sign*other.size
        require(np.min(c)>=0 and int(c.sum())==n, "inconsistent action history")
        return Stats(self.gram+sign*other.gram, self.rhs+sign*other.rhs, c, n)


def stats(x,y,m):
    require(x.ndim==2 and y.ndim==1 and len(x)==len(y) and
            np.issubdtype(y.dtype,np.integer) and ((0<=y)&(y<m)).all() and
            np.isfinite(x).all(), "features or actions")
    return Stats(x.T@x, x.T@np.eye(m)[y], np.bincount(y,minlength=m), len(y))


def bases(before, support, mode):
    require(mode in ("free","columns","anchors"), "edit subspace")
    d,m = before.shape
    if mode=="free":
        return np.eye(d), np.arange(m)
    live = np.flatnonzero(support)
    if mode=="columns" or support.all():
        return np.eye(d), live
    left,s,_ = np.linalg.svd(before[:,~support], full_matrices=True)
    tol = max(d,m)*np.finfo(float).eps*(s[0] if len(s) else 0.)
    return left[:,int(np.sum(s>tol)):], live


@dataclass(frozen=True)
class Family:
    base: np.ndarray
    u: np.ndarray
    columns: np.ndarray
    root: np.ndarray
    left: np.ndarray
    singular: np.ndarray
    right: np.ndarray

    def in_basis(self,r):
        require(type(r) is int and 0<=r<=len(self.singular),"invalid rank")
        best = (self.left[:,:r]*self.singular[:r])@self.right[:r]
        return np.linalg.solve(self.root.T, best)

    def factors(self,r):
        require(type(r) is int and 0<=r<=len(self.singular),"invalid rank")
        left = self.u @ np.linalg.solve(self.root.T,self.left[:,:r]*self.singular[:r])
        right = np.zeros((r,self.base.shape[1]))
        right[:,self.columns] = self.right[:r]
        return left,right

    def update(self,r,euclidean=False):
        if euclidean:
            full = self.in_basis(len(self.singular))
            l,s,vh = np.linalg.svd(full,full_matrices=False)
            require(type(r) is int and 0<=r<=len(s),"invalid rank")
            update = np.zeros_like(self.base)
            update[:,self.columns] = self.u @ ((l[:,:r]*s[:r])@vh[:r])
            return update
        a,b = self.factors(r)
        return a@b


def fit(state,p,mode,lam=64.):
    d,m = p.shape
    require(lam>0 and np.isfinite(lam) and np.isfinite(p).all() and
            state.gram.shape==(d,d) and state.rhs.shape==(d,m) and
            state.counts.shape==(m,), "fit dimensions")
    u,col = bases(p,state.counts>0,mode)
    a = u.T@state.gram@u + lam*np.eye(u.shape[1])
    l = np.linalg.cholesky(a)
    b = np.linalg.solve(l, u.T@(state.rhs-state.gram@p)[:,col])
    left,s,vh = np.linalg.svd(b, full_matrices=False)
    return Family(p,u,col,l,left,s,vh)


def objective(x,y,p,delta,lam=64.):
    residual = x@(p+delta)-np.eye(p.shape[1])[y]
    return float((residual**2).sum()+lam*(delta**2).sum())


def frob(a):
    return float(np.linalg.norm(a))
