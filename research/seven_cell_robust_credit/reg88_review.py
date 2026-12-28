"""Verify betting intervals by exact path counts and independently condition the finite urn."""
from fractions import Fraction as F
from itertools import product
from math import comb
from functools import lru_cache
import sys
from lineage_source import check,digest,wire
from reg84_calendar import read
from reg84_cases import data,PROJECTS
from reg82_review import independent
from reg88_core import context,Q,LEVELS,plausible,LIMIT,curve
from reg88_match import posterior,choose


def coverage():
    worst=F(0)
    case=None
    tests=0
    total=0
    for n in range(4,49):
        for k in range(n+1):
            all_paths=comb(n,k)
            total+=all_paths
            # Number of prefixes with u successes which have not crossed.
            counts={0:1}
            for m in range(1,n+1):
                current={}
                for u in range(max(0,m-n+k),min(m,k)+1):
                    below=comb(m,u)*comb(n-m,k-u)*(m+1)*LIMIT>all_paths
                    check(below==(k in plausible(n,m,u)))
                    current[u]=(counts.get(u-1,0)+counts.get(u,0))*below
                counts=current
            excluded=F(all_paths-counts[k],all_paths)
            check(excluded<=F(1,LIMIT))
            if excluded>worst:
                worst=excluded
                case=[n,k]
            tests+=1
    return dict(populations=tests,paths=total,worst=str(worst),case=case)


@lru_cache(None)
def losses(m,u):
    p=round(F(Q*(1+u),m+2))
    sums=[0]*5
    for a,b,d,c in product((0,1),repeat=4):
        answer=independent(u+1+a,1+m-u+1-a,p)[b+d]
        sums[a+b+d+c]+=(answer-c*Q)**2
    return sums


def table(state,g,level,n):
    t=losses(*context(state,g,level))
    m,u=state[g]
    # Equivalent posterior on K under a uniform prior. Each expression is an integer.
    mass=comb(n+1,m+1)
    remain=n-m
    values=[]
    posterior_num=0
    scale=12*comb(remain,4)*Q**2
    for k in range(u,n-m+u+1):
        w=comb(k,u)*comb(n-k,m-u)
        r=k-u
        cost=sum(y*comb(r,j)*comb(remain-r,4-j)*(12//comb(4,j)) for j,y in enumerate(t))
        posterior_num+=w*cost
        if LIMIT*(m+1)*w>comb(n,m):
            values.append(cost)
    return values,scale,F(posterior_num,mass*scale)


def verify():
    plan=read("88_match")
    paths={}
    comparisons=0
    for i,batches in data():
        x=[[(g,t[:3]) for g,t in batch] for batch in batches]
        rules=choose(x)
        paths[str(i)]=rules
        for j in range(1,4):
            state=[]
            for group in range(len(PROJECTS)):
                sample=[v for batch in x[:j] for g,t in batch if g==group for v in t]
                state.append([len(sample),sum(sample)])
            prob=[F(0)]*len(LEVELS)
            for g in range(len(PROJECTS)):
                size=sum(1 for h,t in x[j] if h==g)
                if not size:
                    continue
                n=4*sum(h==g for batch in x for h,t in batch)
                grids=[table(state,g,k,n) for k in LEVELS]
                for k,(scores,scale,risk) in enumerate(grids):
                    prob[k]+=size*risk
                    if k not in (1,2,3):
                        continue
                    before=grids[2][0]
                    diff=[a-b for a,b in zip(scores,before,strict=True)]
                    low,high=F(min(diff),scale),F(max(diff),scale)
                    m,u=state[g]
                    check(curve(n,u,m,context(state,g,2),context(state,g,k))==(low,high))
                    comparisons+=1
            check([v/98 for v in prob]==list(map(F,rules[j-1]["posterior"])))
            check(rules[j-1]["old"][0]==2)
    check(plan["frozen"]==digest(paths))
    return dict(coverage=coverage(),checked=comparisons,paths=plan["frozen"])


if __name__=="__main__":
    sys.stdout.buffer.write(wire(verify()))
