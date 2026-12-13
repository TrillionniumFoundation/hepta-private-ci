"""Blind planner. No access to case names, target class, validation or holdout outcomes."""
import math
import numpy as np
from scipy.special import ndtr

def weak_outlier(values):
    mid=np.median(values)
    scale=1.4826*np.median(abs(values-mid))
    row=int(np.argmin(values))
    return row if values[row]<mid-3.5*max(1e-10,scale) else -1

def gaussian_proxy(a,b,w,d):
    # Exact E[logit] for a standard Gaussian input, used as a weight-only control.
    std=np.maximum(np.linalg.norm(a,axis=1),1e-15)
    z=b/std
    mean=b*ndtr(z)+std*np.exp(-.5*z*z)/np.sqrt(2*np.pi)
    return w@mean+d

def labels(z,y):
    pred=z.argmax(1)
    cm=np.bincount(10*y+pred,minlength=100).reshape(10,10)
    tp=np.diag(cm)
    counts=cm.sum(1)
    assert (counts==counts[0]).all()
    out=counts-tp
    inc=cm.sum(0)-tp
    recall=tp/counts
    low=int(recall.argmin())
    # Directional sign-imbalance statistic. Symmetry is a diagnostic assumption.
    tails=[]
    for a,b in zip(out,inc):
        n=int(a+b)
        tails.append(sum(math.comb(n,j) for j in range(int(a),n+1))/(2**n))
    c=int(np.argmin(tails))
    least=int(np.argmin(cm.sum(0)))
    choices=dict(always_recall=low,
                 half_recall=low if recall[low]<.5 else -1,
                 direction=c if tails[c]<=.05/10 else -1,
                 low_output=least if cm.sum(0)[least]<=counts[0]/4 else -1)
    return choices,dict(weak_row=low,weak_recall=float(recall[low]),
                        deficit_row=c,false_negative=int(out[c]),false_positive=int(inc[c]),
                        tail=float(tails[c]),min_output_count=int(cm.sum(0)[least]))

def diagnose(model,h,y,random_row):
    a,b,w,d=model
    raw_norm=np.linalg.norm(w,axis=1)
    proxy=gaussian_proxy(a,b,w,d)
    z=h@w.T+d
    choices,obs=labels(z,y)
    choices.update(random=int(random_row),weight_always=int(raw_norm.argmin()),
                   weight_mad=weak_outlier(raw_norm),prior_mad=weak_outlier(proxy))
    return choices,obs

def proposals(h,y,w,b,row,normalize):
    # Conditional on row only, no defect flag or class of origin.
    if row<0:
        return
    scale=np.sqrt(np.mean(h*h,axis=0)) if normalize else np.ones(h.shape[1])
    scale=np.where(scale>0,scale,1.)
    z=h@w.T+b
    keep=y==row
    positive=z[keep,row]
    competitor=np.delete(z[keep],row,axis=1).max(1)
    r=np.maximum(0.,3.+competitor-positive)
    x=h[keep]/scale
    other=h[~keep]/scale
    rhs=x.T@r/len(x)
    g=x.T@x/len(x)
    f=other.T@other/len(other)
    for k in (.25,1.,4.,16.):
        gram=g+k*f
        eta=max(1e-9,.01*np.trace(gram)/len(gram))
        u=np.linalg.solve(gram+eta*np.eye(len(gram)),rhs)/scale
        for amp in (.5,1.):
            yield f'k{k}_a{amp}',u*amp
