"""Verified price projection and disconnected-component certificates."""
from film_guard_seed import *
def dissect(rows,fixed,panel,prices):
    comps=components(rows)
    keep,cols=comps[0]
    answer=set(fixed)
    seen=Counter();extras=Counter()
    for group,terms in comps[1:]:
        part={i:rows[i] for i in group}
        opt,stats=exact(part)
        answer.update(opt)
        extras['calls']+=len(opt)
        extras['price_scaled']+=dual_check(part,{k:prices[k] for k in terms})[1]
        extras['previous_cost']+=len(set(group)&panel)
        seen.update(stats)
    reduced={i:rows[i] for i in keep}
    return reduced,answer,panel&set(keep),{e:prices[e] for e in cols},dict(
         components=len(comps),exact_nodes=seen['nodes'],**extras)

def clamp(rows,cols,prices):
    u=prices.copy();scale=1000000
    slack={i:scale-sum(u[e] for e in terms) for i,terms in rows.items()}
    for i in sorted(rows,key=lambda j:slack[j]):
        while slack[i]<0:
            e=max((e for e in rows[i] if u[e]),key=lambda e:(
                -sum(min(0,slack[j]) for j in cols[e]),-len(cols[e])))
            amount=min(u[e],-slack[i]);u[e]-=amount
            for j in cols[e]:slack[j]+=amount
    for e in sorted(u,key=lambda k:(len(cols[k]),k)):
        delta=min(slack[j] for j in cols[e])
        if delta:
            u[e]+=delta
            for j in cols[e]:slack[j]-=delta
    check(min(slack.values())>=0,'projection')
    return u
