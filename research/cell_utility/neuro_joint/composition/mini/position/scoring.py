"""Score static priors across many independent draws without a dense 4-D array."""
import numpy as np

from ..adapt.weights import blend
from ..source import WORDS,check


K = len(WORDS)
EPS = 1e-15


def dense(p,y):
    top = (p>=p.max(axis=1,keepdims=True)-EPS).argmax(axis=1)
    brier = 1+(p*p).sum(axis=1)-2*p[np.arange(len(y)),y]
    return np.stack((top==y,brier),axis=1)


def lexicographic(priors,local,w):
    # Unobserved path classes have exactly the same local probability in
    # each row. Among them probability is nondecreasing in the donor prior.
    floor = local.min(axis=1)
    seen = np.flatnonzero((local>floor[:,None]).any(axis=0))
    rest = np.setdiff1d(np.arange(K),seen)
    check(len(rest)>0,"dense support")
    order = np.argsort(priors[:,rest],axis=1,kind="stable")
    ids = rest[order]
    arranged = np.take_along_axis(priors,ids,axis=1)
    ties = np.minimum.accumulate(ids[:,::-1],axis=1)[:,::-1]
    best = blend(arranged[:,-1:],floor,w)
    if len(seen):
        values = blend(priors[:,None,seen],local[None,:,seen],w)
        best = np.maximum(best,values.max(axis=2))
        eligible = values>=best[...,None]-EPS
        selected = np.where(eligible.any(axis=2),seen[eligible.argmax(axis=2)],K)
    else:
        selected = np.full(best.shape,K)
    # Find the leftmost admissible sorted probability, then take the
    # smallest original path index among the suffix (including near ties).
    lo = np.zeros(best.shape,dtype=int)
    hi = np.full(best.shape,len(rest),dtype=int)
    rows = np.arange(len(priors))[:,None]
    for _ in range(len(rest).bit_length()):
        mid = (lo+hi)//2
        accept = blend(arranged[rows,np.minimum(mid,len(rest)-1)],floor,w)>=best-EPS
        hi = np.where(accept,mid,hi)
        lo = np.where(accept,lo,np.minimum(hi,mid+1))
    check(np.array_equal(lo,hi),"binary search")
    other = np.where(hi<len(rest),ties[rows,np.minimum(hi,len(rest)-1)],K)
    chosen = np.minimum(other,selected)
    check((chosen<K).all(),"unresolved tie")
    return chosen


def many(priors,local,w,keys,y):
    # Exact quadratic expansion up to floating-point roundoff.
    norm = w*w*(priors*priors).sum(axis=1)[:,None]+(1-w)**2*(local*local).sum(axis=1)
    norm += 2*w*(1-w)*(priors@local.T)
    chosen = lexicographic(priors,local,w)
    brier = 1+norm[:,keys]-2*blend(priors[:,y],local[keys,y],w)
    return np.stack((chosen[:,keys]==y,brier),axis=2)


def average(priors,calibration,keys,y,m):
    w = 4/(m+4)
    out = np.zeros((len(priors),len(y),2))
    laws = calibration[m]
    for j,local in enumerate(laws):
        score = many(priors,local,w,keys,y)
        if not j:
            for i in {0,len(priors)-1}:
                original = dense(blend(priors[i],local,w)[keys],y)
                check(np.allclose(original,score[i],atol=1e-12,rtol=0),"sparse score drift")
        out += score
    return out/len(laws)
