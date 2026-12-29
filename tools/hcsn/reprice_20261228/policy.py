"""Causal fee-sensitive head program. No random draws or hidden world parameters."""
import numpy as np
from .environment import need,T
from ..generation_20261228.actor import Small

HAZARD = 1/16


class Changes:
    """Mixture over time since last latent Bernoulli reset. Missing is uninformative."""
    def __init__(self,n):
        self.mass = np.zeros((n,4,T+1))
        self.mass[...,0] = 1.
        self.y = np.zeros_like(self.mass)
        self.n = np.zeros_like(self.mass)

    def predict(self,obs,lag):
        seen = np.abs(obs)[...,None]
        yes = (obs>0)[...,None]
        estimate = (1+self.y)/(2+self.n)
        likelihood = np.where(seen,np.where(yes,estimate,1-estimate),1.)
        updated = self.mass*likelihood
        updated /= updated.sum(axis=-1,keepdims=True)
        # Advance to the next unobserved source time. At most T frames per session.
        self.mass[...,1:] = (1-HAZARD)*updated[...,:-1]
        self.mass[...,0] = HAZARD
        self.y[...,1:] = self.y[...,:-1]+yes
        self.n[...,1:] = self.n[...,:-1]+seen
        need(np.max(abs(self.mass.sum(axis=-1)-1.))<1.e-11,"posterior mass")
        base = (self.mass*((1+self.y)/(2+self.n))).sum(axis=-1)
        return .5+(base-.5)*(1-HAZARD)**lag


def deltas(prob,fee,discount):
    need(prob.shape==fee.shape==discount.shape and np.min(prob)>=0 and np.max(prob)<=1
         and np.min(fee)>=0 and np.max(fee)<=1 and np.min(discount)>0 and
         np.max(discount)<=1,"visible features")
    a = np.maximum(0.,discount-fee)/4
    # Reroute the original PRED coefficient. Preserve the physical permission penalty and cost.
    bias = np.rint((.5*(a-1)+(discount-a)*prob)*2**24)/2**24
    return np.stack([a-1,bias],axis=-1).astype("<f4")


def valuation(forecast,belief,fee,discount):
    h = .25*np.maximum(0.,discount-fee)
    return h*forecast+(discount-h)*belief-fee


class Compact:
    def __init__(self,kind,n):
        self.kind = kind
        self.filter = Changes(n)
        self.model = Small(n,kind if kind in ("ema","beta") else "compact",None)

    def step(self,frame):
        obs,fee,eligible,lag,discount = frame
        p,_ = self.model.score(obs,np.zeros_like(fee),eligible)
        if self.kind in ("child","change","fixed_share"):
            q = self.filter.predict(obs,lag)
            if self.kind=="change":
                return discount*q-fee
            if self.kind=="fixed_share":
                return discount*(.25*p+.75*q)-fee
            return valuation(p,q,fee,discount)
        if self.kind=="compact":
            return p-fee
        need(self.kind in ("ema","beta","priced"),"bad control")
        return discount*p-fee
