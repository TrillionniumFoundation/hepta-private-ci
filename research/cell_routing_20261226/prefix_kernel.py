"""Online prediction given only target probabilities, in sequence-major order."""
from time import perf_counter_ns

import numpy as np

from chapter_replication import check

SHARE = 1/64
GROUPS = {"pair4":(3,1),"pair8":(3,2),"neural":(3,4,5,6),"full":tuple(range(7))}


def starts(lens):
    check(lens.ndim==1 and len(lens)>0 and lens.dtype.kind in "iu" and
          np.all(lens>=1) and int(max(lens))<2**31,"lengths")
    return np.cumsum(lens,dtype=np.int64)-lens.astype(np.int64)


def validate(p,lens):
    s = starts(lens)
    check(p.ndim==2 and p.dtype==np.float64 and p.shape[1]>=2 and
          int(s[-1])+int(lens[-1])==len(p) and np.all((p>0)&(p<=1)),"matrix")
    return s


def online(p,lens):
    """At each step read probabilities of the newly observed outcome only once.

    Logarithmic weights for the long-memory mixture prevent irreversible
    underflow. Fixed-share weights always have a positive floor.
    """
    s = validate(p,lens)
    n,k = p.shape
    begin = perf_counter_ns()
    equal = p.mean(axis=1)
    t1 = perf_counter_ns()
    out = np.empty(n)
    share = np.empty(n)
    logw = np.zeros((len(s),k))
    w = np.full_like(logw,1/k)
    for j in range(int(max(lens))):
        i = np.flatnonzero(lens>j)
        pos = s[i]+j
        seen = p[pos]
        old = logw[i]
        post = np.exp(old-old.max(axis=1,keepdims=True))
        post /= post.sum(axis=1,keepdims=True)
        # Both predictions are priced before incorporating the outcome.
        out[pos] = (post*seen).sum(axis=1)
        flow = w[i]*seen
        share[pos] = flow.sum(axis=1)
        logw[i] = old+np.log(seen)
        w[i] = (1-SHARE)*flow/share[pos,None]+SHARE/k
    end = perf_counter_ns()
    check(np.all((out>0)&(out<=1+2.e-15)) and np.all((share>0)&(share<=1+2.e-15)),
          "precision")
    return np.column_stack((equal,out,share)),[t1-begin,end-t1]


def account(p,lens,y):
    s = validate(p,lens)
    check(y.shape==(len(p),3) and np.isfinite(y).all() and np.all(y>0),"mixture")
    n,k = p.shape
    # Independently compute the full-sequence marginal from individual NLLs.
    loss = -np.log(p)
    total = np.add.reduceat(loss,s,axis=0)
    best = total.min(axis=1)
    code = np.log(float(k))
    exact = best+code-np.log(np.exp(best[:,None]-total).sum(axis=1))
    real = np.add.reduceat(-np.log(y),s,axis=0)
    error = np.abs(exact-real[:,1])
    # The comparator may keep an expert, or switch once after any target.
    # A reverse cumulative sum yields the suffix without prefix subtraction.
    offsets = np.repeat(s,lens.astype(np.int64))
    ends = np.repeat(s+lens.astype(np.int64),lens.astype(np.int64))
    prefix = np.vstack((np.zeros(k),loss.cumsum(axis=0)))
    suffix = np.vstack((loss[::-1].cumsum(axis=0)[::-1],np.zeros(k)))
    before = (prefix[1:]-prefix[offsets]).min(axis=1)
    after = (suffix[1:]-suffix[ends]).min(axis=1)
    both = before+after
    both[ends-1==np.arange(n)] = np.inf
    change = np.minimum.reduceat(both,s)
    oracle = np.minimum(best,change)
    t = lens.astype(np.int64)
    stay = -np.log1p(-SHARE)
    stable_bound = best+code+(t-1)*stay
    change_bound = change+code+(t-2)*stay+np.log(k/SHARE)
    ceiling = np.minimum(stable_bound,change_bound)
    slack = ceiling-real[:,2]
    check(error.max()<2.e-7 and np.all(real[:,1]<=best+code+2.e-7) and
          np.all(slack>=-2.e-7),"code bound")
    return real,dict(best=best.sum()/n,one=oracle.sum()/n,
                     marginal_error=error.max(),max_regret=(real[:,1]-best).max(),
                     min_slack=slack.min(),marginal=exact.sum()/n)
