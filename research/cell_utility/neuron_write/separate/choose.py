"""Batched conditional gradient on the minimax dual. Verify the primal columns separately."""
import numpy as np
from .certificate import check


def line(u,v,bias):
    # Minimize ||u+t*v||+t*bias over the unit interval.
    a = (u*u).sum(1)
    b = (u*v).sum(1)
    c = (v*v).sum(1)
    low,high = np.zeros(len(a)),np.ones(len(a))
    for _ in range(44):
        t = (low+high)*.5
        h = b+c*t+bias*np.sqrt(np.maximum(0,a+t*(2*b+t*c)))
        low = np.where(h<=0,t,low)
        high = np.where(h>0,t,high)
    return low


def fit(weight,bias,y):
    groups = np.arange(len(y))
    target = np.array(y)
    n,d = weight.shape
    check(np.isfinite(weight).all() and np.isfinite(bias).all() and bias.shape==(n,))
    a = (weight-weight.mean(1,keepdims=True))*np.sqrt(d)
    u = a[target].copy()
    lower = np.full(len(y),-np.inf)
    upper = np.full(len(y),np.inf)
    keep = np.zeros_like(u)
    stages = {}
    for j in range(33):
        norm = np.linalg.norm(u,axis=1)
        check((norm>0).all())
        z = u/norm[:,None]
        score = a@z.T+bias[:,None]
        own = score[target,groups].copy()
        score[target,groups] = -np.inf
        ix = score.argmax(0)
        new = own-score[ix,groups]
        keep = np.where((new>lower)[:,None],z,keep)
        lower = np.maximum(lower,new)
        if j:
            upper = np.minimum(upper,norm+offset)
            check(np.all(upper>=lower-1.e-8))
        if j in (0,4,32):
            stages[j] = dict(direction=keep.astype(np.float32),lower=lower.tolist(),
                             upper=None if not j else upper.tolist())
        if j==32:
            break
        next_u,next_c = a[target]-a[ix],bias[target]-bias[ix]
        if not j:
            u,offset = next_u,next_c
        else:
            v,c = next_u-u,next_c-offset
            step = line(u,v,c)
            u += step[:,None]*v
            offset += step*c
    return stages
