"""One erroneous source; each question has a fresh source. Synthetic language only."""
from itertools import product, combinations
from functools import cache
from pathlib import Path
import json

def controls(p):
    n=2**p
    full=(1<<n)-1
    single=[sum(1<<x for x in range(n) if x>>j&1) for j in range(p)]
    pairs=[(single[i] if a else full^single[i]) & (single[j] if b else full^single[j])
        for i,j in combinations(range(p),2) for a,b in product((0,1),repeat=2)]
    queries=single+pairs
    def mass(a,b,t):return (t+1)*a.bit_count()+b.bit_count()
    @cache
    def solve(a,b,t):
        if (a|b).bit_count()<=1:return True
        if mass(a,b,t)>1<<t or not t:return False
        tries=[]
        for q in queries:
            if not ((a|b)&q and (a|b)&~q):continue
            u=((a&q),(b&q)|(a&~q),t-1)
            v=((a&~q),(b&~q)|(a&q),t-1)
            mu,mv=mass(*u),mass(*v)
            if max(mu,mv)>1<<(t-1):continue
            tries.append((abs(mu-mv),u if mu>=mv else v,v if mu>=mv else u))
        return any(solve(*u) and solve(*v) for _,u,v in sorted(tries,key=lambda a:a[0]))
    low=next(t for t in range(3*p+1) if n*(t+1)<=1<<t)
    vals=[]
    for t in range(low,p+(p+1)//2+3):
        ok=solve(full,0,t)
        vals.append([t,ok])
        if ok:break
    assert ok
    return dict(p=p,known_without_noise=p,nonadaptive_optimal=3*p,adaptive_lower=low,
                adaptive_search=vals,distinct_subproblems=solve.cache_info().currsize)
if __name__=='__main__':
    results=[]
    for p in range(1,7):
        results.append(controls(p))
        print(results[-1],flush=True)
        Path(__file__).with_name('SCALE.json').write_text(json.dumps(results,indent=1)+'\n')
