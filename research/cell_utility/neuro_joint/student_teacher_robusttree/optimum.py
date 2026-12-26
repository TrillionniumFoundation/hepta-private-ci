"""Deterministic minimax incremental fees. Float solvers propose assignments, integer duals verify."""
from bisect import bisect_left
from collections import Counter
from fractions import Fraction as F
from functools import lru_cache

import numpy as np
from scipy.optimize import linear_sum_assignment

from ..student_teacher_treeroute import bounds as b
from prefix import root

check=b.check


def levels(n):
    return tuple(b.depth(i+1) for i in range(n))


def counts(columns):
    return tuple(columns.count(x) for x in range(1,max(columns)+1))


def prove(cost,allowed,assigned,capacity):
    """Reconstruct integer assignment duals by shortest paths between depth bins."""
    groups=range(len(capacity))
    check(tuple(Counter(assigned)[k] for k in groups)==capacity)
    check(all(row[k] for k,row in zip(assigned,allowed,strict=True)))
    # v_j - v_a(i) <= C_ij - C_i,a(i). Zero potentials plus at most d-1 edge relaxations.
    prices=[0]*len(capacity)
    for _ in range(len(capacity)-1):
        old=prices.copy()
        for row,choices,k in zip(cost,allowed,assigned,strict=True):
            offset=old[k]-row[k]
            for j in groups:
                if choices[j]:
                    prices[j]=min(prices[j],offset+row[j])
    income=[row[k]-prices[k] for row,k in zip(cost,assigned,strict=True)]
    for pay,row,choices in zip(income,cost,allowed,strict=True):
        check(all(pay+prices[j]<=row[j] for j in groups if choices[j]))
    value=sum(income)+sum(v*k for v,k in zip(prices,capacity,strict=True))
    check(value==sum(row[k] for row,k in zip(cost,assigned,strict=True)))
    return value


def arrange(cost,allowed,columns):
    matrix=np.where(allowed,cost,np.inf)[:,columns]
    ids,slots=linear_sum_assignment(matrix)
    check(ids.tolist()==list(range(len(cost))))
    assigned=tuple(columns[v] for v in slots.tolist())
    return prove(cost,allowed,assigned,counts(tuple(x+1 for x in columns)))


def canonical(cost,allowed,capacity):
    """Independent exact dynamic program, breaking all assignment ties in original owner order."""
    length=len(cost)
    @lru_cache(None)
    def visit(left):
        i=length-sum(left)
        if i==length:
            return 0,()
        options=[]
        for j,x in enumerate(left):
            if x and allowed[i][j]:
                tail=visit(left[:j]+(x-1,)+left[j+1:])
                if tail is not None:
                    options.append((tail[0]+cost[i][j],(j,)+tail[1]))
        return min(options) if options else None
    total,assigned=visit(capacity)
    check(total==prove(cost,allowed,assigned,capacity))
    order=tuple(sorted(range(1,length+1),key=lambda i:assigned[i-1]))
    return total,order


def values(batch,order):
    target=b.profile(order)
    return tuple(pay*(target[i]-b.depth(i)) for i,pay in batch)


def direct(loss,radius):
    worst,_=b.worst([-v for v in loss],radius)
    return -len(loss)*worst


def matrix(origin,per_owner):
    """Each row covers one holder, columns cover eligible depths."""
    options=[]
    for i,prev in enumerate(origin):
        row=[]
        for h in range(1,max(origin)+1):
            values=sorted((h-prev)*u for u in per_owner[i+1])
            prefix=[0]
            for v in values:
                prefix.append(prefix[-1]+v)
            row.append((values,prefix))
        options.append(row)
    return options


def instance(table,t,m):
    prices=[]
    allowed=[]
    for row in table:
        current=[]
        ok=[]
        for ev,prefix in row:
            j=bisect_left(ev,t)
            current.append(t*j+prefix[-1]-prefix[j])
            ok.append(ev[-1]<=m)
        prices.append(current)
        allowed.append(ok)
    return prices,allowed


def scan(batch):
    inventory=Counter(i for i,pay in batch)
    n=len(inventory)
    check(set(inventory)==set(range(1,n+1)) and all(type(pay)==int and pay>0 for _,pay in batch))
    origin=levels(n)
    columns=tuple(x-1 for x in origin)
    table=matrix(origin,{k:[v for i,v in batch if i==k] for k in inventory})
    lows=sorted({v for row in table for vals,prefix in row for v in vals if v<0})
    highs=sorted({vals[-1] for row in table for vals,prefix in row if vals[-1]>0})
    maxima={m:instance(table,0,m)[1] for m in highs}
    trials=[]
    best={}
    for t in lows:
        cost,_=instance(table,t,0)
        for m in highs:
            value=arrange(cost,maxima[m],columns)
            trials.append(value)
            if value<0:
                slope=len(batch)*(m-t)
                key=(value,m,t)
                if slope not in best or key<best[slope]:
                    best[slope]=key
    # Use the lower envelope. Each next winning line has smaller slope as radius increases.
    hull=[]
    for slope in sorted(best,reverse=True):
        value,m,t=best[slope]
        while hull:
            cut=F(value-hull[-1][0],hull[-1][1]-slope)
            if cut>hull[-1][4]:
                break
            hull.pop()
        where=cut if hull else F(0)
        hull.append((value,slope,m,t,where))
    result=[]
    for value,slope,m,t,where in hull:
        if where>1 or value+slope*where>=0:
            continue
        cost,allowed=instance(table,t,m)
        total,order=canonical(cost,allowed,counts(origin))
        check(total==value and direct(values(batch,order),where)==value+slope*where)
        result.append((value,slope,m,t,order,where))
    check(all(old[-1]<new[-1] for old,new in zip(result,result[1:])))
    return result,dict(thresholds=len(lows),maxima=len(highs),dual_checks=len(trials),
                      trace=root([lows,highs,trials]),beneficial=sum(v<0 for v in trials))


def choose(batch,front,radius,repeats,charge):
    check(F(0)<=radius<=F(1) and repeats>=1 and charge>=0)
    identity=tuple(range(1,len({i for i,pay in batch})+1))
    candidates=[(F(0),0,identity)]
    for value,slope,m,t,order,where in front:
        candidates.append((repeats*(value+slope*radius)+charge,slope,order))
    optimum,_,order=min(candidates)
    actual=direct(values(batch,order),radius)*repeats+(charge if order!=identity else 0)
    check(optimum==actual)
    return optimum,order


def crossing(front,repeats,charge):
    return max([F(0)]+[F(-repeats*v-charge,repeats*s) for v,s,*_ in front])


def discrete(radius,n):
    check(F(0)<=radius<=1 and n>0)
    return F(radius*n//1,n)
