"""Small exhaustive arithmetic checks only. No generated ledger or production samples."""
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
from clock_math import *
from itertools import product

def brute(parent,child):
    eligible=[]
    for offset in range(parent[0][2],parent[-1][0]-child[-1][2]+1):
        intervals=sorted([(w,a,c)for a,w,c in parent]+[(w,a+offset,c+offset)for a,w,c in child])
        if any(all(x<=y for x,y in zip(t,t[1:]))for t in product(*(range(a,c+1)for _,a,c in intervals))):
            eligible.append(offset)
    return eligible
def run():
    total=possible=constant_pairs=0
    for m,y,a,b in product(range(8),[5,15,25],range(2),range(2)):
        parent=[[0,0,0],[m,10,m+a],[8,30,8]]
        child=[[0,y,b],[2,27,3]]
        valid=brute(parent,child)
        r=register(parent,child)
        if valid:
            need(r is not None and list(range(r['ordered_ns'][0],r['ordered_ns'][1]+1))==valid,'exact integer feasible set')
            possible+=1
        else:need(r is None,'correct empty set')
        total+=1
    for a,b,c in product(range(3),range(5),range(3)):
        seq=[[0,2,a],[4,3+b,4+c]]
        valid=[k for k in range(-8,10)if all(m+k<=v<=n+k for m,v,n in seq)]
        need(constant(seq)==([min(valid),max(valid)] if valid else None),'constant case')
        constant_pairs+=1
    def cases(values):
        return [dict(height=i,protocol_second=v,local_ns=[10**9*i]*2)for i,v in enumerate(values)]
    need(clock_rate(cases([1,2,3]))['feasible'],'single affine witness')
    need(not clock_rate(cases([1,2,5]))['feasible'],'exact touching open endpoints')
    print('PASS',dict(order_cases=total,nonempty=possible,empty=total-possible,constant_cases=constant_pairs,affine_cases=2))
if __name__=='__main__':run()
