"""Sharp bounds for local-quarter averages over equal-size owner partitions."""
from fractions import Fraction as F
from itertools import combinations
import json,sys
from pathlib import Path

def need(b,label):
    if not b:raise ValueError(label)

def bounds(values,owners):
    a=sorted(values,reverse=True)
    n=len(a)
    need(owners>=1 and n>0 and n%(owners*4)==0,'domain')
    size=n//owners
    local=size//4
    k=n//4
    low=sum(x for i,x in enumerate(a) if i%size<local)
    high=sum(a[:k])
    def quota(t):
        q,r=divmod(t,size)
        return q*local+min(r,local)
    alt=k*a[-1]+sum(quota(i)*(a[i-1]-a[i])for i in range(1,n))
    need(alt==low,'discrete summation')
    # Exact extrema of all feasible prefix counts, checked with integer DP.
    costs={0:(0,0)}
    for _ in range(owners):
        nxt={}
        for n0,(lo,hi)in costs.items():
            for take in range(size+1):
                h=min(take,local)
                best,worst=nxt.get(n0+take,(n+1,-1))
                nxt[n0+take]=min(best,lo+h),max(worst,hi+h)
        costs=nxt
    need(all(costs[t]==(quota(t),min(t,k))for t in range(n+1)),'prefix extrema')
    # Consecutive blocks after sorting and rank striping attain both endpoints.
    block=sum(sum(a[i:i+local])for i in range(0,n,size))
    stripe=sum(sum(a[j::owners][:local])for j in range(owners))
    need((block,stripe)==(low,high),'attainment')
    return (low,high,k)

def exercise():
    count=0
    for labels in ([12,11,5,3,2,-1,-2,-3],[10,10,10,0,0,0,0,-10],[-2]*8):
        sample=[]
        for ids in combinations(range(1,8),3):
            left=set(ids)|{0}
            sample.append(max(v for i,v in enumerate(labels)if i in left)+max(v for i,v in enumerate(labels)if i not in left))
        need(bounds(labels,2)==(min(sample),max(sample),2),'small enumeration')
        count+=len(sample)
    return count

def ranges(rec):
    table=[]
    for n in (1,2,4,8,16):
        p,q,k=bounds(rec['deltas'],n)
        table.append(dict(owners=n,minimum=str(F(p,k*rec['scale'])),maximum=str(F(q,k*rec['scale']))))
    return table
if __name__=='__main__':
    result=dict(tested=exercise())
    if len(sys.argv)>1:
        result['range']=ranges(json.loads(Path(sys.argv[1]).read_bytes())['reduction'])
    print(json.dumps(result,sort_keys=True,indent=1))
