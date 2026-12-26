"""Scalar binary squared loss and task-level feedback."""
from math import log

import numpy as np

from ..model import check


NAMES = ("left","right","pooled")
K = len(NAMES)
RATES = {"substitution":2.,"linear":.5}
TOL = 1e-10


def log_loss(loss,w,rate):
    return -np.log(np.exp(-rate*loss)@w)/rate


def forecast(x,w,kind):
    rate = RATES[kind]
    g0 = log_loss(x*x,w,rate)
    g1 = log_loss((1.-x)**2,w,rate)
    p = (1.+g0-g1)*.5 if kind=="substitution" else x@w
    p = np.clip(p,0.,1.)
    gap = float(np.maximum(p*p-g0,(1.-p)**2-g1).max())
    check(gap<TOL,"binary dominance")
    return p,gap


class Router:
    """Expose forecasts from the previous task's state until complete feedback."""
    def __init__(self,kind):
        self.kind = kind
        self.rate = RATES[kind]
        self.total = np.zeros(K)
        self.weights = np.full(K,1./K)
        self.cumulative = self.mix_total = 0.
        self.tasks = 0
        self.pending = None
        self.gaps = {k:-np.inf for k in ("binary","task","prefix","potential")}

    def predict(self,x):
        check(self.pending is None and x.ndim==2 and x.shape[1]==K and len(x)>0,"unresolved task")
        check(np.all((x>=0.)&(x<=1.)),"probabilities")
        x = np.array(x,dtype=np.float64,copy=True)
        p,gap = forecast(x,self.weights,self.kind)
        self.pending = x,p.copy(),gap
        return p

    def feedback(self,y):
        check(self.pending is not None,"missing task")
        x,p,gap = self.pending
        check(y.shape==p.shape and np.isin(y,(0.,1.)).all(),"incomplete task")
        losses = ((x-y[:,None])**2).mean(axis=0)
        realized = float(((p-y)**2).mean())
        mixture = float(log_loss(losses,self.weights,self.rate))
        total = self.total+losses
        cum = self.cumulative+realized
        potential = self.mix_total+mixture
        z = np.exp(-self.rate*(total-total.min()))
        bound = log(K)/self.rate
        phi = float(total.min()-log(z.mean())/self.rate)
        checks = dict(binary=gap,task=realized-mixture,prefix=float(cum-total.min()-bound),
                      potential=abs(phi-potential))
        check(max(checks.values())<TOL,"aggregation bound")
        self.gaps = {k:max(v,checks[k]) for k,v in self.gaps.items()}
        self.total,self.weights = total,z/z.sum()
        self.cumulative,self.mix_total = cum,potential
        self.tasks += 1
        self.pending = None


def counterexample():
    x = np.array([0.,.5])
    y,w = 1.,np.array([.5,.5])
    g = float(log_loss((x-y)**2,w,2.))
    loss = float((x@w-y)**2)
    check(loss>g,"linear counterexample")
    return dict(predictions=x.tolist(),label=y,mix_loss=g,arithmetic_loss=loss)
