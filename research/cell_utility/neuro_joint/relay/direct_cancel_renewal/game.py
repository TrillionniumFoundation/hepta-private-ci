"""Finite count worlds with explicit conditional constraints."""
from fractions import Fraction as F
from ..direct_repeated.study import check
from ..direct_cancel_cells.model import loss,LABELS
from ..direct_cancel_dual.bound import UNIT,truth,probability
from ..direct_cancel_pair.bound import independent,matrix,counts
from ..direct_cancel_prefix.refuse import branch


def rows(prior,base,m,p,B,rates):
    result = []
    for v,s in zip(counts(m),matrix(m)):
        y = truth(base,v)
        b = loss(prior,LABELS[y])-p
        for i in range(2):
            b -= s[i]*(p if rates[i] else loss(B[i],LABELS[y]))
        weights = tuple(x*rates[j//2] for j,x in enumerate(s[2:]))
        result.append((b,weights,y))
    size = len(result)
    r = m-1
    for i,active in enumerate(rates):
        if active:
            for d in range(r+1):
                for n in range(r+1-d):
                    v = (d,n,r-d-n)
                    y = truth(base or i==1,v)
                    weights = [F(0)]*4
                    weights[2*i:2*i+2] = [F(v[1],r),F(v[2],r)]
                    result.append((loss(B[i],LABELS[y])-p,tuple(weights),y))
    return tuple(result),size


def scores(game,terminal):
    check(len(terminal)==4 and all(probability(t) and len(t)==3 for t in terminal),"rows")
    costs = tuple(tuple(loss(v,y) for v in terminal) for y in LABELS)
    return tuple(b-sum(k*x for k,x in zip(weights,costs[y])) for b,weights,y in game)


def upper(game,size,w):
    check(len(w)==len(game) and probability(w[:size]) and all(x>=0 for x in w),"dual")
    cells = [[F(0)]*3 for _ in range(4)]
    bound = F(0)
    for mass,(constant,coeff,y) in zip(w,game):
        if mass:
            bound += mass*constant
            for row,t in zip(cells,coeff):
                row[y] += mass*t
    bayes = []
    for row in cells:
        weight = sum(row)
        if weight:
            bound -= weight-sum(x*x for x in row)/weight
            bayes.append(tuple(x/weight for x in row))
        else:
            bayes.append(UNIT[0])
    check(bound==sum(k*x for k,x in zip(w,scores(game,bayes))),"Bayes")
    return bound


def verify(prior,base,m,p,B,rates,game,size,terminal):
    expected = scores(game,terminal)
    actual = list(independent(prior,base,m,p,(rates,B+terminal)))
    for i,active in enumerate(rates):
        if active:
            candidate = (UNIT[0],)+terminal[2*i:2*i+2]
            actual.extend(branch(base or i==1,m-1,B[i],p,candidate).values())
    check(tuple(actual)==expected and all(x>0 for x in expected[size:]),"primal")
    return min(expected[:size])
