"""Optimize the initial draft jointly with the feedback law, sharing all code projections."""
import numpy as np
from fusion import (EMPTY,ROOT,MODES,IDX,GRAPH,inc,check_distribution,posterior_service)


def other(v):
    """For each candidate c, best alternative excluding c, in linear time."""
    if v.shape[-1]==1:
        return np.full_like(v,np.inf)
    low = np.partition(v,1,axis=-1)[...,:2]
    return np.where(v==low[...,[0]],low[...,[1]],low[...,[0]])


def alternatives(v,token,locked):
    out = other(v)
    rows = np.flatnonzero(locked)
    if len(rows):
        for t in np.unique(token):
            codes = np.flatnonzero(token==t)
            ix = np.ix_(rows,np.arange(v.shape[1]),codes)
            out[ix] = other(v[ix])
    return out


def all_drafts(p,law,cost,token,locked,read_fee=0.,reset_fee=0.):
    """Return the minimum moment for every feasible initial code (prior to release).

    Batch of n rows, k candidate codes, s symbols. Shared projected moments
    require O(nsk) memory per tier, instead of O(nsk^2) across drafts.
    """
    p,law,token,locked = map(np.asarray,(p,law,token,locked))
    n,k = p.shape
    if (cost.shape!=(len(IDX),k,k) or law.ndim!=2 or law.shape[0]!=k
            or token.shape!=(k,) or locked.shape!=(n,) or min(read_fee,reset_fee)<0
            or not np.isfinite([read_fee,reset_fee]).all()
            or not np.isfinite(cost).all() or np.min(cost)<=0):
        raise ValueError("dimensions, cost or fees")
    check_distribution(p)
    check_distribution(law)
    weights = p[:,None,:]*law.T
    post = {x:weights @ cost[j].T for x,j in IDX.items() if sum(x)<=3}
    initial = {x:p @ cost[j].T for x,j in IDX.items() if sum(x)<=4}
    value = {}
    for state,edges in GRAPH.items():
        x,f = state
        q = initial[x].copy()
        for m,prob,y,z in edges:
            q = np.minimum(q,prob*value[y]+(1-prob)*value[z])
        value[state] = q
    # Reuse the same after-read layers for reviews at both allowed epochs.
    tail = {}
    for state,edges in GRAPH.items():
        depth = sum(map(sum,state))
        if not 1 <= depth <= 3:
            continue
        q = post[state[0]]
        if depth<3:
            for m,prob,y,z in edges:
                q = np.minimum(q,prob*tail[y]+(1-prob)*tail[z])
        tail[state] = q
    for state,edges in GRAPH.items():
        depth = sum(map(sum,state))
        if depth>2:
            continue
        q = value[state]
        if depth:
            base = post[EMPTY]
            fresh = base
            if depth == 1:
                for m,prob in enumerate(posterior_service(state)):
                    fresh = np.minimum(fresh,prob*post[inc(EMPTY,m)]+(1-prob)*base)
            rewrite = np.exp(2*reset_fee)*alternatives(fresh,token,locked)
            buy = np.exp(2*read_fee)*np.minimum(tail[state],rewrite).sum(1)
            q = np.minimum(q,buy)
        if depth<2:
            for m,prob,y,z in edges:
                q = np.minimum(q,prob*value[y]+(1-prob)*value[z])
        value[state] = q
    return value[ROOT]


def best_draft(p,law,cost,token,locked,read_fee=0.,reset_fee=0.):
    # Deterministic MAP tie break only within a roundoff tolerance.
    v = all_drafts(p,law,cost,token,locked,read_fee,reset_fee)
    code = v.argmin(1)
    start = p.argmax(1)
    i = np.arange(len(p))
    return np.where(v[i,start]<=v[i,code]+1e-12,start,code), v
