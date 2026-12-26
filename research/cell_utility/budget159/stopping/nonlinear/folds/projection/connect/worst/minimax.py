"""Optimize a convex mixture of per-position and worst-position squared residuals."""
import numpy as np


def require(b):
    if not b:
        raise ValueError("invalid trial order or bound")


def partition(group):
    require(len(group)>0 and group.ndim==1)
    starts = np.flatnonzero(np.r_[True,group[:-1]!=group[1:]])
    require(len(starts)==len(np.unique(group)))
    lengths = np.diff(np.r_[starts,len(group)])
    return starts,lengths,np.repeat(np.arange(len(starts)),lengths)


def extreme(loss,starts,ids):
    largest = np.maximum.reduceat(loss,starts)
    loc = np.full(len(starts),len(loss),dtype=int)
    hits = np.flatnonzero(loss==largest[ids])
    np.minimum.at(loc,ids[hits],hits)
    require((loc<len(loss)).all())
    return largest,loc


def optimize(x,y,group,rho,steps=24):
    require(0<rho<=1 and 0<steps and len(group)==len(x)==len(y))
    starts,lengths,ids = partition(group)
    row_count,trial_count = len(x),len(starts)
    factor = rho*row_count/trial_count
    q = 1./lengths[ids]
    record = []
    best,lower = np.inf,-np.inf
    chosen = 0
    for t in range(1,steps+1):
        require(np.max(abs(np.add.reduceat(q,starts)-1))<1.e-10 and q.min()>=0)
        weight = 1-rho+factor*q
        require(abs(weight.sum()-row_count)<1.e-7)
        u = x.T*weight
        normal = u@x+4*np.eye(x.shape[1])
        rhs = u@y
        w = np.linalg.solve(normal,rhs)
        residual = normal@w-rhs
        error = ((x@w-y)**2).sum(axis=1)
        fee = 4*np.sum(w*w)
        worst,where = extreme(error,starts,ids)
        upper = (1-rho)*error.sum()+factor*worst.sum()+fee
        fixed = weight@error+fee
        bound = fixed-(residual*residual).sum()/4
        lower = max(lower,bound)
        record.append(dict(upper=float(upper),lower=float(bound),
                    error=float(error.sum()),max_sum=float(worst.sum()),
                    violated=int((worst>=.5).sum()),regularizer=float(fee)))
        if t==1:
            mean = w
        if upper<best:
            best,chosen,parameter = upper,t,w
        require(lower<=best+1.e-7)
        step = 2/(t+2)
        q *= 1-step
        q[where] += step
    return mean,parameter,dict(curve=record,iteration=chosen,lower=float(lower),
                      upper=float(best),gap=float(best-lower),trials=trial_count,rows=row_count)
