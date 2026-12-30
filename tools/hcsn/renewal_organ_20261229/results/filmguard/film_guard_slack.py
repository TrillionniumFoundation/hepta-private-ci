"""Lift fractional prices by disjoint groups with integer local obstructions."""
from film_guard_bound import *
def bound_small(rows,prices,threshold,limit=12,cut=0):
    scale=1000000
    slack={i:scale-sum(prices[e] for e in row) for i,row in rows.items()}
    check(min(slack.values())>=0,'feasible prices')
    parent={j:j for j,v in prices.items() if v>cut}
    def root(x):
        while parent[x]!=x:parent[x]=parent[parent[x]];x=parent[x]
        return x
    for i,v in rows.items():
        if slack[i]>threshold:continue
        k=None
        for j in v:
            if prices[j]<=cut:continue
            if k is None:k=root(j)
            else:parent[root(j)]=k
    groups=defaultdict(list)
    for e in parent:groups[root(e)].append(e)
    active={k:sorted(v) for k,v in groups.items() if 3<=len(v)<=limit}
    mapping={e:(k,1<<j) for k,terms in active.items() for j,e in enumerate(terms)}
    offers=defaultdict(dict);blocks=defaultdict(list)
    for i,terms in rows.items():
        touched=defaultdict(int)
        for e in terms:
            if e in mapping:
                k,v=mapping[e]
                touched[k]|=v
        for k,m in touched.items():offers[k][i]=m;blocks[i].append(k)
    def extra(k,current):
        terms=active[k]
        base=sum(prices[e] for e in terms)
        tariff={}
        for i,m in offers[k].items():
            unit=slack[i]//sum(z in current for z in blocks[i])
            tariff[m]=min(tariff.get(m,scale),sum(prices[e] for j,e in enumerate(terms) if (m>>j)&1)+unit)
        @lru_cache(None)
        def cost(mask):
            if not mask:return 0
            pivot=mask&-mask
            return min(p+cost(mask&~m) for m,p in tariff.items() if m&pivot)
        return cost((1<<len(terms))-1)-base
    best=set()
    for k in active:
        if extra(k,{k})>0:best.add(k)
    penalties={k:extra(k,best) for k in best}
    return dict(cut=cut,threshold=threshold,candidates=len(active),benefit=len(best),penalty=sum(penalties.values()))
