"""Output-space majorization on immutable representations. No hidden derivatives."""
from time import perf_counter_ns
import numpy as np
from scipy.linalg import cho_solve,cho_factor
from .archive import need
from .model import readout

PINS = {0,1,4,16,64}


def eval_rows(logit,y):
    z = logit-logit.max(axis=1,keepdims=True)
    e = np.exp(z)
    total = e.sum(axis=1,keepdims=True)
    ce = float((np.log(total.ravel())-z[np.arange(len(y)),y]).sum())
    e /= total
    e[np.arange(len(y)),y] -= 1
    return ce,e


def gradient(sources,w):
    # Exact objective is a sum, so the regularizer appears only once.
    res = w.copy()
    res[-1] = 0
    loss = .5*np.sum(w[:-1]**2)
    for x,y in sources:
        ce,e = eval_rows(x@w,y)
        loss += ce
        res += x.T@e
    return float(loss),res


def solve(x,y,groups,steps=64):
    start = perf_counter_ns()
    ids = np.unique(groups)
    k = int(y.max())+1
    p = x.shape[1]
    gram = np.zeros((p,p))
    c = np.zeros((p,k))
    sources = []
    need(np.all(x[:,-1]==1),"constant must be the last column")
    for key in ids:
        take = groups==key
        a = x[take].astype(np.float64)
        b = y[take]
        gram += a.T@a
        c += a.T@np.eye(k)[b]
        sources.append((a,b))
    reg = np.eye(p)
    reg[-1,-1] = 0
    metric = .5*gram+reg
    chol = cho_factor(metric)
    w = readout(gram,c)
    models,times,losses,gains = {},{},[],[]
    for j in range(steps+1):
        if j in PINS or j==steps:
            models[j] = w.copy()
        times[j] = perf_counter_ns()-start
        loss,g = gradient(sources,w)
        need(np.isfinite(loss),"finite")
        if j:
            need(losses[-1]-loss>=gains[-1]-1e-7,"descent bound")
        losses.append(loss)
        if j==steps:
            break
        delta = cho_solve(chol,g)
        gains.append(float(.5*(g*delta).sum()))
        w -= delta
    return models,dict(loss=losses,lower_bound=gains,rows=len(y),sources=ids.tolist(),
                       gram_extrema=[float(gram.min()),float(gram.max())],
                       first_bytes=len(ids)*8*(p*(p+1)//2+p*k),
                       step_bytes=len(ids)*8*p*k,passes=steps+1),times
