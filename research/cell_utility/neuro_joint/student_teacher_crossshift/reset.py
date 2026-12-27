"""Discount future benefits up to the first publicly declared, independent reset."""
from fractions import Fraction as F
from functools import lru_cache
from hashlib import sha256
import json
from math import comb
from pathlib import Path
import sys
from time import perf_counter_ns,process_time_ns

from ..student_teacher_crossvalue import refine as r

check=r.check
HERE=Path(__file__).parent
PAST=HERE.parent/"student_teacher_crossvalue"
GRID=2**16
RATES=(F(0),F(1,20),F(1,10),F(1,4),F(1,2),F(1))


def reading():
    prior=(PAST/"results.json").read_bytes()
    extra=(PAST/"refined.json").read_bytes()
    data,more=json.loads(prior),json.loads(extra)
    check(sha256(prior).hexdigest()==more["input"])
    return data,more,sha256(extra).hexdigest()


@lru_cache(65536)
def factors(m,beta,h):
    total=none=one=0
    for j in range(m+1):
        c=(-1)**j*comb(3,m)*comb(m,j)
        total+=c*r.series(beta*(1-(4-m+j)*r.P/4),h)[0]
        a,b=r.series(beta*(m-j*r.P)/4,h)
        none+=c*a
        one+=c*b*beta*(4-m)*(1-r.P)/4
    check(total>=none+one>=none>=0)
    return none,one,total-none


def interval(original,extra,key,k):
    a=original["panels"][key][str(k)]["stages"]["balanced"]
    b=extra["panels"][key]["results"][str(k)]["balanced"]["weak"]
    return tuple((F(x),F(y)) for x,y in zip(a[:3],b,strict=True))


@lru_cache(None)
def net_terms(base,warm):
    return tuple((a-c,b,d) for (a,b),(c,d) in zip(base,warm,strict=True))


def bounds(base,warm,k,jump,early,h=None):
    beta=1-jump
    low=high=0
    for m,(start,weak_before,weak_after) in enumerate(net_terms(base,warm)):
        empty,first,any_weak=factors(m,beta,h)
        low+=start*empty+weak_before*first-weak_after*any_weak
        high+=start*empty+weak_before*any_weak-weak_after*first
    scale=beta if early else 1
    fee=r.v.UNIT*k
    check(low<=high)
    return max(0,scale*low)-fee,scale*high-fee


def window(base,warm,k,jump,early):
    low,high=bounds(base,warm,k,jump,early)
    possible=guaranteed=None
    if high>0:
        for t in range(1,65):
            a,b=bounds(base,warm,k,jump,early,t)
            if b>0 and possible is None:
                possible=t
            if a>0:
                guaranteed=t
                break
    return dict(sign=(1 if low>0 else -1 if high<=0 else 0),
        worst_grid_net=low*1000000//1,best_grid_net=-((-high)*1000000//1),
        first_possible=possible,first_guaranteed=guaranteed)


def cutoff(base,warm,k,early):
    # Only the actual expectation must be monotone. Each positive lower or negative
    # upper endpoint certifies an interval by monotonicity of that actual expectation.
    if bounds(base,warm,k,F(0),early)[1]<=0:
        return "never"
    if bounds(base,warm,k,F(1),early)[0]>0:
        return "always"
    left,right=0,GRID
    for j in (0,1):
        a,b=0,GRID
        check(bounds(base,warm,k,F(0),early)[j]>0 and bounds(base,warm,k,F(1),early)[j]<=0)
        while b>a+1:
            m=(a+b)//2
            if bounds(base,warm,k,F(m,GRID),early)[j]>0:
                a=m
            else:
                b=m
        if j==0:
            left=a
        else:
            right=b
    check(left<right)
    return dict(profit_at=left,nonpositive_at=right)


def run():
    tick=process_time_ns(),perf_counter_ns()
    old,data,seal=reading()
    out={}
    for key,original in old["panels"].items():
        base=interval(old,data,key,0)
        groups={}
        for phase,early in (("before",True),("after",False)):
            group={}
            for k in range(1,len(original)):
                warm=interval(old,data,key,k)
                stable=data["panels"][key]["results"][str(k)]["balanced"]["net"]
                check(bounds(base,warm,k,F(0),early)==(F(stable["low"]),F(stable["high"])))
                group[k]=dict(threshold=cutoff(base,warm,k,early),
                    risk={str(rate):window(base,warm,k,rate,early) for rate in RATES})
            groups[phase]=group
        out[key]=groups
    report=dict(tight_source=seal,grid=GRID,net_grid=10**6,panels=out)
    return report,dict(total=[process_time_ns()-tick[0],perf_counter_ns()-tick[1]])


if __name__=="__main__":
    check(len(sys.argv)==2)
    data,times=run()
    with Path(sys.argv[1]).open("x") as f:
        print(json.dumps(times,sort_keys=True,indent=2),file=f)
    print(json.dumps(data,sort_keys=True,indent=2,default=str))
