"""Exact checks of primal and dual rational witnesses on ordered draws."""
from fractions import Fraction as F
from functools import lru_cache
from ..direct_repeated.study import check
from ..direct_cancel_cells.model import LABELS,loss
from ..direct_cancel_dual.bound import UNIT,probability,truth

Z = (1,2)
SIGNALS = ((1,),(2,),(1,1),(1,2),(2,1),(2,2))


@lru_cache(maxsize=None)
def counts(m):
    check(m>=2,"distinct draws")
    return tuple((d,n,m-d-n) for d in range(m+1) for n in range(m+1-d))


@lru_cache(maxsize=None)
def matrix(m):
    def row(v):
        return (F(v[1],m),F(v[2],m),
                *(F(v[i]*(v[j]-(i==j)),m*(m-1)) for i in Z for j in Z))
    return tuple(row(v) for v in counts(m))


def payoff(prior,base,m,p,policy):
    chance,forecast = policy
    check(all(len(q)==3 and probability(q) for q in forecast) and len(forecast)==6,"signals")
    check(len(chance)==2 and all(type(x) is F and 0<=x<=1 for x in chance),"continuation")
    a,b = chance
    freq = (1-a,1-b,a,a,b,b)
    risks = [[loss(f,y)*t for f,t in zip(forecast,freq)] for y in LABELS]
    baseline = [loss(prior,y)-p for y in LABELS]
    for v,s in zip(counts(m),matrix(m)):
        y = truth(base,v)
        yield baseline[y]-p*(a*s[0]+b*s[1])-sum(r*x for r,x in zip(risks[y],s))


@lru_cache(maxsize=None)
def ordered(m,row):
    """Integrate over ordered distinct indices rather than direct count formula."""
    assignment = [z for z in range(3) for _ in range(row[z])]
    weights = [F(0)]*6
    for i,z in enumerate(assignment):
        if z==0:
            continue
        weights[z-1] += F(1,m)
        for j,w in enumerate(assignment):
            if i!=j and w!=0:
                weights[2*z+w-1] += F(1,m*(m-1))
    return tuple(weights)


def independent(prior,base,m,p,policy):
    chance,forecast = policy
    risks = {y:[loss(q,y) for q in forecast] for y in LABELS}
    for v in counts(m):
        y = LABELS[truth(base,v)]
        s = ordered(m,v)
        calls = 1
        value = loss(prior,y)
        for j in (0,1):
            a = chance[j]
            calls += s[j]*a
            value -= s[j]*(1-a)*risks[y][j]
            for z in (2+2*j,3+2*j):
                value -= s[z]*a*risks[y][z]
        yield value-p*calls


def response(prior,base,m,p,weights,required):
    check(probability(weights) and len(weights)==len(counts(m)),"mixture")
    masses = [[F(0)]*3 for _ in range(6)]
    value = -p
    for weight,v,s in zip(weights,counts(m),matrix(m)):
        if not weight:
            continue
        y = truth(base,v)
        value += weight*loss(prior,LABELS[y])
        for j,t in enumerate(s):
            masses[j][y] += weight*t
    forecasts = tuple(tuple(t/sum(row) for t in row) if sum(row) else prior for row in masses)
    costs = tuple(sum(row)-sum(t*t for t in row)/sum(row) if sum(row) else F(0) for row in masses)
    action = []
    for j in (0,1):
        stop = costs[j]
        go = p*sum(masses[j])+costs[2+2*j]+costs[3+2*j]
        follow = required or go<stop
        action.append(F(int(follow)))
        value -= go if follow else stop
    bayes = independent(prior,base,m,p,(tuple(action),forecasts))
    check(value==sum(w*v for w,v in zip(weights,bayes)),"upper verification")
    return value,(tuple(action),forecasts)


def upper(prior,base,m,p,weights,required):
    return response(prior,base,m,p,weights,required)[0]


def verify(prior,base,m,p,policy,weights,required):
    check(probability(prior) and p>=0,"problem")
    if required:
        check(policy[0]==(1,1),"required")
    vector = tuple(payoff(prior,base,m,p,policy))
    check(vector==tuple(independent(prior,base,m,p,policy)),"lower verification")
    high = upper(prior,base,m,p,weights,required)
    check(min(vector)<=high,"duality")
    return min(vector),high
