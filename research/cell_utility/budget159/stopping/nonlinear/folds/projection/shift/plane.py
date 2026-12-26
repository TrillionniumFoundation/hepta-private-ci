"""Represent a fixed output menu by an equal-score direction in hidden space."""
import math

import numpy as np


def check(valid):
    if not valid:
        raise ValueError("no verified separator or invalid input")


def solve(table,ids):
    check(table.ndim==2 and 0<len(ids)<len(table) and len(ids)==len(set(ids))
          and min(ids)>=0 and max(ids)<len(table) and np.isfinite(table).all())
    a,other = table[ids],np.delete(table,ids,axis=0)
    u = np.linalg.pinv(a)@np.ones(len(ids))
    _,s,r = np.linalg.svd(a,full_matrices=True)
    check(len(ids)<table.shape[1] and min(s)>1e-10)
    z = r[len(ids):].T
    for j in range(4001):
        extra = other@u-.65
        i = int(extra.argmax())
        if extra[i]<=0:
            check(max(abs(a@u-1))<1e-10)
            return u,dict(iterations=j,other_max=float(max(other@u)),
                          action_error=float(max(abs(a@u-1))),norm=float(np.linalg.norm(u)))
        if j==4000:
            break
        normal = z@(z.T@other[i])
        check(normal@normal>1e-16)
        u += (-extra[i]-.02)*normal/(normal@normal)
    raise ValueError("no separator within budget")


def direction(keys,basis):
    k = keys@basis
    gram = k.T@k
    ridge = .01*np.trace(gram)/len(gram)
    check(ridge>0)
    return basis@np.linalg.solve(gram+ridge*np.eye(len(gram)),k.sum(axis=0))


def calibration(states,table,ids,u,f):
    # Sufficient per-row gain for any action, using the strongest competing non-action.
    check(len(f)==len(states)>0)
    y = states@table.T
    other = np.delete(y,ids,axis=1).max(axis=1)
    advantage = other-y[:,ids].max(axis=1)
    gap = min((table@u)[ids])-max(np.delete(table@u,ids))
    check(gap>0)
    use = f>0
    required = float(np.max(advantage[use]/(gap*f[use]),initial=0))
    scale = 2**math.ceil(math.log2(max(1,2*required)))
    check(np.isfinite(scale))
    return dict(multiplier=scale,nonpositive=int((~use).sum()),
                worst_required=required,lowest=float(min(f)),margin=float(gap))


def dynamic(states,table,u,ids):
    gap = min((table@u)[ids])-max(np.delete(table@u,ids))
    check(gap>0)
    scale = 1+2*np.linalg.norm(table,axis=1).max()*np.linalg.norm(states,axis=1)/gap
    return states+scale[:,None]*u


def routed(keys,base,delta,enabled):
    if type(enabled) is not bool:
        raise ValueError("explicit boolean mode required")
    return base+keys@delta if enabled else base.copy()
