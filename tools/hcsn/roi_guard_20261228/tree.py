"""Exact expected returns of every legal one-off root choice, then compact continuation."""
from dataclasses import dataclass

import numpy as np

from .model import need,select,update

U = 1<<58  # binary64 fees in [.05,.6] all have denominators dividing U


@dataclass
class Payoff:
    # Integer numerators on a common denominator across all root actions.
    success: np.ndarray
    fee: np.ndarray
    denominator: int

    def net(self,x2=2):
        need(type(x2) is int and x2>=0,"half-unit factor")
        return self.success*2-self.fee*x2


def cost_index(fees):
    need(fees.dtype==np.float64 and np.isfinite(fees).all() and
         (fees>=0).all() and (fees<=.6).all(),"fee support")
    raw = np.ldexp(fees,58)
    need((np.floor(raw)==raw).all(),"fee precision")
    return raw.astype(np.int64)


def draw(arr,actions):
    # Preserve integer cost fields.
    return np.column_stack([np.zeros(len(arr),arr.dtype),arr])[np.arange(len(actions)),actions]


def starts(allowed,horizon):
    need(type(horizon) is int and 1<=horizon<=8 and horizon<=allowed.shape[1],"horizon")
    ready = allowed[:,:allowed.shape[1]-horizon+1]
    legal = np.concatenate([np.ones_like(ready[:,:,:1]),ready],axis=2)
    return np.nonzero(legal)


def integrate(states,means,fees,allowed,horizon):
    """Branch on the chosen reward only. Time-varying environment schedules are fixed."""
    i,t,a = starts(allowed,horizon)
    slots = len(i)
    lookup = np.full((*allowed.shape[:2],5),-1,dtype=int)
    lookup[i,t,a] = np.arange(slots)
    suff = states[i,t]
    mass = np.ones(slots,dtype=np.int64)
    gain = np.zeros(slots,dtype=object)
    paid = np.zeros(slots,dtype=object)
    prices = cost_index(fees)
    chances = np.rint(means*100).astype(np.int64)
    need(np.array_equal(chances/100,means) and ((0<=chances)&(chances<=100)).all(),"cent rates")
    path_counts = []
    for k in range(horizon):
        n = 1<<k
        need((mass.reshape(slots,n).sum(axis=1)==100**k).all(),"branching mass")
        path_counts.append(int((mass!=0).sum()))
        worlds = np.repeat(i,n)
        ticks = np.repeat(t+k,n)
        if k:
            a = select(value,fees[worlds,ticks],allowed[worlds,ticks])
        probability = draw(chances[worlds,ticks],a)
        billing = draw(prices[worlds,ticks],a)
        # Before the current outcome, mass has denominator 100**k.
        expected_hits = (mass*probability).reshape(slots,n).sum(axis=1).astype(object)
        expected_fee = (mass.astype(object)*billing.astype(object)).reshape(slots,n).sum(axis=1)
        gain += expected_hits*U*(100**(horizon-k-1))
        paid += expected_fee*(100**(horizon-k))
        if k+1<horizon:
            mass = np.column_stack([mass*(100-probability),mass*probability]).ravel()
            suff,value = update(np.repeat(suff,2,axis=0), np.repeat(a,2), np.tile([0,1],len(a)))
    return lookup,Payoff(gain,paid,U*100**horizon),path_counts


def fixed_tape(states,outcomes,fees,allowed,horizon):
    # "horizon" limits start indices like integrate. Roll each selected start through tick 47.
    i,t,a = starts(allowed,horizon)
    end = allowed.shape[1]
    state = states[i,t]
    hit = np.zeros(len(i),np.int64)
    cost = np.zeros(len(i),dtype=object)
    prices = cost_index(fees)
    points = {}
    for k in range(end):
        active = t+k<end
        tick = np.minimum(t+k,end-1)
        if k:
            a = select(value,fees[i,tick],allowed[i,tick])
        reward = draw(outcomes[i,tick],a).astype(np.int64)
        hit += reward*active
        cost += draw(prices[i,tick],a).astype(object)*active
        state,value = update(state,a,reward)
        if k+1 in (1,horizon,end):
            points[k+1] = Payoff(hit.astype(object)*U,cost.copy(),U)
    return points
