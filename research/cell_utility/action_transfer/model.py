"""All models consume the same flat inputs. Weights are never written to the project."""
from time import perf_counter_ns
import numpy as np
from .archive import need
from .events import D

WIDTH = 64
SEEDS = (41,83,127)


def clock(fn,*args):
    t = perf_counter_ns()
    a = fn(*args)
    return a,perf_counter_ns()-t


def gram(x,y,group,keys):
    # Exact sums for the integral first stage. The tanh stage uses double precision.
    n = x.shape[1]
    g = np.zeros((n,n))
    c = np.zeros((n,y.shape[1]))
    messages = 0
    for p in keys:
        z = x[group==p].astype(np.float64)
        g += z.T@z
        c += z.T@y[group==p]
        messages += n*(n+y.shape[1])*8
    return g,c,messages


def readout(g,c):
    p = 8*np.eye(len(g))
    p[-1,-1] = 0
    return np.linalg.solve(g+p,c)


def design(x,b,skip):
    h = np.tanh(x@b)
    return np.column_stack((h,x if skip else x[:, -1:]))


def direct(x,y,group,keys,seed,method):
    target = np.eye(int(y.max())+1)[y]
    rng = np.random.default_rng(seed)
    cost = 0
    if method=="random":
        b = rng.standard_normal((x.shape[1],WIDTH))/8
    else:
        g,c,size = gram(x,target,group,keys)
        cost += size
        a = readout(g,c)
        if method=="linear":
            return (a,),cost
        b = a@(2*rng.choice([-1,1],size=(target.shape[1],WIDTH)))
    h = design(x,b,method!="only")
    g,c,size = gram(h,target,group,keys)
    return (b,readout(g,c)),cost+size


def base(x,y,context):
    n = int(y.max())+1
    h = np.bincount(y,minlength=n)
    weights = np.zeros((x.shape[1],n))
    if context:
        cnt = x[:,D:D+n+2].astype(np.float64).T@np.eye(n)[y]
        cnt[cnt.sum(axis=1)==0] = h
        weights[D:D+n+2] = cnt
    else:
        weights[-1] = h
    return (weights,)


def gradients(x,target,b,w,skip):
    h = np.tanh(x@b)
    z = np.column_stack((h,x if skip else x[:,-1:]))
    s = z@w
    exp = np.exp(s-s.max(axis=1,keepdims=True))
    u = exp/exp.sum(axis=1,keepdims=True)
    u[np.arange(len(x)),target] -= 1
    u /= len(x)
    return x.T@((u@w[:WIDTH].T)*(1-h*h)),z.T@u


def adam(x,y,seed,skip):
    # A first-epoch checkpoint is included in the full training cost.
    start = perf_counter_ns()
    rng = np.random.default_rng(seed)
    k = int(y.max())+1
    b = (rng.standard_normal((x.shape[1],WIDTH))/8).astype(np.float32)
    w = np.zeros((WIDTH+(x.shape[1] if skip else 1),k),np.float32)
    w[:WIDTH] = (rng.standard_normal((WIDTH,k))/8).astype(np.float32)
    w[-1] = 0
    state = [(v,np.zeros_like(v),np.zeros_like(v)) for v in (b,w)]
    t = 0
    trace = {}
    for epoch in range(1,9):
        order = rng.permutation(len(y))
        for i in range(0,len(y),256):
            j = order[i:i+256]
            grads = gradients(x[j],y[j],b,w,skip)
            t += 1
            for (param,m,v),a in zip(state,grads,strict=True):
                m *= .9
                m += .1*a
                v *= .999
                v += .001*a*a
                param -= .003*(m/(1-.9**t))/(np.sqrt(v/(1-.999**t))+1e-8)
        if epoch in (1,8):
            trace[epoch] = ((b.copy(),w.copy()),perf_counter_ns()-start,t)
    return trace


def predict(x,model):
    if len(model)==1:
        logits = x@model[0]
    else:
        b,w = model
        logits = design(x,b,len(w)>WIDTH+1)@w
    need(np.isfinite(logits).all(),"nonfinite")
    return logits.argmax(axis=1)
