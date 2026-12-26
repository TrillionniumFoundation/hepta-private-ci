"""Sufficient statistics per caller type and the shared-plus-private least squares solution."""
import numpy as np


def need(ok):
    if not ok:
        raise ValueError("invalid state or fit")


def aggregate(parts):
    g,r = (np.stack([part[i] for part in parts]) for i in (0,1))
    return g.sum(axis=0),r.sum(axis=0)


def stats(x,role,y):
    need(x.ndim==2 and len(x)>0 and y.ndim==2 and len(x)==len(y))
    need(role.shape==(len(x),) and np.all((role==0)|(role==1)))
    need(np.all((x==0)|(x==1)) and np.all((y==0)|(y==1)) and np.all(y.sum(axis=1)==1))
    g,r = [],[]
    for k in (0,1):
        m = role==k
        a = x[m].astype(float)
        g.append(a.T@a)
        r.append(a.T@y[m].astype(float))
    return np.array(g),np.array(r)


def solve(g,r,mode):
    d = g.shape[1]
    eye = np.eye(d)
    if mode=="shared":
        w = np.linalg.solve(g.sum(axis=0)+4*eye,r.sum(axis=0))
        return np.stack((w,w))
    if mode=="independent":
        return np.linalg.solve(g+4*eye,r)
    if mode=="coupled":
        a = np.block([[g[0]+(8/3)*eye,(-4/3)*eye],
                      [(-4/3)*eye,g[1]+(8/3)*eye]])
        return np.linalg.solve(a,np.concatenate(r)).reshape(r.shape)
    if mode=="explicit":
        a,b = g
        z = np.zeros_like(a)
        mat = np.block([[a+b,a,b],[a,a,z],[b,z,b]])
        v = np.linalg.solve(mat+4*np.eye(3*d),np.vstack((r.sum(axis=0),r[0],r[1])))
        return v[:d]+v[d:].reshape(r.shape)
    raise ValueError("mode")


def predict(x,role,coeff):
    need(len(x)==len(role) and np.all((role==0)|(role==1)))
    out = np.empty((len(x),coeff.shape[-1]))
    for k in (0,1):
        m = role==k
        out[m] = x[m]@coeff[k]
    need(np.isfinite(out).all())
    return out
