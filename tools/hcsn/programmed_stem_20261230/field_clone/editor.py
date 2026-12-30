"""Greedy finite search over anonymous binary observables. No answer or path identity is a weight."""
from itertools import combinations,product
from slots import N,Child
from collections import Counter
from functools import lru_cache
SCHEMES={
    'parent':('',0,0),'old':('old',2,2),'views':('old view',2,2),'structure':('old graph',2,2),
    'phrases':('old language',2,2),'new_only':('view graph language',2,2),
    'joint':('old view graph language',2,2),'single':('old view graph language',2,1),
    'triplet':('old view graph language',3,2)}
def execute(rows,bits):
    # Independent boolean control with the same information and same selectors.
    for sign,terms in rows:
        if sign==-1 and all(((bits>>(abs(k)-1))&1)==(k>0) for k in terms):return True
    return False
def allowed(names,scheme):
    groups=SCHEMES[scheme][0].split()
    return [j for j,s in enumerate(names) if s.split('.')[0] in groups]
def masks(bits,include):
    full=sum(1<<j for j in include)
    pos=[sum(1<<i for i in include if bits[i]>>j&1) for j in range(N)]
    return {k:v for j,p in enumerate(pos,1) for k,v in [(j,p),(-j,full^p)]},full
def powers(v):
    while v:
        lo=v&-v
        yield lo.bit_length()-1
        v-=lo
def budget(names,masks,correct,wrong,scheme):
    index=allowed(names,scheme)
    singles=[(j+1,-j-1) for j in index]
    capacity=SCHEMES[scheme][1]
    seen={}
    for size in range(1,capacity+1):
        for cols in combinations(singles,size):
            # For three literals require multiple signal groups, at least one linguistic.
            if size==3:
                groups={names[p-1].split('.')[0] for p,_ in cols}
                if 'language' not in groups or len(groups)<2:continue
            for keys in product(*cols):
                reachable=wrong
                live=correct
                for t in keys:
                    reachable&=masks[t]
                    if not reachable:break
                    live&=masks[t]
                if not reachable or live:continue
                prior=seen.get(reachable)
                if prior is None or (len(keys),keys)<(len(prior),prior):
                    seen[reachable]=keys
    return seen
def fit(names,obs,bits,before,y,scheme,ids):
    selecting,full=masks(bits,ids)
    positives=sum((1<<j) for j in ids if before[j]>0)
    correct=sum((1<<j) for j in ids if y[j]>0 and before[j]>0)
    wrong=positives^correct
    can=budget(names,selecting,correct,wrong,scheme)
    to_save=sum(1<<j for j in ids if y[j]*before[j]>0)
    remain=wrong
    summary=[]
    child=Child()
    for _ in range(32):
        candidates=[]
        for mask,keys in can.items():
            fresh=mask&remain
            if not fresh:continue
            trajectories=len({obs[i][2] for i in powers(fresh)})
            if trajectories<SCHEMES[scheme][2]:continue
            candidates.append((-fresh.bit_count(),-trajectories,len(keys),keys,fresh))
        if not candidates:break
        _,z,_,keys,effect=min(candidates)
        split=child.bud(keys)
        after=split.differentiate()
        for i in ids:
            old=child.score(before[i],bits[i])
            assert old==split.score(before[i],bits[i])
            new=after.score(before[i],bits[i])
            assert (new!=old)==bool(effect>>i&1)
            if to_save>>i&1:assert new==old
            if new!=old:assert y[i]<0 and new<0
        assert after.undo().undo().binary()==child.binary()
        summary.append(dict(trajectory_count=-z,n=effect.bit_count(),preserved=to_save.bit_count(),
                            match=[('+' if v>0 else '-')+names[abs(v)-1] for v in keys]))
        to_save|=effect
        remain^=effect
        child=after
    return child,dict(rows=summary,remainder=remain.bit_count(),possible_support_patterns=len(can))
def consensus(obs,bits,y):
    votes={}
    for x,b,t in zip(obs,bits,y,strict=True):votes.setdefault((x,b),set()).add(t)
    return {k for k,t in votes.items() if t=={-1}}
