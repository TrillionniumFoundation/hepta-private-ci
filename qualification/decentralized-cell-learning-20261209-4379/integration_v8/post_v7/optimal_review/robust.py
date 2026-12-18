"""Exact verification of an unknown-prevalence all-required review order. CPU only."""
from math import comb,lcm
from fractions import Fraction as F
from itertools import combinations_with_replacement, combinations
from functools import cache
from collections import Counter
import json,sys
from pathlib import Path
import numpy as np
from scipy.optimize import linprog

calibrated='--calibrated' in sys.argv
M,s,r = 32,(8 if calibrated else 7),6
H = list(range(1,r+1))
scenarios = [(h,k) for k in range(1,M+1) for h in H]
states = sorted(combinations_with_replacement(range(s+1),r),key=lambda x:(sum(x),x))
ix = {a:i for i,a in enumerate(states)}
L = lcm(*[comb(M,t) for t in range(s+1)])
T = lcm(*[comb(r,h) for h in H])
D = T*L**r
S = [[comb(M-k,i)*(L//comb(M,i)) for i in range(s+1)] for k in range(M+1)]
def survive(x):
    res=[]
    for k in range(1,M+1):
        e=[1]+[0]*r
        for t in x:
            for h in H[::-1]:
                e[h]+=e[h-1]*S[k][t]
        res.extend([e[h]*L**(r-h)*(T//comb(r,h)) for h in H])
    return res

@cache
def step(i):
    x=states[i]
    return sorted(set(ix[tuple(sorted(x[:a]+(t+1,)+x[a+1:]))] for a,t in enumerate(x) if t<s))
@cache
def advance(i,w):
    if w==1:return step(i)
    return sorted({k for j in step(i) for k in advance(j,w-1)})

def verify_survival(i):
    x=states[i]
    for b,(h,k) in enumerate(scenarios):
        total=0
        for A in combinations(range(r),h):
            v=1
            for j in A:v*=S[k][x[j]]
            total+=v
        assert total*T//comb(r,h)*L**(r-h)==Z[i][b]

Z=[survive(x) for x in states]
for a in [0,1,6,117,564,612,983,1115,len(states)-1]: verify_survival(a)
assert all(p==D for p in Z[0])
for n,(h,k) in enumerate(scenarios):
    assert F(Z[-1][n],D)==F(comb(M-k,s),comb(M,s))**h

def path(block):
    x=[0]*r
    out=[0]
    for i in range(r*s):
        x[i//s if block else i%r]+=1
        out.append(ix[tuple(sorted(x))])
    return tuple(out)

def mixweights(w):
    a=[int(round(max(0,v)*10**12)) for v in w]
    return [(i,v) for i,v in enumerate(a) if v]

def decode(p):
    # Explicit realizable schedule; randomly relabel its columns before seeing any outcomes.
    x=[0]*r;out=[]
    for i in p[1:]:
        order=sorted(range(r),key=lambda a:(x[a],a))
        batch=[]
        for a,v in zip(order,states[i]):
            assert x[a]<=v
            batch.extend([a+1]*(v-x[a]))
            x[a]=v
        out.append(''.join(map(str,batch)))
    assert x==[s]*r
    return out

def run(limit,round_cost,variable):
    # 2 ticks per initiated check; optional round charge is for scheduling objective only.
    def neighbors(i):
        w=min(limit,r*s-sum(states[i]))
        return [(j,2*t+round_cost) for t in (range(1,w+1) if variable else [w]) for j in advance(i,t)]
    edges=[neighbors(i) for i in range(len(states)-1)]
    N=len(states)
    def solve(weight):
        val=[0]*N; nxt=[None]*N
        for i in range(N-2,-1,-1):
            cost=sum(Z[i][b]*w for b,w in weight)
            val[i],nxt[i]=min((cost*c+val[j],j) for j,c in edges[i])
        p=[0]
        while p[-1]!=N-1:p.append(nxt[p[-1]])
        return val[0],tuple(p)
    def loss(p):
        by=[0]*len(scenarios)
        for i,j in zip(p,p[1:]):
            c=2*(sum(states[j])-sum(states[i]))+round_cost
            assert (j,c) in edges[i]
            by=[u+c*v for u,v in zip(by,Z[i])]
        return by
    def thin(p):return p[:-1:limit]+(p[-1],)
    oracle=[solve([(b,1)]) for b in range(len(scenarios))]
    assert all(loss(p)[b]==u for b,(u,p) in enumerate(oracle))
    O=[a for a,p in oracle]
    def excess(p):return [a-o for a,o in zip(loss(p),O)]
    paths=[thin(path(t)) for t in (True,False)]
    if limit==1:
        assert all(excess(paths[0])[b]==0 for b,(h,k) in enumerate(scenarios) if h==6)
        assert all(excess(paths[1])[b]==0 for b,(h,k) in enumerate(scenarios) if h==1)
    A=[excess(p) for p in paths]
    for it in range(100):
        mat=np.array(A,dtype=float)/float(D)
        w,h=mat.shape
        opt=linprog([0]*w+[1],A_ub=np.c_[mat.T,-np.ones(h)],b_ub=np.zeros(h),
                    A_eq=[[1]*w+[0]],b_eq=[1],method='highs',
                    options=dict(primal_feasibility_tolerance=1e-9,dual_feasibility_tolerance=1e-9))
        assert opt.success
        P=mixweights(opt.x[:-1]);Q=mixweights(-opt.ineqlin.marginals)
        worst,binding=max((sum(A[i][b]*m for i,m in P),b) for b in range(h))
        ub=F(worst,D*sum(m for i,m in P))
        best,p=solve(Q)
        lb=F(best-sum(O[b]*m for b,m in Q),D*sum(m for b,m in Q))
        assert lb<=ub
        if ub-lb<F(1,10**7):break
        assert p not in paths,(float(lb),float(ub))
        paths.append(p);A.append(excess(p))
    assert ub-lb<F(1,10**7)
    def stat(a):
        b=max(range(len(a)),key=a.__getitem__)
        return [float(F(a[b],D)),scenarios[b]]
    return dict(width=limit,extra=round_cost,variable=variable,steps=it+1,transitions=sum(map(len,edges)),
        block=stat(A[0]),cycle=stat(A[1]),lower=str(lb),upper=str(ub),bound=[float(lb),float(ub)],
        max_case=scenarios[binding],policy=[(m,decode(paths[i])) for i,m in P],
        adversary=[(m,scenarios[b]) for b,m in Q],examples=[(scenarios[b],float(F(o,D)),decode(p))
        for b,(o,p) in enumerate(oracle) if scenarios[b][1] in [2,11]])
if __name__=='__main__':
    report=dict(parameters=[M,s,r],states=len(states),scenarios=len(scenarios),rows=[])
    for config in [(6,2,True)] if calibrated else [(1,0,False),(2,0,False),(3,0,False),(6,0,False),(6,2,True)]:
        res=run(*config)
        print(config,res['steps'],res['block'],res['cycle'],res['bound'],len(res['policy']),res['adversary'],flush=True)
        report['rows'].append(res)
        Path(__file__).with_name('ROBUST8.json' if calibrated else 'ROBUST.json').write_text(json.dumps(report,indent=1)+'\n')
