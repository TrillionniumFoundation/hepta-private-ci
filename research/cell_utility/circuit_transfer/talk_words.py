"""Sparse-input comparison for the first public dialogue boundary."""
from statistics import median
from time import process_time_ns

import numpy as np
import scipy.linalg as la
import scipy.sparse as sparse

from talk_compact import assess, choices, encode, init, softmax
from talk_data import need


def system(x,y):
    active = np.unique(y)
    idx = encode(active,y)
    target = sparse.csr_matrix((np.ones(len(y)),(np.arange(len(y)),idx)),
                               shape=(len(y),len(active)))
    return (x.T@x).toarray(),(x.T@target).toarray(),active


def spd(a,b):
    return la.cho_solve(la.cho_factor(a,lower=True,check_finite=True),b)


def joint(g,b,penalty):
    a = g.copy()
    a.flat[::len(a)+1] += penalty
    a[-1,-1] -= penalty
    return spd(a,b)


def segments(n,width=128):
    # Final seven columns are length buckets. Last coordinate is a constant.
    return [slice(i,min(i+width,n-8)) for i in range(0,n-8,width)]+[slice(n-8,n-1)]


def blocks(g,b,penalty,width=128):
    n = len(g)
    count = g[-1,-1]
    mean = g[:-1,-1]/count
    q = b[-1]/count
    weight = np.zeros_like(b)
    kept = 0
    for part in segments(n,width):
        center = mean[part]
        a = g[part,part]-count*np.outer(center,center)
        rhs = b[part]-count*np.outer(center,q)
        a.flat[::len(a)+1] += penalty
        weight[part] = spd(a,rhs)
        kept += len(a)*(len(a)+1)//2
    weight[-1] = q-mean@weight[:-1]
    total = (n-1)*n//2
    return weight,dict(total=total,kept=kept,discarded=total-kept)


def residual(g,b,penalty,w):
    err = g@w-b
    err[:-1] += penalty*w[:-1]
    return float(la.norm(err)/la.norm(b))


def train(x,y,seed):
    rng = np.random.default_rng(seed)
    active = np.unique(y)
    labels = encode(active,y)
    params = [init(rng,x.shape[1]-1,48),init(rng,48,len(active))]
    m,v = [[np.zeros_like(p) for p in params] for _ in range(2)]
    step = 0
    for _ in range(8):
        order = rng.permutation(len(y))
        for i in range(0,len(y),256):
            idx = order[i:i+256]
            batch = x[idx]
            hidden = np.tanh(batch@params[0])
            act = np.column_stack((hidden,np.ones(len(idx))))
            err = softmax(act@params[1])
            err[np.arange(len(idx)),labels[idx]] -= 1
            err /= len(idx)
            grads = [batch.T@((err@params[1][:-1].T)*(1-hidden**2)),act.T@err]
            step += 1
            for p,a,b,g in zip(params,m,v,grads,strict=True):
                a *= .9
                a += .1*g
                b *= .999
                b += .001*g*g
                p -= .003*(a/(1-.9**step))/(np.sqrt(b/(1-.999**step))+1e-8)
    return active,params


def answer(z,params,active):
    if isinstance(params,list):
        w,r = params
        h = np.column_stack((np.tanh(z@w),np.ones(z.shape[0])))
        return choices(softmax(h@r),active)
    return choices(z@params,active)


def run(x,z,y,truth,kind,par):
    start = process_time_ns()
    extra = {}
    if kind == "bp":
        active,params = train(x,y,par)
    else:
        g,b,active = system(x,y)
        if kind=="direct":
            params = joint(g,b,par)
        else:
            need(kind=="block")
            params,extra = blocks(g,b,par)
    fitted = process_time_ns()
    output = answer(z,params,active)
    end = process_time_ns()
    if kind!="bp":
        extra["residual"] = residual(g,b,par,params)
    return dict(**assess(output,truth),**extra),[fitted-start,end-fitted]


def bp_summary(rows):
    return {k:median(r[k] for r in rows) for k in ("exact","cover")}


def choose(rows):
    def quality(key):
        width,unit,penalty = map(int,key.split("_"))
        r = rows[key]
        return (r["exact"],r["cover"],-width,-unit,penalty)
    return max(rows,key=quality)
