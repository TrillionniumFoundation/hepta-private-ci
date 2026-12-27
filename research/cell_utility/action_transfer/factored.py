"""Reuse the input block of the augmented normal equations. No changed training rows."""
import numpy as np
from scipy.sparse import csr_matrix,issparse
from .archive import need
from .model import WIDTH,readout


def expand(x):
    return x.toarray() if issparse(x) else np.asarray(x)


def aggregate(x,z):
    h = expand(x.T@x)
    c = expand(x.T@z)
    # Use one flat numeric body per simulated source, without zero compression.
    tri = np.triu_indices(len(h))
    packet = np.concatenate([h[tri],c.ravel()])
    rebuilt = np.empty_like(h)
    rebuilt[tri] = packet[:len(tri[0])]
    rebuilt[tri[::-1]] = rebuilt[tri]
    return rebuilt,packet[len(tri[0]):].reshape(c.shape),packet.nbytes


def fit(x,y,group,keys,seed,mode):
    need(mode in ("block","sparse","central"),"kernel")
    rng = np.random.default_rng(seed)
    k = int(y.max())+1
    target = np.eye(k)[y]
    g = np.zeros((x.shape[1],x.shape[1]))
    c = np.zeros((x.shape[1],k))
    bodies = []
    packs = []
    if mode=="central":
        keys = [None]
    for key in keys:
        a,b = (x,target) if key is None else (x[group==key],target[group==key])
        a = a.astype(np.float64)
        if mode=="sparse":
            a = csr_matrix(a)
        if key is None:
            g,c = a.T@a,a.T@b
        else:
            gi,ci,n = aggregate(a,b)
            g += gi
            c += ci
            packs.append(n)
        bodies.append((a,b))
    directions = readout(g,c)@(2*rng.choice([-1,1],size=(k,WIDTH)))
    hh = np.zeros((WIDTH,WIDTH))
    hc = np.zeros((WIDTH,k+x.shape[1]))
    for a,b in bodies:
        h = np.tanh(a@directions)
        if mode=="central":
            hh = h.T@h
            hc = np.column_stack([h.T@b,h.T@a])
        else:
            l,r,n = aggregate(h,b)
            # Send H'X only once, since X'H is its transpose.
            extra = np.ascontiguousarray((a.T@h).T)
            hh += l
            hc[:,:k] += r
            hc[:,k:] += extra
            packs.append(n+extra.nbytes)
    aug = np.block([[hh,hc[:,k:]],[hc[:,k:].T,g]])
    w = readout(aug,np.vstack([hc[:,:k],c]))
    size = 0 if mode=="central" else len(keys)*directions.nbytes
    return (directions,w),dict(up=sum(packs),down=size)
