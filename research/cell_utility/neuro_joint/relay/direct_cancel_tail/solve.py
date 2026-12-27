"""Optimize the next two observations without reading the actual statuses."""
from dataclasses import dataclass
from fractions import Fraction as F
from ..direct_repeated.study import check
from ..direct_cancel_value.value import gains,posterior

METHODS = ("none","one","greedy","order","pair","adaptive")


@dataclass(frozen=True)
class Choice:
    first: int|None = None
    normal: int|None = None
    cancel: int|None = None
    value: F = F(0)


def preferred(values):
    key,v = None,F(0)
    for j,g in values.items():
        if g>v:
            key,v = j,g
    return key,v


def optimize(base,legs,price):
    check(legs and price>=0,"problem")
    answers = {m:Choice() for m in METHODS}
    net = {i:v-price for i,v in enumerate(gains(base,legs))}
    first,v = preferred(net)
    answers["one"] = Choice(first,value=v)
    if len(legs)==1:
        return {m:(answers["none"] if m=="none" else answers["one"]) for m in METHODS}

    def offer(method,action):
        # Iteration order preserves the cheaper zero-step option and earliest ties.
        if action.value>answers[method].value:
            answers[method] = action

    for i,(d,n,c) in enumerate(legs):
        rest = legs[:i]+legs[i+1:]
        others = [j for j in net if j!=i]
        x = dict(zip(others,(v-price for v in gains(base,rest)),strict=True))
        y = dict(zip(others,(v-price for v in gains(True,rest)),strict=True))
        left,a = preferred(x)
        right,b = preferred(y)
        option = Choice(i,left,right,net[i]+n*a+c*b)
        offer("adaptive",option)
        if i==first:
            answers["greedy"] = option
        offer("order",Choice(i,value=net[i]))
        offer("pair",Choice(i,value=net[i]))
        for j in others:
            offer("order",Choice(i,j,j,net[i]+n*x[j]+c*y[j]))
            offer("pair",Choice(i,j if x[j]>0 else None,j if y[j]>0 else None,
                                net[i]+n*max(F(0),x[j])+c*max(F(0),y[j])))
    check(answers["adaptive"].value>=answers["pair"].value>=answers["order"].value>=v,"ordering")
    check(answers["adaptive"].value>=answers["greedy"].value>=v,"greedy")
    if base or len(legs)<=2:
        check(answers["adaptive"].value==answers["pair"].value,"no branch information")
    return answers


def run(base,legs,action,query):
    """The only physical status reads in the policy are the requested ones."""
    path = []
    first = action.first
    if first is not None:
        v = query(first)
        check(v in (0,1,2),"status")
        path.append((first,v))
        j = (None,action.normal,action.cancel)[v]
        if j is not None:
            check(j!=first,"duplicate")
            z = query(j)
            check(z in (0,1,2),"status")
            path.append((j,z))
    asked = {i for i,status in path}
    values = {status for i,status in path}
    observed = 0 if 0 in values else 2 if 2 in values else 1
    unasked = tuple(v for i,v in enumerate(legs) if i not in asked)
    return tuple(path),posterior(base,unasked,observed)
