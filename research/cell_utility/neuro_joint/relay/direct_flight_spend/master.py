"""Finite master LP with zero-right-hand-side constraints."""
from fractions import Fraction as F
from ..direct_flight.simulator import check
from ..direct_flight_obscured.matrix import dot
from ..direct_flight_uniform.integer import Matrix


def master(data,restrictions,D):
    """Rows are strategies and columns are laws plus priced count deviations."""
    n = len(data[0][0])
    k = len(restrictions)
    d = n+k
    lp = Matrix(d,D)
    for line in lp.table[n:]:
        line[-1] = 0
    coefficients = []
    for loss,excess in data:
        coefficients.append(tuple(1+x for x in loss)+tuple(sign*excess[h] for h,sign in restrictions))
    for i,line in enumerate(lp.table):
        col = [D*v[i] for v in coefficients]
        check(all(int(x)==x for x in col),"scaled spend entries")
        line[-1:-1] = list(map(int,col))
    lp.obj[-1:-1] = [-1]*len(data)
    while True:
        enter = min((j for j,v in enumerate(lp.obj[:-1]) if v<0),key=lp.rank,default=None)
        if enter is None:
            break
        pivot = min((j for j,line in enumerate(lp.table) if line[enter]>0),
                    key=lambda j:(F(lp.table[j][-1],lp.table[j][enter]),lp.rank(lp.basis[j])))
        lp.pivot(pivot,enter)
    total = lp.obj[-1]
    check(total>0,"feasible seed")
    goal = F(lp.unit,total*D)-1
    dual = tuple(F(v,total) for v in lp.obj[:d])
    law = dual[:n]
    signed = [F(0)]*n
    for (h,sign),mass in zip(restrictions,dual[n:],strict=True):
        signed[h] += mass*sign
    action = [F(0)]*len(data)
    for i,j in enumerate(lp.basis):
        if j>=d:
            action[j-d] = F(lp.table[i][-1],total)
    check(sum(law)==sum(action)==1 and min(action)>=0 and min(dual)>=0,"restricted mixtures")
    row = [dot(col,action) for col in zip(*coefficients,strict=True)]
    check(max(row[:n])==goal+1 and all(x<=0 for x in row[n:]),"restricted feasible")
    check(min(dot(c,dual) for c in coefficients)==goal+1,"restricted prices")
    return goal,tuple(action),law,tuple(signed),lp.turns


def enforce(data,D,equality,restrictions):
    turns = 0
    while True:
        cost,action,law,price,n = master(data,restrictions,D)
        turns += n
        gaps = tuple(dot(col,action) for col in zip(*(x for _,x in data),strict=True))
        signs = (1,-1) if equality else (1,)
        diff,h,s = max((x*sign,j,sign) for j,x in enumerate(gaps) for sign in signs)
        if diff<=0:
            return cost,action,law,price,turns
        check((h,s) not in restrictions,"new violated count")
        restrictions.append((h,s))
