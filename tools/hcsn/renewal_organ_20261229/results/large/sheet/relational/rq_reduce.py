"""Second exact calculation. Python integers, tuple dictionaries, reverse tie-breaks, no NumPy elimination."""
from itertools import product
from collections import Counter
from sheet_split import check
def verified_value(factors):
    rows=[]
    for scope,array in factors.items():
        order=tuple(reversed(scope))
        table={tuple(reversed(addr)):int(array[addr]if scope else array)for addr in product(range(3),repeat=len(scope))}
        rows.append((order,table))
    maximum=values=0
    log=Counter()
    while any(scope for scope,v in rows):
        live=sorted({k for scope,v in rows for k in scope},reverse=True)
        groups={i:sorted({z for scope,v in rows if i in scope for z in scope if i!=z},reverse=True)for i in live}
        # Smallest neighborhood, with reverse lexical tie break.
        chosen=min(live,key=lambda k:len(groups[k]))
        target=tuple(groups[chosen])
        bucket=[(s,v)for s,v in rows if chosen in s]
        rows=[(s,v)for s,v in rows if chosen not in s]
        check(len(target)<13,'width')
        maximum=max(maximum,len(target)+1)
        log[len(target)+1]+=1
        result={}
        for addr in product(range(3),repeat=len(target)):
            local=dict(zip(target,addr));best=None
            for code in (2,1,0):
                local[chosen]=code
                value=sum(v[tuple(local[k]for k in s)]for s,v in bucket)
                if best is None or value>best:best=value
                values+=1
            result[addr]=best
        rows.append((target,result))
    total=sum(v[()]for s,v in rows)
    return dict(ceiling=int(total),max_width=maximum,size=dict(log),assignments=values)
