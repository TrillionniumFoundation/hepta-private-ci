"""Take a floating-point proposal, reconstruct exact rational saddle-point strategies.
Only Python standard library needed to verify the supplied ROBUST.json.
Uses labelled subset averaging for binding cases, a separate elementary recurrence
for the full scenario matrix and an integer backward DP on the sorted prefix lattice.
"""
import json,sys
calibrated="--calibrated" in sys.argv
from fractions import Fraction as F
from itertools import combinations,combinations_with_replacement
from math import lcm,comb,prod
from pathlib import Path
from functools import cache
d=Path(__file__).parent
source=json.loads((d/('ROBUST8.json' if calibrated else 'ROBUST.json')).read_text())
M,s,r=source['parameters']
X=sorted(combinations_with_replacement(range(s+1),r),key=lambda x:(sum(x),x))
Y={x:i for i,x in enumerate(X)}
N=len(X)
H=[(h,k) for h in range(1,r+1) for k in range(1,M+1)]
A=lcm(*(comb(M,i) for i in range(s+1)))
B=lcm(*(comb(r,h) for h in range(r+1)))
D=B*A**r
W=[[A*comb(M-i,k)//comb(M,k) for i in range(s+1)] for k in range(M+1)]
def row(x):
    a=[]
    for k in range(1,M+1):
        # convolution with the polynomial (1 + W z)
        u=[1]
        for t in x:
            u=[a+W[k][t]*b for a,b in zip(u+[0],[0]+u)]
        a.append([u[h]*(A**(r-h))*(B//comb(r,h)) for h in range(1,r+1)])
    return [j for v in zip(*a) for j in v]
Z=[row(x) for x in X]
@cache
def subset(h,k):
    sets=list(combinations(range(r),h))
    return [sum(prod(W[k][x[a]] for a in st) for st in sets)*(A**(r-h))*(B//len(sets)) for x in X]
@cache
def dest(i,w):
    if w==0:return {i}
    x=X[i]
    return set().union(*(dest(Y[x[:j]+(t+1,)+x[j+1:]],w-1) for j,t in enumerate(x)
                         if t<s and (j==r-1 or x[j+1]>t)))
def equalize(C):
    # Find probabilities on columns making all rows equal. Recover game value separately.
    n=len(C)
    a=[[F(v-u) for v,u in zip(row,C[0])]+[F(0)] for row in C[1:]]+[[F(1)]*(n+1)]
    for i in range(n):
        j=next(j for j in range(i,n) if a[j][i]!=0)
        a[i],a[j]=a[j],a[i]
        a[i]=[v/a[i][i] for v in a[i]]
        for j in range(n):
            if j!=i:a[j]=[b-a[j][i]*v for b,v in zip(a[j],a[i])]
    p=[row[-1] for row in a]
    assert min(p)>0 and sum(p)==1
    return p
def evaluate(record):
    w=record['width'];e=record['extra'];flex=record['variable']
    def options(i):
        a=min(r*s-sum(X[i]),w)
        return [(j,e+2*b) for b in range(1 if flex else a,a+1) for j in dest(i,b)]
    G=[options(i) for i in range(N-1)]
    assert sum(map(len,G))==record['transitions']
    def best(v):
        f=[0]*N
        for i in range(N-2,-1,-1):
            f[i]=min(v[i]*c+f[j] for j,c in G[i])
        return f[0]
    def costs(order):
        y=[0]*r
        v=[0]*len(H)
        for batch in order:
            i=Y[tuple(sorted(y))]
            for role in batch:
                a=int(role)-1
                assert 0<=a<r
                y[a]+=1
            cost=len(batch)*2+e
            assert (Y[tuple(sorted(y))],cost) in G[i]
            v=[b+cost*t for b,t in zip(v,Z[i])]
        assert y==[s]*r
        return v
    O=[best(v) for v in zip(*Z)]
    L=[[a-b for a,b in zip(costs(p),O)] for _,p in record['policy']]
    assert min(map(min,L))>=0
    idx=[H.index(tuple(c)) for _,c in record['adversary']]
    C=[[a[j] for j in idx] for a in L]
    assert len(C)==len(idx)
    q=equalize(C)
    p=equalize(list(zip(*C)))
    upper=max(sum(a*b for a,b in zip(v,p)) for v in zip(*L))/D
    scale=lcm(*(v.denominator for v in q))
    weight=[int(v*scale) for v in q]
    z=[subset(*H[i]) for i in idx]
    assert all(u==[row[i] for row in Z] for i,u in zip(idx,z))
    lower=F(best([sum(a*b for a,b in zip(v,weight)) for v in zip(*z)])
        -sum(O[i]*t for i,t in zip(idx,weight)),scale*D)
    assert lower==upper and F(record['lower'])<=lower<=F(record['upper'])
    return dict(width=w,extra=e,variable=flex,policy=[(str(prob),row[1]) for prob,row in zip(p,record['policy'])],
        adversary=[(str(prob),H[i]) for prob,i in zip(q,idx)],exact=str(lower),ticks=float(lower),
        all_scenario_upper_equals_best_response_lower=True)
out=[]
for record in source['rows']:
    a=evaluate(record)
    print(a['width'],a['extra'],a['ticks'],a['exact'],flush=True)
    out.append(a)
(d/('EXACT8.json' if calibrated else 'EXACT.json')).write_text(json.dumps(out,indent=1)+'\n')
