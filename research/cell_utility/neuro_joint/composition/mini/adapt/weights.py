"""Two-source mixture estimators. The prefix-only estimator accepts no labels."""
from dataclasses import dataclass

import numpy as np

from ..horizon.predict import CLASSES,forecast,train
from ..source import END, INDEX, WORDS,check
from .wire import Local


def density(inputs):
    counts = np.full((5,64),.5)
    for x in inputs:
        counts[np.arange(5),x[-1]] += 1
    return counts/counts.sum(axis=1,keepdims=True)


def likelihood(table,inputs):
    if not inputs:
        return np.zeros(0)
    symbols = np.asarray([v[-1] for v in inputs])
    return table[np.arange(5),symbols].prod(axis=1)


def estimate(p):
    check(p.ndim==2 and p.shape[1]==2 and (p>0).all() and np.isfinite(p).all(),
          "invalid density")
    delta = p[:,0]-p[:,1]
    def derivative(w):
        return (delta/(w*p[:,0]+(1-w)*p[:,1])).sum()-2*(w-.5)
    if derivative(0)<=0:
        return 0.
    if derivative(1)>=0:
        return 1.
    if derivative(.5)==0:
        return .5
    a,b = 0.,1.
    for _ in range(56):
        w = (a+b)/2
        if derivative(w)>0:
            a = w
        else:
            b = w
    return (a+b)/2


def posterior(p,w):
    check(np.all((0<=w)&(w<=1)),"weight")
    a = p[:,0]*w
    return a/(a+(1-w)*p[:,1])


def blend(one,two,w):
    alpha = np.asarray(w)[...,None]
    return two+alpha*(one-two)


def empirical(y):
    return (np.bincount(y,minlength=CLASSES)+1/CLASSES)/(len(y)+1)


def position(y):
    result = np.ones(CLASSES)
    for i in range(3):
        values = WORDS[y]
        active = values[:,i-1]!=END if i else np.ones(len(y),dtype=bool)
        counts = np.bincount(values[active,i],minlength=9)+.5
        factor = counts[WORDS[:,i]]/counts.sum()
        result *= np.where(WORDS[:,i-1]==END,1.,factor) if i else factor
    check(abs(result.sum()-1)<1e-12,"invalid phase")
    return result


def conditional(tables,inputs):
    if not tables:
        return np.full((len(inputs),CLASSES),1/CLASSES)
    return forecast(tables,inputs,4,16).p


@dataclass(frozen=True)
class Donors:
    tables: tuple
    densities: tuple
    marginal: np.ndarray
    phase: np.ndarray

    @classmethod
    def fit(cls,sources):
        check(len(sources)==2,"two donors required")
        y = np.concatenate([s.paths for s in sources])
        return cls(tuple(train(s) for s in sources),tuple(density(s.inputs) for s in sources),
                   empirical(y),position(y))

    def likelihoods(self,inputs):
        return np.column_stack([likelihood(q,inputs) for q in self.densities])

    def read(self,inputs):
        a,b = (conditional(t,inputs) for t in self.tables)
        p = self.likelihoods(inputs)
        copy = np.array([INDEX[x[1]*3] for x in inputs])
        fixed = dict(equal=blend(a,b,.5),current=blend(a,b,posterior(p,.5)),
                     marginal=self.marginal,phase=self.phase,
                     copy=np.eye(CLASSES)[copy],uniform=np.full(CLASSES,1/CLASSES))
        return a,b,p,fixed


def quadratic(local,donor,y):
    delta = donor-local
    a = (delta*delta).sum()
    if a==0:
        return 0.
    b = (delta[np.arange(len(y)),y]-(delta*local).sum(axis=1)).sum()
    return float(np.clip(b/a,0.,1.))


def crossfit(sources,inputs,y):
    n = len(y)
    if n<2:
        return 4/(n+4),4/(n+4)
    a,b,p,_ = sources.read(inputs)
    local,prior = [],[]
    for i in range(n):
        subset = inputs[:i]+inputs[i+1:]
        other = np.delete(y,i)
        table = train(Local(subset,other))
        local.append(conditional(table,(inputs[i],))[0])
        prior.append(estimate(np.delete(p,i,axis=0)))
    donor = blend(a,b,posterior(p,np.asarray(prior)))
    local = np.stack(local)
    return quadratic(local,donor,y),quadratic(local,blend(a,b,.5),y)


@dataclass(frozen=True)
class Policy:
    count: int
    prior: float
    alpha: float
    control: float
    tables: tuple
    empirical: np.ndarray

    @classmethod
    def calibrate(cls,donors,inputs,y,prior):
        check(len(y)==len(inputs) and prior==estimate(donors.likelihoods(inputs)),"changed calibration")
        alpha,control = crossfit(donors,inputs,y)
        return cls(len(y),prior,alpha,control,train(Local(inputs,y)) if len(y) else (),empirical(y))

    def issue(self,inputs,source_rows):
        a,b,p,fixed = source_rows
        q = blend(a,b,posterior(p,self.prior))
        local = conditional(self.tables,inputs)
        out = dict(**fixed,unlabeled=q,prior_only=blend(a,b,self.prior),local=local,
                   local_marginal=self.empirical,half=blend(q,local,.5),
                   fixed=blend(q,local,4/(self.count+4)),labeled=blend(q,local,self.alpha),
                   equal_labeled=blend(fixed["equal"],local,self.control))
        for name,row in out.items():
            if row.ndim==1:
                out[name] = np.broadcast_to(row,a.shape)
        return out
