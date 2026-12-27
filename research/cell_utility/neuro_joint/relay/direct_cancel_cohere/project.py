"""Exact two-sided Brier projection from public-key incidence and two bits."""
from fractions import Fraction as F
from itertools import product,combinations
from ..direct_repeated.study import check


def feasible(A,B,a,b):
    def states(keys):
        return (0,1,2) if keys else (0,)  # N, C, D
    def label(x,c):
        return 0 if x==2 else 2 if c or x==1 else 1
    check(A and B,"empty")
    return tuple(sorted({(label(max(z,x),a),label(max(z,y),b))
                        for z,x,y in product(states(A&B),states(A-B),states(B-A))}))


def member(edges,p):
    for subset in range(1,8):
        left = sum(p[i] for i in range(3) if subset>>i&1)
        right = sum(p[3+j] for j in {j for i,j in edges if subset>>i&1})
        if left>right:
            return False
    return True


def sub(a,b):
    return tuple(x-y for x,y in zip(a,b,strict=True))


def dot(a,b):
    return sum((x*y for x,y in zip(a,b,strict=True)),F(0))


def vertex(i,j):
    return tuple(F(k in (i,3+j)) for k in range(6))


def solve(system):
    n = len(system)
    for i in range(n):
        pivot = next((j for j in range(i,n) if system[j][i]),None)
        if pivot is None:
            return None
        system[i],system[pivot] = system[pivot],system[i]
        system[i] = [x/system[i][i] for x in system[i]]
        for j in range(n):
            if j!=i:
                scale = system[j][i]
                system[j] = [u-scale*v for u,v in zip(system[j],system[i],strict=True)]
    return tuple(row[-1] for row in system)


def projection(edges,p):
    check(min(p)>=0 and len(p)==6 and sum(p[:3])==sum(p[3:])==1,"prior")
    if member(edges,p):
        return p,F(0)
    vertices = tuple(vertex(i,j) for i,j in edges)
    for n in range(1,min(len(vertices),5)+1):
        for support in combinations(vertices,n):
            v = support[0]
            cols = [sub(x,v) for x in support[1:]]
            x = solve([[dot(a,b) for b in cols]+[dot(a,sub(p,v))] for a in cols])
            if x is None or any(t<0 for t in x) or sum(x)>1:
                continue
            weights = (1-sum(x),)+x
            q = tuple(sum(t*y[i] for t,y in zip(weights,support,strict=True)) for i in range(6))
            r = sub(q,p)
            if all(dot(r,sub(y,q))>=0 for y in vertices):
                check(member(edges,q),"feasible")
                return q,dot(r,r)
    raise ValueError("no projection witness")


def correct(left,right,p,q):
    edges = feasible(set(left.keys),set(right.keys),left.base,right.base)
    value,credit = projection(edges,p+q)
    return value[:3],value[3:],credit
