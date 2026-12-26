"""Solve a ridge path by eliminating the existing block once."""
import numpy as np

PENALTIES = (None,4096,1024,256,64,16,4,1,.25)


def need(ok):
    if not ok:
        raise ValueError("invalid conditional fit")


def path(g,r,h):
    n = len(g)
    d = n-h
    need(g.shape==(n,n) and 0<d<n and r.ndim==2 and len(r)==n and r.shape[1]>0)
    need(np.isfinite(g).all() and np.isfinite(r).all() and np.array_equal(g,g.T))
    b = g[:d,d:]
    a = g[:d,:d]+4*np.eye(d)
    ux = np.linalg.solve(a,np.column_stack((r[:d],b)))
    base = ux[:,:r.shape[1]]
    shift = ux[:,r.shape[1]:]
    s = g[d:,d:]-b.T@shift
    lam,v = np.linalg.eigh(.5*(s+s.T))
    need(lam[0]>-1.e-7)
    rhs = v.T@(r[d:]-b.T@base)
    weights = [np.vstack((base,np.zeros_like(rhs)))]
    for p in PENALTIES[1:]:
        extra = v@(rhs/(lam[:,None]+p))
        weights.append(np.vstack((base-shift@extra,extra)))
    return weights


def dense(g,r,h):
    d = len(g)-h
    a = g+4*np.eye(len(g))
    result = [np.vstack((np.linalg.solve(a[:d,:d],r[:d]),np.zeros_like(r[d:])))]
    for p in PENALTIES[1:]:
        z = a.copy()
        z[d:,d:] += (p-4)*np.eye(h)
        result.append(np.linalg.solve(z,r))
    return result


def pick(rows):
    keys = ("exact","selected","correct")
    def dominates(r):
        return all(r[k]>=rows[0][k] for k in keys)
    valid = [i for i,r in enumerate(rows) if dominates(r)]
    top = max(valid,key=lambda i:tuple(rows[i][k] for k in keys))
    hits = max(range(len(rows)),key=lambda i:rows[i]["correct"])
    return dict(main=top,accuracy=hits)
