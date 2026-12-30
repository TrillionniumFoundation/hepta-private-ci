"""Independent state game for change versus no change, not full identification."""
from pathlib import Path
from functools import lru_cache
import json,sys
from collections import Counter
sys.path.insert(0,str(Path(__file__).resolve().parent))
from shared import *


def enough(initial,idx,actions,limit,budget):
    # candidate -> spent errors, updated by direct comparison to each action.
    @lru_cache(None)
    def possible(left,rows):
        if len(rows)<2 or not any(i==idx for i,b in rows):return True
        if not left:return False
        for table in actions:
            if len({table[i] for i,b in rows})<2:continue
            for value in set(table):
                succ=tuple((i,b+(table[i]!=value)) for i,b in rows if b+(table[i]!=value)<=budget)
                if not possible(left-1,succ):break
            else:return True
        return False
    return possible(limit,tuple((i,0) for i in initial))


def validate(mode):
    rows=worlds()
    obs=[[World(w).act(q) for w in rows] for q in probes(mode)]
    counts=Counter()
    for idx,old in enumerate(rows):
        # Two old nonzero anchored sums, or their truth-target indicators.
        base=[q for q in probes('position') if q[1]==0 and World(old).act(q)!=(0,0)]
        check=[]
        for q in base:
            ask=q if mode=='position' else ('hit',q[1],q[2],World(old).act(q))
            check.append(obs[probes(mode).index(ask)])
        ensure(len(check)==2)
        # No alternative preserves both monitored features.
        ensure(all(i==idx or any(a[i]!=a[idx] for a in check) for i in range(len(rows))))
        support={i:frozenset(j for j,a in enumerate(obs) if a[i]!=a[idx])
                    for i in range(len(rows)) if i!=idx}
        # Exhibit two alternative worlds whose informative probe sets are disjoint.
        i,j=next((i,j) for i,x in support.items() for j,y in support.items() if x.isdisjoint(y))
        ensure(support[i] and support[j])
        counts['private_pair']+=1
        # Lower bound uses only three worlds, but the full action list.
        pool=[idx,i,j]
        for b,d in [(0,2),(1,5)]:
            ensure(not enough(pool,idx,obs,d-1,b))
            counts['impossible_at_'+str(d-1)]+=1
            # Upper bound from two monitored probes only, all worlds.
            ensure(enough(range(24),idx,check,d,b))
            counts['possible_at_'+str(d)]+=1
    return counts


def blind():
    rows=worlds()
    classes=Counter(tuple(World(w).act(q) for q in probes('radius')) for w in rows)
    ensure(len(classes)==3 and set(classes.values())=={8})
    return dict(classes=len(classes),unobservable_ordered=sum(n*(n-1) for n in classes.values()),
        all_ordered=24*23)


if __name__=='__main__':
    result=dict(lock=PIN,position=validate('position'),hit=validate('hit'),radius=blind())
    with Path(sys.argv[1]).open('x') as f:
        f.write(json.dumps(result,sort_keys=True,indent=1)+'\n')
    print(result)
