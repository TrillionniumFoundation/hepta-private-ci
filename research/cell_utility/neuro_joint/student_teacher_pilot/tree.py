"""One-bit pilot trees. Rewards and costs are numbers of panels in a fixed epoch."""
from fractions import Fraction as Q
from itertools import product

EPOCH=64
LAST=16
SCALE=10**15
LEVEL=Q(1,20)
LOCAL="L"
TEST="T"
DEPLOY="A"


def check(value):
    if not value:
        raise ArithmeticError("invalid one-bit tree")


def validate(policy):
    check(1<=len(policy)<=LAST+1)
    for n,row in enumerate(policy):
        check(len(row)==n+1 and all(v in (LOCAL,DEPLOY,TEST) for v in row))
    check(TEST not in policy[-1])


def fixed(limit,threshold):
    check(0<=limit<=LAST and 0<=threshold<=limit+1)
    return tuple(TEST*(t+1) for t in range(limit))+(LOCAL*threshold+DEPLOY*(limit+1-threshold),)


def decision(policy,bits):
    count=0
    for i,row in enumerate(policy):
        action=row[count]
        if action==DEPLOY:
            return (1,EPOCH-i,EPOCH)
        if action==LOCAL:
            return (0,0,i)
        count+=bits[i]
    raise ArithmeticError("unresolved")


def monotone(policy):
    validate(policy)
    depth=len(policy)-1
    decisions=[decision(policy,bits) for bits in product((0,1),repeat=depth)]
    edges=0
    for j,current in enumerate(decisions):
        for b in range(depth):
            bit=1<<b
            if j&bit:
                continue
            other=decisions[j+bit]
            check(current[0]<=other[0] and current[1]<=other[1] and current[2]<=other[2])
            edges+=1
    return dict(paths=len(decisions),pairs=edges)


def moments(policy,values):
    validate(policy)
    depth=len(policy)-1
    check(all(isinstance(v,int) and 0<=v<=SCALE for v in values) and len(values)>=depth)
    normal=SCALE**depth
    pending=[1]
    total=0
    frequency=[]
    for t,row in enumerate(policy):
        next_=[0]*(t+2)
        stops=[0,0]
        for k,action in enumerate(row):
            m=pending[k]
            if action==TEST:
                next_[k]+=m*(SCALE-values[t])
                next_[k+1]+=m*values[t]
            else:
                stops[int(action==DEPLOY)]+=m*SCALE**(depth-t)
        total+=sum(stops)
        frequency.append(stops)
        pending=next_
    check(total==normal and sum(pending)==0)
    deploy=sum(a for r,a in frequency)
    trials=sum(t*(r+a) for t,(r,a) in enumerate(frequency))
    live=sum((EPOCH-t)*a for t,(r,a) in enumerate(frequency))
    return dict(declare=Q(deploy,normal),active=Q(live,normal),pilot=Q(trials,normal),
                sent=Q(trials+live,normal),positive=tuple(Q(a,normal) for r,a in frequency))


def summary(policy,p):
    return moments(policy,[p]*LAST)


def optimize(positive,negative,penalty,limit=LAST):
    # Work per history, with common scaling SCALE**limit * penalty.denominator.
    check(0<negative<positive<SCALE and 0<=penalty and 0<=limit<=LAST)
    num,den=penalty.numerator,penalty.denominator
    values=[]
    history=[]
    for t in range(limit,-1,-1):
        row=[]
        actions=[]
        for k in range(t+1):
            gain=positive**k*(SCALE-positive)**(t-k)
            loss=negative**k*(SCALE-negative)**(t-k)
            unit=SCALE**(limit-t)
            accept=((EPOCH-t)*(gain-loss)*den-loss*num)*unit
            choices=[(0,LOCAL)]
            if t<limit:
                choices.append((values[k]+values[k+1]-loss*den*unit,TEST))
            choices.append((accept,DEPLOY))
            value,action=max(choices,key=lambda pair:pair[0])
            row.append(value)
            actions.append(action)
        history.append("".join(actions))
        values=row
    policy=tuple(reversed(history))
    check(len(values)==1)
    return policy,Q(values[0],SCALE**limit*den)


def evaluate(positive,negative,penalty,limit=LAST):
    policy,value=optimize(positive,negative,penalty,limit)
    hit=summary(policy,positive)
    ref=summary(policy,negative)
    objective=hit["active"]-ref["sent"]
    check(value==objective-penalty*ref["declare"])
    return dict(policy=policy,value=value,objective=objective,penalty=penalty,cost=ref["declare"])


def search(positive,negative,rounds=48):
    baseline=evaluate(positive,negative,Q(0))
    if baseline["cost"]<=LEVEL:
        return baseline,baseline,Q(0)
    low=baseline
    high=evaluate(positive,negative,Q(1))
    while high["cost"]>LEVEL:
        low=high
        high=evaluate(positive,negative,high["penalty"]*2)
    for _ in range(rounds):
        mid=evaluate(positive,negative,(high["penalty"]+low["penalty"])/2)
        check(high["cost"]<=mid["cost"]<=low["cost"])
        if mid["cost"]>LEVEL:
            low=mid
        else:
            high=mid
    ratio=(LEVEL-high["cost"])/(low["cost"]-high["cost"])
    check(0<=ratio<1 and ratio*low["cost"]+(1-ratio)*high["cost"]==LEVEL)
    return low,high,ratio
