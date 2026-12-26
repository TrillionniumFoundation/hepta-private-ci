"""Condition on the independent gate coin. See only purchased outcomes."""
from collections import defaultdict
from fractions import Fraction as F
from functools import lru_cache
from math import comb
from ..direct_flight.simulator import check
from ..direct_flight_margin.codec import step,pack,receive,confirm,width

PERIODS = (1,2,3,4,6,8,12,16)
RULES = ("none","latch","edit")+PERIODS
H = F(1,2)


def initial(rule):
    return 1 if rule=="edit" else -1 if rule=="none" else 0


def wait(rule,state):
    if rule=="edit":
        return 0 if state else -1
    return state


def eligible(rule,state,z):
    # API receives None when the policy makes no purchase.
    w = wait(rule,state)
    if w:
        check(z is None,"declined outcome invisible")
        return state if w<0 else state-1
    check(z in (0,1),"paid status")
    if rule=="edit":
        return step(state,z)
    if z:
        return 0
    return -1 if rule=="latch" else rule-1


def charges(period):
    check(1<=period<=128 and width(period)==1,"one field")
    for s in range(period):
        for e in (False,True):
            code = pack(s,e,period)
            index,bit = receive(code,period)
            confirm(code,pack(index,bit,period))
            check(s==index and e==bit,"counter handoff")
    return 2


def upper(n,d):
    # n is an upper bound on possible eligible opportunities.
    return 5*(2+F(2*n,d+1))+4*(d-1)


def chosen(n):
    return min(PERIODS,key=lambda d:upper(n,d))


def lower(k):
    if not k:
        return F(0),0,0
    # For each block count use the largest feasible block length.
    return max((F(7*b*(k//b),14*b+4*(k//b)),b,k//b) for b in range(1,k+1))


@lru_cache(None)
def occupancy(rule,k,cut,start):
    # start=False is independent to persistent. cut counts candidates.
    check(0<=cut<=k,"change")
    state = {initial(rule):1}
    denominator = 1
    profile = []
    for j in range(k+1):
        check(sum(state.values())==denominator,"state mass")
        if j==cut:
            available = defaultdict(F)
            for s,n in state.items():
                available[wait(rule,s)] += F(n,denominator)
        if j==k:
            break
        persistent = start if j<cut else not start
        activated = 0
        after = defaultdict(int)
        for s,n in state.items():
            after[s] += 2*n   # no open gate
            if wait(rule,s):
                after[eligible(rule,s,None)] += 2*n
                continue
            activated += n
            after[eligible(rule,s,1)] += n*(1+persistent)
            if not persistent:
                after[eligible(rule,s,0)] += n
        profile.append((persistent,F(activated,2*denominator)))
        state,denominator = after,4*denominator
    return tuple(profile),tuple(sorted(available.items()))


@lru_cache(None)
def first(k,waiting):
    # Conditional on the state before the first persistent position.
    mass = [F(0)]*k
    for w,weight in waiting:
        if w>=0:
            for j in range(w,k):
                mass[j] += weight*F(comb(j,w),1<<(j+1))
    check(0<=sum(mass)<=1-F(1,1<<k),"first chance")
    return tuple(mass)


def advance(info,indices,boundary):
    # Delays count deployments, candidates and actual open gates.
    k = len(indices)
    chance = first(k,info)
    hit = sum(chance,F(0))
    no_gate = F(1,1<<k)
    result = [hit,no_gate,1-hit-no_gate,None,None,None]
    if hit:
        result[3] = sum(q*(i-boundary+1) for q,i in zip(chance,indices,strict=True))/hit
        result[4] = sum(q*(j+1) for j,q in enumerate(chance))/hit
        result[5] = sum(q*(w+1)*sum(first(k,((w,F(1)),))) for w,q in info if w>=0)/hit
    return result


@lru_cache(None)
def metric(prices,rule,cut,start):
    visits,waiting = occupancy(rule,len(prices),cut,start)
    attempts = gained = regret = missed = known = F(0)
    for (persistent,a),y in zip(visits,prices,strict=True):
        attempts += a
        if persistent:
            missed += H-a
            known += H*(y-11)
            regret += (H-a)*(y-11)
            gained += a*(y-11)
        else:
            regret += a*(11-H*y)
            gained += a*(H*y-11)
    check(regret>=0 and known==gained+regret,"law-aware oracle")
    if rule in PERIODS:
        check(regret<=upper(len(prices),rule),"conservative upper")
    return (attempts,gained,missed,regret,known),waiting
