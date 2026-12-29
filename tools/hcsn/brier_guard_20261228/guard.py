"""A per-stream Brier envelope and the fixed three-coordinate Euclidean projection."""
import math
import numpy as np


def endpoints(pred,loss):
    if (pred.ndim!=1 or not len(pred) or pred.shape!=loss.shape or
            not ((pred>=0)&(pred<=1)).all() or not np.isfinite(loss).all() or
            (loss<0).any()):
        raise ValueError('forecast or prior loss')
    w = np.exp(-2.*(loss.astype(float)-loss.min()))
    w /= w.sum()
    costs = np.square(pred.astype(float)[None,:]-np.array([[0.],[1.]]))
    g = np.maximum(0.,-.5*np.log(np.exp(-2*costs)@w))
    if len(pred)==1 or pred.min()==pred.max():
        g = costs[:,0]
    low,high = 1-math.sqrt(g[1]),math.sqrt(g[0])
    if low-high>1.e-12:
        raise ArithmeticError('infeasible allowance')
    return g,max(0.,low),min(1.,max(low,high))


def install(x,theta,target):
    if (x.shape!=(3,) or theta.shape!=(3,) or x[2]!=1 or
            not np.isfinite(x).all() or not np.isfinite(theta).all() or not 0<=target<=1):
        raise ValueError('three parameters with a constant direction required')
    h = x.astype(float)
    u = theta.astype(float)
    delta = (target-u@h)/(h@h)*h
    return (u+delta).astype('<f4'),float(delta@delta)


def evaluate(pred,feature,raw,truth):
    n,k = pred.shape
    if (n<1 or feature.shape!=(n,3) or raw.shape!=(n,3) or truth.shape!=(n,)
            or not np.isin(truth,[0,1]).all()):
        raise ValueError('shape or observation')
    loss = np.zeros(k)
    limit = .5*math.log(k)
    risk = rounding = peak_gap = 0.
    trace = []
    weights = np.empty_like(raw,dtype='<f4')
    for i in range(n):
        pi = pred[i]
        g,lo,hi = endpoints(pi,loss)
        current = float(raw[i].astype(float)@feature[i].astype(float))
        # The preferred value is the unrounded three-parameter proposal.
        q = min(hi,max(lo,current))
        alternative = .5*(1+g[0]-g[1])
        midpoint = .5*(lo+hi)
        if not lo-2.e-12<=alternative<=hi+2.e-12:
            raise ArithmeticError('substitution inequality')
        weights[i],cost = install(feature[i],raw[i],q)
        issued = float(np.clip(np.sum(weights[i]*feature[i],dtype='<f4'),0.,1.))
        excess = float(max(0.,issued**2-g[0],(1-issued)**2-g[1]))
        trace.append((issued,alternative,midpoint,lo,hi,excess,cost,float(q!=current),current,q))
        # Feedback is read only after all forecasts at this index have been written.
        outcome = int(truth[i])
        loss += (pi-outcome)**2
        risk += (issued-outcome)**2
        rounding += excess
        gap = risk-float(loss.min())
        peak_gap = max(gap,peak_gap)
        if gap>limit+rounding+1.e-10:
            raise ArithmeticError('regret check')
    return weights,np.asarray(trace),dict(allowance=limit,max_prefix_gap=peak_gap,
                           terminal_gap=risk-float(loss.min()),rounding=rounding)
