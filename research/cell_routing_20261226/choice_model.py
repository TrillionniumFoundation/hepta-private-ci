"""Pairwise ridge statistics and multinomial Newton reference. No evaluation panels."""
import numpy as np
from scipy.special import logsumexp

from method_data import WIDTH,WORDS,HISTORY,Q
from method_model import PENALTY,ridge
from prefix import require

MIX = (0,1/64,1/8,1/2,1)
ITERS = (1,2,4,8,12)
CHUNK = 512


def contrast(raw,y):
    n,m,d = raw.shape
    require(raw.dtype==np.uint16 and raw.max()<=Q and n==len(y) and
            np.all((0<=y)&(y<m)) and n*m*m*Q*Q<2**53,"range")
    d2 = np.zeros((d,d))
    for j in range(0,n,CHUNK):
        z = raw[j:j+CHUNK]
        a = z[np.arange(len(z)),y[j:j+len(z)]].astype(np.float64)
        a *= m
        a -= z.sum(axis=1,dtype=np.float64)
        d2 += a.T@a
    require(np.array_equal(d2,d2.T) and np.all(np.abs(d2)<2**53),"contrast")
    return d2.astype(np.int64)


def fit(g,b,extra,m,gamma,penalty,ablate=False):
    require(0<=gamma<=1 and penalty>0,"curvature")
    return ridge(g if not gamma else g+gamma*extra,b,m,penalty,"no_action" if ablate else "direct")[0]


def predictions(raw,w):
    values = np.empty(raw.shape[:2],float)
    for j in range(0,len(raw),CHUNK):
        f = raw[j:j+CHUNK].astype(float)/Q
        values[j:j+CHUNK] = (f.reshape(-1,len(w))@w).reshape(f.shape[:2])
    return values


def objective(scores,target,w,reg):
    return float(np.sum(logsumexp(scores,axis=1)-scores[np.arange(len(target)),target])+reg/2*(w@w))


def quantities(raw,y,w,reg):
    n,m,d = raw.shape
    scores = np.empty((n,m))
    grad = reg*w.copy()
    h = reg*np.eye(d)
    loss = reg/2*(w@w)
    for j in range(0,n,CHUNK):
        part = raw[j:j+CHUNK].astype(float)/Q
        flat = part.reshape(-1,d)
        s = (flat@w).reshape(len(part),m)
        ix = np.arange(len(part)),y[j:j+len(part)]
        z = logsumexp(s,axis=1)
        scores[j:j+CHUNK] = s
        p = np.exp(s-z[:,None])
        loss += (z-s[ix]).sum()
        weighted = flat*p.reshape(-1,1)
        mu = weighted.reshape(part.shape).sum(axis=1)
        grad += (mu-part[ix]).sum(axis=0)
        h += flat.T@weighted-mu.T@mu
    return scores,float(loss),grad,h


def certify(raw,y,w,reg):
    _,loss,r,_ = quantities(raw,y,w,reg)
    return bound(loss,r,reg)


def bound(loss,r,reg):
    gap = float((r@r)/(2*reg))
    return dict(objective=loss,grad_inf=float(np.abs(r).max()),gap=gap,
                relative=gap/(loss-gap) if loss>gap else None)


def newton(raw,y,first):
    n,m,d = raw.shape
    reg = n*PENALTY
    w = np.zeros(d)
    previous = None
    for j in range(max(ITERS)+1):
        s,val,g,h = quantities(raw,y,w,reg)
        report = dict(step=j,**bound(val,g,reg))
        if previous is not None:
            require(val<=previous+1e-7,"descent on replay")
        if j==max(ITERS) or report["grad_inf"]<=1e-7:
            yield w,report,True
            return
        direction = np.linalg.solve(h,-g)
        if j==0:
            report["origin_max_error"] = float(np.max(np.abs(direction-first)))
            require(np.allclose(direction,first,rtol=1e-8,atol=1e-8),"origin curvature")
        derivative = float(g@direction)
        require(derivative<0,"descent")
        delta = predictions(raw,direction)
        for k in range(40):
            a = 2.0**(-k)
            u = w+a*direction
            trial = objective(s+a*delta,y,u,reg)
            if trial<=val+1e-4*a*derivative+2e-10:
                break
        else:
            raise ValueError("backtracking")
        report.update(rate=a,backtracks=k,trial=trial)
        yield w,report,False
        previous = val
        w = u


def pair_loss(x,y,w,reg):
    scores = x@w
    obs = scores[np.arange(len(y)),y]
    return ((obs[:,None]-scores-1)**2).sum()/2+reg/2*(w@w)
