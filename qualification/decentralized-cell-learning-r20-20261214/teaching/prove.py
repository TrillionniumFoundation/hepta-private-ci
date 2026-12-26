"""Exact, standard library proofs for each covering optimum, independent of the MILP."""
import json,sys
from pathlib import Path
from functools import lru_cache
from collections import Counter

ROOT=Path(__file__).resolve().parent

def bits(mask):
    while mask:
        low=mask&-mask
        yield low
        mask^=low

def solve(data):
    edges=[int(v,16) for v in data['constraints']]
    # Each row stores the set of constraints this single row would hit.
    m=max(y.bit_length() for y in edges)
    mask=[sum(1<<j for j,s in enumerate(edges) if (s>>i)&1) for i in range(m)]
    chosen=data['chosen']
    assert len(set(chosen))==data['count'] and all(any(x>>i&1 for i in chosen) for x in edges)
    packing=[int(v,16) for v in data['packing']]
    assert set(packing)<=set(edges)
    assert all(not a&b for i,a in enumerate(packing) for b in packing[:i])
    obligations=sum(1<<edges.index(e) for e in packing)
    stats=Counter()
    @lru_cache(None)
    def feasible(rem,k):
        stats['calls']+=1
        if not rem:return True
        if k<=0:return False
        bound=(rem&obligations).bit_count()
        if k<bound:return False
        pool={x&rem for x in mask if x&rem and (k>bound or x&rem&obligations)}
        if not pool:return False
        candidates=sorted(pool,key=lambda v:(-v.bit_count(),v))
        if k*candidates[0].bit_count()<rem.bit_count():
            stats['size']+=1
            return False
        retained=[]
        for s in candidates:
            if not any(s&t==s for t in retained):retained.append(s)
        covers={}
        for j,x in enumerate(retained):
            for e in bits(x):
                covers[e]=covers.get(e,0)|(1<<j)
        if len(covers)<rem.bit_count():
            stats['packing_conflict']+=1
            return False
        least=min(covers.values(),key=lambda x:(x.bit_count(),x))
        if least.bit_count()==1:
            stats['forced']+=1
            return feasible(rem&~retained[least.bit_length()-1],k-1)
        # Disjoint remaining alternatives require distinct rows.
        used=n=0
        ordered=sorted(set(covers.values()),key=lambda v:(v.bit_count(),v))
        if k==bound:
            # Every remaining selection has to hit a distinct packed edge.
            # Select the smallest domain after the preceding propagation.
            stats['tight']+=1
        for r in ordered:
            if not (r&used):
                used|=r
                n+=1
                if n>k:
                    stats['packing']+=1
                    return False
        stats['branches']+=1
        return any(feasible(rem&~retained[b.bit_length()-1],k-1) for b in bits(least))
    assert not feasible((1<<len(edges))-1,data['count']-1)
    return dict(minimum=data['count'],optimal=True,constraints=len(edges),work=dict(stats),
                cache_hits=feasible.cache_info().hits)

def main():
    data=json.loads((ROOT/'minima.json').read_bytes())
    result={}
    for name,row in data['scenarios'].items():
        result[name]=solve(row)
        print(name,result[name],file=sys.stderr,flush=True)
    return result
if __name__=='__main__':
    if not __debug__:raise ValueError('enable assertions')
    print(json.dumps(main(),indent=2,sort_keys=True))
