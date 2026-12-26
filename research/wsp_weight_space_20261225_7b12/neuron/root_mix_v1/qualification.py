"""Exact grid qualification, including a disconnected CVaR-feasible set."""
from collections import defaultdict
from fractions import Fraction as F
import core

def merge(left,right,t):
    out=defaultdict(F)
    for w,(pmf,_) in ((1-t,left),(t,right)):
        for r,p in pmf.items():out[r]+=w*p
    return {r:p for r,p in out.items() if p}

def independent_stats(pmf,calls):
    rest,total=F(1,20),F(0)
    for r,p in sorted(pmf.items()):
        take=min(rest,p);total-=take*r;rest-=take
        if not rest:break
    assert rest==0
    risk=20*total;mean=sum((r*p for r,p in pmf.items()),F(0))
    return dict(mean=mean,CVaR=risk,calls=calls,J=mean-risk/4-calls/100)

def qualify():
    zero=({F(0):F(1)},F(1));pz=({F(0):F(1)},F(7))
    pb=({F(-1):F(1,2),F(1):F(1,2)},F(7))
    brave=({F(-2):F(1,10),F(3):F(9,10)},F(7))
    other=({F(-3):F(1,5),F(4):F(4,5)},F(7))
    rare=({F(-1):F(1,100),F(100):F(99,100)},F(7))
    a=(pb,zero,brave);b=(pz,zero,rare)
    cases=[(a,a),(b,b),(a,(pb,zero,other)),((pz,zero,zero),(pz,zero,zero))]
    rows=[]
    for i,family in enumerate(cases):
        models=[core.law_model(*law) for law in family]
        solved=core.solve(models,16);feasible=[]
        for k in range(17):
            values=[];ok=True
            for parent,left,right in family:
                t=F(k,16);n=(1-t)*left[1]+t*right[1]
                v=independent_stats(merge(left,right,t),n);base=independent_stats(*parent)
                ok &= v['mean']>=base['mean'] and v['CVaR']<=base['CVaR'] and v['calls']<=base['calls']
                values.append(v)
            if ok:feasible.append((values[0]['J'],-k,k))
        best=max(feasible)[2]
        assert solved['grid_optimum_integer']==best==[4,16,1,0][i]
        if i==1:
            good={x[2] for x in feasible};assert 0 in good and 16 in good and 8 not in good
        rows.append(dict(fixture=i,grid_points_exhausted=17,optimum_k=best,feasible_points=len(feasible)))
    Q=1<<48
    assert core.choose_policy(0,0)=='safe' and core.choose_policy(Q,Q-1)=='global'
    assert core.choose_policy(Q//2,Q//2-1)=='global' and core.choose_policy(Q//2,Q//2)=='safe'
    return dict(completed=True,fixtures=rows,independent_grid_points_exhausted=68,
                independent_law_evaluations=136,pure_sampler_boundary_checks=4,
                random_draws=0,model_calls=0,core_counts=dict(core.COUNTS))
