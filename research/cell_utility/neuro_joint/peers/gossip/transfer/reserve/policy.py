"""Worst-case prepayment for bounded, delayed binary forecasts."""
import numpy as np

from ..selector import check


BUDGET = .015
EPS = 1e-12
ARMS = ("paced","greedy","per_start","uniform","blind_paced","alternating","pool","blind")
BOUNDED = [i for i,k in enumerate(ARMS) if k not in ("pool","blind","per_start")]


def radius(cap):
    check(np.isfinite(cap).all() and np.all(cap>=0),"negative cap")
    return 2*cap/(np.sqrt(1+4*cap)+1)


def worst_interval(series):
    """Best nonnegative contiguous sum, independently for each trailing index."""
    carry = np.zeros(series.shape[1:])
    peak = carry.copy()
    for item in series:
        carry = np.maximum(0.,carry+item)
        peak = np.maximum(peak,carry)
    return peak


def room(book):
    if not book:
        return BUDGET
    old = np.stack(book[::-1])
    suffix = np.maximum(0.,np.cumsum(old,axis=0).max(axis=0))
    check((suffix[:,BOUNDED]<=BUDGET+EPS).all(), "reservation breach")
    return np.maximum(0.,BUDGET-suffix)


def distribution(x,y):
    x,y = np.asarray(x),np.asarray(y)
    check(x.ndim==1 and x.shape==y.shape and len(x)>0 and
          np.all((x==0)|(x==1)) and np.all((y==0)|(y==1)),"invalid action")
    # Fractions over visible actions. Within a task the forecast depends on
    # the previous role only. Never use these weights at decision time.
    return np.bincount((2*x+y).astype(int),minlength=4).reshape(2,2)/len(x)


def excess(d,weights):
    return (d*d)@weights.sum(axis=1)+d@(weights[:,0]-weights[:,1])


def score(d,x,y):
    w = distribution(x,y)
    freq = w.sum(axis=1)
    positive,negative = d>EPS,d< -EPS
    hit = positive@w[:,1]+negative@w[:,0]
    fractional = hit-.5*((positive|negative)@freq)
    return np.stack((excess(d,w),hit,fractional,np.abs(d)@freq,
                     (np.abs(d)>=.01)@freq),axis=-1)


class Reserve:
    def __init__(self):
        self.book = []
        self.pending = {}

    def issue(self,priors,eligible):
        check(priors.shape==(2,2) and np.isfinite(priors).all() and
              ((0<=priors)&(priors<=1)).all() and priors[1,0]==priors[1,1],
              "invalid priors")
        check(eligible.ndim==1 and eligible.dtype==bool,"invalid receiver set")
        n = len(eligible)
        check(not self.book or n==len(self.book[0]),"roster change")
        pool,blind = priors-.5
        proposed = np.stack((pool,pool,pool,pool,blind,np.array([.25,-.25]),pool,blind))
        proposed = proposed[None,:,:]*eligible[:,None,None]
        cap = np.broadcast_to(room(self.book),(n,len(ARMS))).copy()
        cap[:,[0,4,5]] /= 8
        cap[:,2] = .001
        cap[:,3] = np.minimum(cap[:,3],BUDGET/93)
        cap[:,6:] = .75
        scale = np.max(np.abs(proposed),axis=2)
        maximum = np.minimum(radius(cap),scale)
        factor = np.divide(maximum,scale,out=np.zeros_like(scale),where=scale>0)
        d = proposed*factor[...,None]
        reserve = maximum*(1+maximum)
        check(np.all(reserve<=cap+EPS),"overspent")
        self.pending[len(self.book)] = d.copy()
        self.book.append(reserve)
        return d

    def settle(self,index,x,y):
        check(index in self.pending,"unknown or stale receipt")
        accepted = excess(self.pending[index],distribution(x,y))
        check((accepted<=self.book[index]+EPS).all(),"excess larger than provision")
        self.book[index] = accepted
        del self.pending[index]

    def audit(self, realized):
        book = np.stack(self.book)
        check(book.shape==realized.shape and np.all(realized<=book+EPS),
              "inconsistent book")
        for k in set(range(len(book)))-self.pending.keys():
            check(np.allclose(realized[k],book[k],rtol=0,atol=EPS),"incorrect settlement")
        check(np.all(worst_interval(book)[:,BOUNDED]<=BUDGET+EPS), "interval overspent")
        check(np.all(realized[:,:,2]<=.001+EPS),"local cap")
        return worst_interval(realized)
