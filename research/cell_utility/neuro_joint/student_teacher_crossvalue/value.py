"""Upper and lower limits on total gains while both arms continue accumulating evidence."""
from collections import Counter
from fractions import Fraction as F
from functools import lru_cache
from hashlib import sha256
import json
from pathlib import Path
import sys
from time import perf_counter_ns,process_time_ns

HERE=Path(__file__).parent
FILES=("PLAN.md","__init__.py","value.py","test_value.py",
       "../student_teacher_crossblind/PLAN.md","../student_teacher_crosspool/PLAN.md")
HARD=90
PROB=1-F(3,4)**12
UNIT=F(2,25)
ZERO=(0,0,0,0)
EVENTS=((-1,1),(0,2),(1,3),(HARD,2))


def check(x):
    if not x:
        raise ArithmeticError("value certificate mismatch")


def active():
    states=Counter({0:1})
    weights=Counter()
    for t in range(10):
        if t%3==0:
            for z,c in states.items():
                weights[z]+=3*c*8**(9-t)
        nexts=Counter()
        for z,c in states.items():
            for value,w in EVENTS[:3]:
                nexts[z+value]+=w*c
        states=nexts
    return weights


COSTS=active()
SCALE=8**10


@lru_cache(30000)
def loss(a,b):
    # Expected number of misses due to not knowing this cue's sign, times SCALE.
    check(a>0 and b>=0)
    out=0
    for v,w in COSTS.items():
        x=a*3**max(0,v)
        y=b*3**max(0,-v)
        out+=w*(int(x<y)+int(x<=y))
    return out


def row(z):
    # Truth coordinates are (++--), target position 0. A negative coordinate
    # is a weak difference against the ground truth, HARD a conclusive sign.
    (a,b),(c,d),(e,f),(g,h)=[(1,0) if x==HARD else (3**max(0,x),3**max(0,-x)) for x in z]
    identity=a*c*e*g
    flipped=b*d*f*h
    # Allowed flips are {1,2}, {1,3} if keeping the target,
    # or {0,2}, {0,3}, all if changing the target.
    unchanged=identity+a*d*e*h
    opposite=b*c*e*h
    other=opposite+b*c*f*g
    return (loss(unchanged+a*d*f*g,other+flipped),
            loss(identity,other),loss(unchanged,opposite),loss(identity,opposite),
            loss(identity,flipped))


def integrate(states):
    weights=[0]*5
    for z,m in states.items():
        for j,cost in enumerate(row(z)):
            weights[j]+=m*cost
    a,b,c,d,e=(F(w,SCALE*sum(states.values())) for w in weights)
    # Condition on how many of the other three words are already known. Among
    # pairs, two cases leave one of each sign known and one case determines all signs.
    return dict(balanced=(a,(b+2*c)/3,2*d/3,0),partition=(e,0,0,0)),weights


def orders(single,max_k):
    live=Counter({ZERO:1})
    for k in range(max_k+1):
        if single and k:
            spread=Counter()
            for (z,_,_,_),count in live.items():
                for i in range(4):
                    spread[ZERO[:i]+(z,)+ZERO[i+1:]]+=count
            states=spread
        else:
            states=live
        check(sum(states.values())==((4*8**k if k else 1) if single else 32**k))
        yield k,states
        if k==max_k:
            break
        nexts=Counter()
        for z,mass in live.items():
            for j in range(1 if single else 4):
                for value,w in EVENTS:
                    y=HARD if HARD in (value,z[j]) else z[j]+value
                    nexts[z[:j]+(y,)+z[j+1:]]+=mass*w
        live=nexts


def path(stage,p):
    current=[F(1),F(0),F(0),F(0)]
    total=F(0)
    for h in range(1,129):
        nxt=[F(0)]*4
        for j,c in enumerate(current):
            seen=F(4-j,4)
            total+=c*seen*stage[j]
            nxt[j]+=c*(1-seen*p)
            if j+1<4:
                nxt[j+1]+=c*seen*p
        yield h,total
        current=nxt


def compare(base,paid,k):
    fee=UNIT*k
    gross_min=max(F(0),sum(base)-sum(paid)/PROB)
    gross_max=sum(base)/PROB-sum(paid)
    first_possible=guaranteed=None
    near={}
    if k and gross_max>fee:
        paths=[path(v,p) for v in (base,paid) for p in (F(1),PROB)]
        for first,second,third,last in zip(*paths,strict=True):
            h,low=first
            lower=max(F(0),low-last[1])-fee
            upper=second[1]-third[1]-fee
            check(lower<=upper)
            if upper>0 and first_possible is None:
                first_possible=h
                near["earliest_upper"]=upper
            if lower>0:
                guaranteed=h
                near["guaranteed_lower"]=lower
                break
            near["last_unproven_lower"]=lower
            if upper<=0:
                near["last_nonpositive_upper"]=upper
    decision=("no_purchase" if not k else "never" if gross_max<=fee
              else "profitable" if gross_min>fee else "not_resolved")
    return dict(loss_if_every_group_reveals=sum(paid),loss_bound=sum(paid)/PROB,
        min_gain=gross_min,max_gain=gross_max,min_net=gross_min-fee,max_net=gross_max-fee,
        result=decision,first_possible=first_possible,guaranteed_by=guaranteed,crossing=near)


def run():
    tick=process_time_ns(),perf_counter_ns()
    pins={k:sha256((HERE/k).read_bytes()).hexdigest() for k in FILES}
    baseline,_=integrate({ZERO:1})
    max_k=1+int(max(sum(v) for v in baseline.values())/(PROB*UNIT))
    check(12<=max_k<25)
    panels={}
    for key,single,end in (("one_group",True,12),("independent_groups",False,max_k)):
        answers={}
        for k,states in orders(single,end):
            stages,nums=integrate(states)
            outcomes={name:compare(baseline[name],s,k) for name,s in stages.items()}
            answers[k]=dict(states=len(states),numerators=nums,denominator=SCALE*sum(states.values()),
                            stages=stages,fee=UNIT*k,comparisons=outcomes)
        panels[key]=answers
    check(panels["one_group"][1]==panels["independent_groups"][1])
    ceiling=max(sum(v) for v in baseline.values())/PROB
    check(max_k*UNIT>ceiling)
    return dict(files=pins,confirmation=PROB,blocks=max_k,total_possible=ceiling,panels=panels),dict(
                total=[process_time_ns()-tick[0],perf_counter_ns()-tick[1]])


if __name__=="__main__":
    check(len(sys.argv)==2)
    report,times=run()
    with Path(sys.argv[1]).open("x") as f:
        print(json.dumps(times,sort_keys=True,indent=2),file=f)
    print(json.dumps(report,sort_keys=True,indent=2,default=str))
