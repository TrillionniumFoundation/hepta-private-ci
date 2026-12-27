"""Uniform one-leg purchases with exact rational certificates."""
from fractions import Fraction as F
from functools import lru_cache
from ..direct_repeated.study import check
from ..direct_cancel_cells.model import LABELS,loss
from ..direct_cancel_guard.guard import feasible,project,minimum

GRID = 2**20
RULES = ("path","uniform","face","early")


def transfer(prior,allowed,delta):
    check(0 in allowed and len(allowed)>=2 and 0<=delta<=prior[0],"mass")
    return tuple(p-delta if i==0 else p+delta/(len(allowed)-1) if i in allowed else p
                 for i,p in enumerate(prior))


def terms(prior,allowed,m,delta):
    a = F(len(allowed),len(allowed)-1)
    q = prior[0]
    no = a*delta*(2*q-delta)
    fail = -a*delta*(2*(1-q)+delta)
    hit = loss(prior,LABELS[0])
    one = (hit+(m-1)*fail)/m
    return no,one


@lru_cache(maxsize=256)
def best(prior,allowed,m,grid=GRID):
    """Cache only algebraic results on probability vectors, no empirical feedback."""
    check(m>1 and grid>=1 and project(prior,allowed)[0]==prior,"problem")
    if prior[0]==0:
        return F(0),F(0)
    lo,hi = 0,grid
    while hi-lo>1:
        j = (lo+hi)//2
        left,right = terms(prior,allowed,m,prior[0]*j/grid)
        if left<right:
            lo = j
        else:
            hi = j
    candidates = [prior[0]*j/grid for j in (lo,hi)]
    options = [(min(terms(prior,allowed,m,d)),d) for d in candidates]
    return max(options,key=lambda t:t[0])


def offer(prior,base,m,price,rule):
    check(rule in RULES and price>=0,"policy")
    allowed = feasible(base,m,())
    if m==1 or rule=="path":
        gain = minimum(prior,allowed,m,1,price)
        return gain>0,F(0),gain
    gross,delta = best(prior,allowed,m)
    buy = gross>price
    return buy,delta,(max(F(0),gross-price) if rule!="early" else None)


def after(prior,base,m,rule,delta,value):
    if value is None:
        return prior
    options = feasible(base,m,((0,value),))
    if len(options)==1:
        return project(prior,options)[0]
    check(rule!="path","unresolved path query")
    candidate = transfer(prior,feasible(base,m,()),delta)
    return candidate if rule=="uniform" else project(candidate,options)[0]
