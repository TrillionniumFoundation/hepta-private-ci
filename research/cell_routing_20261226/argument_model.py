"""Shared 64-bit field representation, exact contrast statistics, linear and nonlinear baselines."""
import numpy as np

from argument_fields import WIDTH
from method_model import CLIP,forward,PENALTY,RIDGES,EPOCHS
from prefix import require

SEED = 52847
ARMS = ("direct","softmax","bp","default")


def expand(lengths):
    bounds = np.r_[0,np.cumsum(lengths,dtype=np.int64)]
    return bounds[:-1],np.repeat(np.arange(len(lengths)),lengths)


def minibatch(d,ix):
    n = d.bound[ix+1]-d.bound[ix]
    start,seg = expand(n)
    base = d.bound[ix]
    index = np.arange(len(seg))+(base-start)[seg]
    require(np.all(d.target[ix]>=base),"covered fields only")
    return d.x[index].astype(float),start,seg,start+d.target[ix]-base


def eligible(d):
    return np.flatnonzero((d.target>=0)&(np.diff(d.bound)>1))


def sufficient(d,ix):
    g = np.zeros((WIDTH,WIDTH))
    b = np.zeros(WIDTH)
    n = 0
    for i in range(0,len(ix),2048):
        x,start,seg,y = minibatch(d,ix[i:i+2048])
        z = x[y][seg]-x
        g += z.T@z
        b += z.sum(axis=0)
        n += len(x)-len(y)
    require(n<2**53 and np.array_equal(g,g.T) and np.max(np.abs(g))<=n,"statistics")
    return g.astype(np.int64),b.astype(np.int64),n


def direct(g,b,ridge):
    return [np.linalg.solve(g+ridge*np.eye(WIDTH),b)]


def loss(x,start,seg,y,p):
    f,h = forward(x,p)
    shifted = f-np.maximum.reduceat(f,start)[seg]
    e = np.exp(shifted)
    total = np.add.reduceat(e,start)
    objective = np.mean(np.log(total)-shifted[y])
    r = e/total[seg]
    r[y] -= 1
    r /= len(y)
    grad = [x.T@r]
    if h is not None:
        grad.extend((x.T@((1-h*h)*(r[:,None]*p[2])),h.T@r))
    for a,k in zip(p,grad,strict=True):
        objective += 0.5*PENALTY*np.sum(a*a)
        k += PENALTY*a
    return objective,grad


def steps(d,ix,name):
    rng = np.random.default_rng(SEED)
    p = [np.zeros(WIDTH)]
    if name=="bp":
        p += [np.random.default_rng(SEED+1).normal(0,0.15,(WIDTH,16)),np.zeros(16)]
    else:
        require(name=="softmax","model family")
    state = [(np.zeros_like(a),np.zeros_like(a)) for a in p]
    t = 0
    for epoch in range(1,max(EPOCHS)+1):
        ids = rng.permutation(ix)
        eta = (0.005 if name=="bp" else 0.035)/(1+0.1*(epoch-1))
        for i in range(0,len(ids),512):
            t += 1
            _,grad = loss(*minibatch(d,ids[i:i+512]),p)
            for (m,v),a,g in zip(state,p,grad,strict=True):
                m *= 0.9
                v *= 0.999
                m += 0.1*g
                v += 0.001*g*g
                a -= eta*(m/(1-0.9**t))/(np.sqrt(v/(1-0.999**t))+1e-8)
        if epoch in EPOCHS:
            yield epoch,p


def score(d,p):
    raw = np.empty(len(d.x),np.int64)
    for i in range(0,len(raw),8192):
        f,_ = forward(d.x[i:i+8192].astype(float),p)
        require(np.all(np.isfinite(f)) and np.max(np.abs(f))<1e6,"score")
        raw[i:i+len(f)] = np.rint(f*CLIP).astype(np.int64)
    return raw


def pick(raw,bound):
    start = bound[:-1]
    top = np.maximum.reduceat(raw,start)
    ties = raw==np.repeat(top,np.diff(bound))
    chosen = np.minimum.reduceat(np.where(ties,np.arange(len(raw)),len(raw)),start)
    return chosen,int((np.add.reduceat(ties.astype(int),start)>1).sum())


def all_true(ok,bound):
    n = np.r_[0,np.cumsum(~ok)]
    return n[bound[1:]]==n[bound[:-1]]


def decode(d,p):
    if not p:
        return d.default.astype(np.int64),0
    return pick(score(d,p),d.bound)


def assess(d,p):
    a,ties = decode(d,p)
    same = a==d.target
    exact = all_true(same,d.field_end)&(d.extra==0)
    return dict(objects=int(exact.sum()),correct=int(same.sum()),ties=ties)


def fit_order(d,key):
    if key=="default":
        yield 0,[]
        return
    ix = eligible(d)
    if key=="direct":
        g,b,_ = sufficient(d,ix)
        for r in RIDGES:
            yield r,direct(g,b,r)
    else:
        yield from steps(d,ix,key)
