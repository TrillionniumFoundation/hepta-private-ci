"""Exact, finite variable-length assignment under parallel sender and payload pool quotas."""
from itertools import product
NS=10**9

def solve(lengths,masks,senders,pools,owners,fee):
    n=len(senders)
    if not (n==len(owners) and len(lengths)==len(masks) and lengths and
            all(isinstance(v,int) and v>0 for v in lengths) and
            all(0<m<(1<<n) for m in masks) and fee>=0):
        raise ValueError('finite nonempty instance required')
    options=[[j for j in range(n) if m>>j & 1] for m in masks]
    def finish(resource,b):
        rate,delay=resource
        return delay+(b*NS+rate-1)//rate
    def loads(row):
        lane=[0]*n
        group=[0]*len(pools)
        for b,j in zip(lengths,row):
            lane[j]+=b
            group[owners[j]]+=b
        return lane,group
    def slack(lane,t):
        return min((t-d)*r//NS-qty for qty,(r,d) in zip(lane,senders) if qty)
    def evaluation(row):
        lane,group=loads(row)
        pooltime=max(finish(cfg,b) for cfg,b in zip(pools,group) if b)
        own=max(finish(cfg,b+fee) for cfg,b in zip(senders,lane) if b)
        return max(own,pooltime),pooltime,lane
    best=None
    ties=total=0
    for row in product(*options):
        total+=1
        t,_,_=evaluation(row)
        if best is None or t<best:
            best=t
            ties=1
        elif t==best:
            ties+=1
    # F(T) is the largest common nonnegative fee feasible in this budget.
    # A value of -1 means that even a zero fee is not feasible.
    prior=now=-1
    chosen=None
    for row in product(*options):
        _,p,lane=evaluation(row)
        if p<best:
            prior=max(prior,slack(lane,best-1))
        if p<=best:
            margin=slack(lane,best)
            if margin>now:
                now=margin
                chosen=row
    if not prior<fee<=now:
        raise ValueError('fee interval')
    lane,group=loads(chosen)
    return dict(assignment=list(chosen),unit_B=list(lengths),masks=list(masks),cost_ns=best,
                starts_B=lane,pooled_B=group,minimum_ties=ties,alternatives=total,
                exact_fee_B=[prior+1,now])
