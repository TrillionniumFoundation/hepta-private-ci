"""Maximin swaps at a fixed weekly refresh quota. Integer ordering in native HIA."""
from itertools import combinations,product
import json
import os
from pathlib import Path
import sys

from meter_source import check
from quarter_bare import mapped

LOCK = "f9d0527dc105922335ef85ddbb4cfa413959cc455f759cf361da8432263ee573"
UNIT = 10**6


def select(fn,scores,radii,parent):
    n = len(parent)
    check(1<=n<=28 and all(k in (0,1) for k in parent),"quota")
    keys = [fn(int(v),int(r),int(b),27-i)
            for i,(v,r,b) in enumerate(zip(scores,radii,parent,strict=True))]
    check(2**64-1 not in keys and len(set(keys))==n,"order domain")
    chosen = set(sorted(range(n),key=keys.__getitem__,reverse=True)[:sum(parent)])
    bits = [int(i in chosen) for i in range(n)]
    gain = sum((v-r if b else -v-r) for v,r,b,a in zip(scores,radii,bits,parent,strict=True)
               if a!=b)
    check(gain>=0 and (gain>0 or bits==list(parent)),"unprofitable swap")
    return bits,gain


def verify(folder):
    handles = []
    asks = cases = swaps = evaluations = 0
    try:
        fn = mapped(folder,LOCK,"weekly",handles)["weekly_key"]
        for estimates in product(list(product((1,2,4),(0,1))),repeat=4):
            scores,radii = map(list,zip(*estimates,strict=True))
            extreme = list(product(*[(v-r,v+r) for v,r in estimates]))
            for bits in product((0,1),repeat=4):
                action,lower = select(fn,scores,radii,list(bits))
                asks += 4
                cases += 1
                swaps += int(tuple(action)!=bits)
                start = [sum(v for b,v in zip(bits,row) if b) for row in extreme]
                contenders = []
                for items in combinations(range(4),sum(bits)):
                    minima = min(sum(row[i] for i in items)-old for row,old in zip(extreme,start))
                    evaluations += len(start)
                    contenders.append((minima,sum(bits[i] for i in items),tuple(-i for i in items)))
                best,_,cols = max(contenders)
                check(best==lower and cols==tuple(-i for i,k in enumerate(action) if k),"oracle")
        for n in range(29):
            base = [int(k<n) for k in range(28)]
            picks,gain = select(fn,[UNIT]*28,[0]*28,base)
            check(picks==base and gain==0,"tie")
            asks += 28
        for args in ((UNIT+1,0,0,0),(0,UNIT+1,1,27),(UNIT,0,2,27),(0,0,0,28),(2**64-1,)*4):
            check(fn(*args)==2**64-1,"illegal key")
            asks += 1
        check(fn(0,UNIT,0,0)==0 and fn(UNIT,UNIT,1,27)==(6*UNIT+1)*32+27,"limits")
        return dict(lock=LOCK,comparisons=evaluations,instances=cases,swaps=swaps,
                    calls=asks+2,tie_profiles=29,invalid=5)
    finally:
        while handles:
            os.close(handles.pop())


if __name__=="__main__":
    print(json.dumps(verify(Path(sys.argv[1])),sort_keys=True,indent=2))
