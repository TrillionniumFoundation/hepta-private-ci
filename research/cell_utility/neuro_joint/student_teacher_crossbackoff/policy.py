"""Pure coarse layers, cost-sensitive nearest observations, and incomplete-state guards."""
import numpy as np

from .mapping import check

METHODS = ("current","backoff","role_pure","role_cost","nearest_pure","nearest_cost")
FIELDS = (*METHODS,*("cold_"+m for m in METHODS),*("mismatch_"+m for m in METHODS),
          "hard","delay","prior_hard","prior_delay","bare","bare_delay","prior_bare_delay",
          "exact","coarse_candidate","cold_exact","cold_coarse_candidate")


def roles(state):
    return np.array([state//144%2,state//48%3,state//8%6,state%2,state//2%2,state//4%2])


def labels(rows):
    levels = np.zeros(145,dtype=np.uint8)
    np.maximum.at(levels,rows[:,:6],1+rows[:,6,None])
    return levels


def longest(matrix, requests):
    hits = matrix[requests]
    return hits[np.arange(len(hits)),5-np.argmax(hits[:,::-1]>0,axis=1)]


def snapshot(seen, requests, states, inverse, small, exact):
    values = labels(seen)
    prior = longest(values,requests)
    has = prior>0
    check(np.array_equal(has,values[requests[:,0]]>0))
    raw = prior==1
    if small is None:
        # No additional state-mapping grant. Never read its values or emit a new decision.
        return np.tile(raw[:,None],(1,6)),has,np.zeros(len(has),bool)
    masked = np.asarray([small[int(k)] for k in seen[:,0]],dtype=np.int64)
    ok = seen[:,6]==0
    known = states[:,None]//8
    role = known//36 == masked[None,:]//36
    count = role.sum(axis=1)
    support = (role&ok).sum(axis=1)
    active = (count>0)&(count==support)
    role_yes = active.copy()
    role_fee = 4*support > count-support
    for size in (18,6,1):
        shared = known//size == masked[None,:]//size
        live = shared.any(axis=1)
        active[live] = ~(shared & ~ok).any(axis=1)[live]
    if exact is not None:
        source = np.array([exact[int(k)] for k in seen[:,0]])
        dist = (roles(source)[:,None,:] != roles(states)[:,:,None]).sum(axis=0)
        valid = np.where(role,dist,7)
        tied = role & (valid==valid.min(axis=1)[:,None])
        votes = (tied&ok).sum(axis=1)
        total = tied.sum(axis=1)
        near_yes = (total>0)&(total==votes)
        near_fee = 4*votes>total-votes
    else:
        near_yes = near_fee = np.zeros(len(states),dtype=bool)
    add = np.column_stack([np.zeros(len(states),bool),active,role_yes,role_fee,near_yes,near_fee])
    actions = np.where(has[:,None],raw[:,None],add[inverse])
    check(not np.any((~has) & raw))
    return actions,has,(~has) & (count>0)[inverse]


def guarded(known, requests, states, inverse, association, small, *, permission=False):
    # Internal 0,1,2,3 = empty / confirmed allow / veto / pending.
    # No unresolved labels enter this routine.
    if not permission:
        return np.full(len(requests),2,dtype=np.uint8),None
    unresolved = np.zeros(145,dtype=bool)
    if association is None:
        unresolved[1:] = True
    else:
        unresolved[association] = True
    base = labels(known)
    uncertain = np.where(unresolved & (base!=2),3,base)
    high = longest(uncertain,requests)
    old = np.where(high==3,2,high==1)
    if small is None:
        return old.copy(),old
    visible = np.array([small[int(k)] for k in known[:,0]],dtype=np.int64)
    missing = np.array([small[k] for k in small if unresolved[k]],dtype=np.int64)
    coarse = states[:,None]//8
    action = np.zeros(len(states),dtype=np.uint8)
    for scale in (36,18,6,1):
        hits = coarse//scale==visible[None,:]//scale
        veto = (hits & (known[:,6]==1)).any(axis=1)
        possible = (coarse//scale==missing[None,:]//scale).any(axis=1)
        action = np.where(veto,0,np.where(possible,2,np.where(hits.any(axis=1),1,action)))
    return np.where(high,old,action[inverse]),old
