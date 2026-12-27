"""Centered log targets from a prior readout on the same training rows."""
import numpy as np
from scipy.linalg import cho_factor,cho_solve
from .archive import need
from .stack import equation

EPS = {"projected":1/31,"small":1/310,"large":10/31}


def transform(scores,eps):
    need(np.isfinite(eps) and eps>0,"positive offset")
    out = np.log(np.maximum(scores,0)+eps)
    out -= out.mean(axis=1,keepdims=True)
    return out


def first(g,c):
    a = g.copy()
    a.flat[::len(a)+1] += 8
    a[-1,-1] -= 8
    factor = cho_factor(a,lower=True,check_finite=True)
    return factor,cho_solve(factor,c)


def central(x,y,eps):
    label = np.eye(int(y.max())+1)[y]
    f,r = first(x.T@x,x.T@label)
    t = transform(x@r,eps)
    return cho_solve(f,x.T@t)


def aggregate(x,y,shards,eps):
    ids = np.unique(shards)
    k = int(y.max())+1
    need(len(x)==len(y)==len(shards) and k>=2 and np.all(x[:,-1]==1),"shape or bias")
    parts = [np.flatnonzero(shards==p) for p in ids]
    records = [equation(x[t],y[t],k) for t in parts]
    g = sum(a for a,b,n in records)
    c = sum(b for a,b,n in records)
    f,r = first(g,c)
    right = np.zeros_like(c)
    used = 0
    leaked = 0.
    for t in parts:
        v = x[t]
        h = transform(v@r,eps)
        raw = (v.T@h[:,:-1]).astype("<f8",copy=False).tobytes()
        used += len(raw)
        columns = np.frombuffer(raw,dtype="<f8").reshape(len(c),k-1)
        last = -columns.sum(axis=1)
        check = v.T@h[:,-1]
        leaked = max(leaked,float(np.max(abs(last-check))))
        right[:,:-1] += columns
        right[:,-1] += last
    result = cho_solve(f,right)
    gap = float(np.max(abs(result-central(x,y,eps))))
    need(gap<1e-7 and leaked<1e-6,"central agreement")
    return result,dict(shards=len(parts),first_up=sum(r[2] for r in records),
                       broadcast_each=r.nbytes,second_up=used,restored_error=leaked,delta=gap)
