"""Constructive partial-identification tests. Values are ex ante, independent of the deployment choice."""
from fractions import Fraction as F
from pathlib import Path
from itertools import accumulate
import json,sys
ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT))
from id_gate import gap,norm,inner,check,EPS,decide,bounds,Y
from id_plan import BASE,GOOD,BAD
def rough(empirical,observed):
    # observed is a known *lower bound* on population overlap, not a realised action count.
    l,u=empirical
    return tuple(observed*x for x in l),tuple(1-observed+observed*y for y in u)
def delta(p,q):
    return [v/3 for v in gap(p,q)]
def ends(t):return (t,F(0),F(0),F(0),1-t)
def point(p):
    cdf=list(accumulate(p))[:-1]
    return cdf,cdf
def hidden():
    counts=[[2560,0,0,0,1536],[1536,0,0,0,2560]]
    s,z=decide(*counts)
    p,q=map(norm,counts)
    good=delta(ends(F(13,16)),ends(F(3,16)))
    bad=delta(ends(F(5,16)),ends(F(11,16)))
    check(s['either'] and good[0]>0>bad[1],'selection bias')
    bounds_by_arm=[bounds(rough(point(y),F(1,2))) for y in (p,q)]
    a,b=bounds_by_arm
    low=delta(a[1],b[0]);high=delta(a[0],b[1])
    check(low==bad and high==good,'sharp overlap')
    finite=[bounds(rough(band,F(1,2))) for band in z['cut']]
    check(delta(finite[0][1],finite[1][0])[0]<0,'abstain')
    return dict(visible=counts,naive=s,visible_gap=delta(p,q),best_world=good,worst_world=bad,
                partial_interval=[low[0],high[1]])
def no_support():
    old=norm(BASE)
    one=delta(old,norm(GOOD));two=delta(old,norm(BAD))
    need,evidence=decide(BASE,[0]*5)
    check(one[0]>0>two[1] and not any(need.values()),'missing data')
    # Same event-conditional law, different event rate.
    def rate(x):return (x,0,0,1-x,0)
    better,worse=delta(old,rate(F(1,10))),delta(old,rate(F(9,10)))
    check(better[0]>0>worse[1],'need no-event opportunities')
    return dict(missing=[one,two],event_only=[better,worse])
def tail():
    chance=F(1,10**6)
    unseen=(F(0),F(0),F(0),F(0),F(1))
    prior=(0,0,0,1,0)
    b=inner(prior)
    a=inner((chance,1-chance),(-1000,0),fee=EPS)
    naive=delta(prior,unseen)
    actual=[(a[0]-b[1])/3,(a[1]-b[0])/3]
    check(naive[0]>0>actual[1],'tail risk')
    return dict(if_unseen=naive,actual=actual,no_tail_probability_at_least=1-8192*chance)
def fee_witness():
    z=[[2,3,4,7,0],[1,2,4,9,0]]
    d,evidence=decide(*z)
    check(d['charged'] and not d['either'],'wrong empirical switch')
    return dict(data=z,empirical_after_fee=delta(*map(norm,z)),decision=d)
if __name__=='__main__':print(json.dumps(dict(missing=no_support(),confounding=hidden(),
            rare=tail(),finite=fee_witness()),default=str,sort_keys=True,indent=1))
