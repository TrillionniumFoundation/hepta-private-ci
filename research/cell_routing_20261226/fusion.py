"""Canonical catalog scoring, one shared causal state and exact adaptive transmission."""
from dataclasses import dataclass

import numpy as np

from edge_credit import permit
from method_data import NONE
from prefix import require

ARMS = ("closed","limited","vote","always")
N = 6
FULL = (1<<N)-1


def members(mask):
    require(type(mask) is int and 1<=mask<=FULL,"subset")
    return [j for j in range(N) if mask&(1<<j)]


@dataclass
class Calls:
    g: np.ndarray
    repeated: np.ndarray
    adjacent: np.ndarray
    txn: np.ndarray
    rounds: list
    streams: list


def schedule(group,depth,catalog,gate):
    g = group[gate]
    require(len(g)>0 and np.all(g[1:]>=g[:-1]),"ordered")
    same = np.r_[False,g[1:]==g[:-1]]
    ids = np.arange(len(g))
    turn = ids-np.maximum.accumulate(np.where(same,0,ids))
    at = depth[gate]
    near = same&(np.r_[False,at[1:]==at[:-1]+1])
    txn = np.array([v.transactional for v in catalog],np.int32)
    batches = [np.flatnonzero(turn==k) for k in range(int(turn.max())+1)]
    streams = [np.flatnonzero(same&(g%4==j)) for j in range(4)]
    return Calls(g,same,near,txn,batches,streams)


def plurality(z):
    k,n,m = z.shape
    votes = np.zeros((n,m),np.int16)
    for a in z:
        votes[np.arange(n),a.argmax(axis=1)] += 1
    return votes.argmax(axis=1)


def winner(scores,threshold):
    top = np.partition(scores,-2,axis=1)[:,-2:]
    gap = top[:,1]-top[:,0]
    return scores.argmax(axis=1),np.searchsorted(threshold,gap,side="right")


def grant(c,candidate,bins,mask):
    key = bins+4*c.txn[candidate]+8*c.adjacent
    use = np.zeros(len(candidate),bool)
    for ix in c.streams:
        response = permit(key[ix],mask)
        use[ix] = np.frombuffer(response[1:],np.uint8)
        require(np.all(np.cumsum(use[ix])*3<=np.arange(1,len(ix)+1)),"per-lane cap")
    return use


def transmit(scores,threshold,need_gap):
    """One byte mode per member and row. 16-bit prefixes or an uncompressed 64-bit escape."""
    k,n,m = scores.shape
    require(scores.dtype==np.int64 and 1<=k<=N and m>=2 and n>0 and
            max(abs(int(scores.min())),abs(int(scores.max())))<1<<55,"range")
    require(need_gap.shape==(n,) and need_gap.dtype==np.bool_,"request")
    cost = scores.max(axis=2,keepdims=True)-scores
    wide = cost.max(axis=2)>2**32-1
    short = ~wide
    # Exact entries for 64-bit members, otherwise interval [prefix<<16, prefix<<16+65535].
    lo = np.where(wide[:,:,None],cost,(cost>>16)<<16)
    low = lo.sum(axis=0)
    high = low+short.sum(axis=0)[:,None]*65535
    best = high.argmin(axis=1)
    row = np.arange(n)
    limit,base = high[row,best],low[row,best]
    high[row,best] = 1<<60
    low[row,best] = 1<<60
    min_gap = low.min(axis=1)-limit
    max_gap = high.min(axis=1)-base
    change = (np.searchsorted(threshold,min_gap,side="right")!=np.searchsorted(threshold,max_gap,side="right"))
    uncertain = (min_gap<=0)|(need_gap&change)
    request = uncertain[None,:]&short
    received = lo+(cost&65535)*request[:,:,None]
    action,bins = winner(-received.sum(axis=0),threshold)
    exact,band = winner(scores.sum(axis=0),threshold)
    require(np.array_equal(action,exact) and np.array_equal(bins[need_gap],band[need_gap]),"wire accuracy")
    resumed = int(request.sum())
    initial = k*n+(int(short.sum())*2+int(wide.sum())*8)*m
    return dict(events=n,member_rows=k*n,full64=8*k*n*m,tagged32=initial+int(short.sum())*2*m,
                first=initial,second=resumed*2*m,escapes=int(wide.sum()),
                refine_events=int(request.any(axis=0).sum()),control=resumed,
                rank_uncertain=int((min_gap<=0).sum()),extra_gap=int(((min_gap>0)&need_gap&change).sum()))


def recurrent(views,c,base,use,vote=False):
    a = base.copy()
    for batch in c.rounds:
        ix = batch[use[batch]]
        if not len(ix):
            continue
        prev = np.full(len(ix),NONE,int)
        has = c.repeated[ix]
        prev[has] = a[ix[has]-1]
        z = np.array([v.gather(ix,prev) for v in views])
        a[ix] = plurality(z) if vote else z.sum(axis=0).argmax(axis=1)
    return a


def simulate(views,c,threshold,mask,traffic=False):
    k = len(views)
    z = np.array([v.basic for v in views])
    cut = np.array(threshold,np.int64)*k
    closed,bins = winner(z.sum(axis=0),cut)
    use = grant(c,closed,bins,mask)
    out = {"closed":closed,"limited":recurrent(views,c,closed,use),
           "vote":recurrent(views,c,plurality(z),use,True),
           "always":recurrent(views,c,closed,np.ones(len(closed),bool))}
    costs = {}
    if traffic:
        costs["base"] = transmit(z,cut,c.repeated)
        ix = np.flatnonzero(use)
        previous = out["limited"][ix-1]
        v = np.array([p.gather(ix,previous) for p in views])
        costs["active"] = transmit(v,cut,np.zeros(len(ix),bool))
        costs["history"] = k*len(ix)
    return out,use,costs
