"""Exact small finite-horizon verification. Uses no archive data or training."""
from fractions import Fraction as F
from functools import lru_cache
from pathlib import Path
from itertools import product
import json
S=json.loads(Path(__file__).with_name('task_dominance_q24.json').read_text())
assert S['coefficients']==[1,-1] and S['q']==16777216 and S['strict_margin']==1
STOP,SKIP,READ,FIRE=range(4)
def quant(a):return (a*S['q']+F(1,2))//1
def chance(p,law):
    for a,b in (law,(1-law[0],1-law[1])):
        weight=(1-p)*a+p*b
        if weight:yield weight,p*b/weight
def conf(p):return abs(2*p-1)
def valid(j,r,b):return (True,r>=2,r>=2 and b>0,True)
def features(j,r,b,p,env):
    q,c=env(j,r)
    gain=sum(w*conf(post) for w,post in chance(p,q))-conf(p)
    gap=quant(gain)-quant(c)
    assert abs(F(gap,S['q'])-(gain-c))<=F(1,S['q'])
    return gap>1,gap< -1
def guard(a,j,r,b,plus,minus):
    if a==STOP:a=FIRE
    if r==1 or b==0:a=SKIP if r>=2 else FIRE
    elif r==2 and (plus or minus):a=READ if plus else SKIP
    elif j==1 and a==FIRE and plus:a=READ
    elif j==1 and b==1 and a==READ and minus:a=SKIP
    if b==1 and a==READ and minus:a=FIRE
    if (j==1 or r<=3) and r>=2 and a==FIRE:a=READ if b and plus else SKIP
    return a
def dynamic(env):
    @lru_cache(None)
    def fun(mode,j,r,b,p):
        if r<=0 or j>=2:return F(0)
        q,c=env(j,r)
        feasible=valid(j,r,b)
        def tail(*s):return fun(mode,*s)
        if mode=='optimal':
            return max(Q(mode,a,j,r,b,p) for a,ok in enumerate(feasible) if ok)
        plus,minus=features(j,r,b,p,env)
        if mode=='base':a=FIRE
        elif mode=='direct':a=guard(READ if feasible[READ] and plus else FIRE,j,r,b,plus,minus)
        elif mode in ('old','patched','advantage'):
            a=READ if r==3 and feasible[READ] else FIRE
            if mode!='old':
                z=guard(a,j,r,b,plus,minus)
                if mode=='patched' or Q('old',z,j,r,b,p)>=Q('old',a,j,r,b,p):a=z
        else:raise ValueError(mode)
        return Q(mode,a,j,r,b,p)
    def Q(mode,a,j,r,b,p):
        if a==STOP:return F(0)
        if a==SKIP:return fun(mode,j,r-1,b,p)
        if a==FIRE:return conf(p)+fun(mode,j+1,r-2,b,F(1,2))
        assert a==READ and b>0 and r>=2
        q,c=env(j,r)
        return -c+sum(w*fun(mode,j,r-1,b-1,x) for w,x in chance(p,q))
    return fun,Q
def main():
    channels=[(F(1,2),F(1,2)),(F(1,10),F(9,10)),(F(1,7),F(2,3)),(F(0),F(1)),(F(5,6),F(1,4))]
    costs=[F(0),F(1,8),F(1,4),F(1,3),F(1,2**25)]
    totals=dict(states=0,local_actions=0,local_changes=0,local_strict=0,direct_better=0,advantage_better=0,patched_worse=0)
    for k in range(5):
        def env(j,r):return channels[(j+2*r+k)%5],costs[(2*j+3*r+2*k)%5]
        V,Q=dynamic(env)
        for j,r,b,n in product(range(2),range(1,7),range(4),range(11)):
            p=F(n,10)
            s=(j,r,b,p)
            totals['states']+=1
            plus,minus=features(*s,env)
            for a,ok in enumerate(valid(j,r,b)):
                if not ok:continue
                z=guard(a,j,r,b,plus,minus)
                assert valid(j,r,b)[z]
                delta=Q('optimal',z,*s)-Q('optimal',a,*s)
                assert delta>=0
                totals['local_actions']+=1
                totals['local_changes']+=int(z!=a)
                totals['local_strict']+=int(delta>0)
            direct=V('direct',*s)-V('base',*s)
            advantage=V('advantage',*s)-V('old',*s)
            assert direct>=0 and advantage>=0
            totals['direct_better']+=int(direct>0)
            totals['advantage_better']+=int(advantage>0)
            totals['patched_worse']+=int(V('patched',*s)<V('old',*s))
    def fail(j,r):
        if r==4:return channels[1],F(1,8)
        return channels[0],F(1,4)
    V,Q=dynamic(fail)
    s=1,4,3,F(4,5)
    vals={m:str(V(m,*s)) for m in ['optimal','base','direct','old','patched','advantage']}
    vals['local_gain']=str(Q('optimal',READ,*s)-Q('optimal',FIRE,*s))
    assert vals['local_gain']=='3/40' and vals['old']=='3/5' and vals['patched']=='17/40' and vals['advantage']=='3/5'
    print(json.dumps(dict(exact_grid=totals,strict_local_gain_closed_loop_loss=vals),sort_keys=True))
if __name__=='__main__':main()
