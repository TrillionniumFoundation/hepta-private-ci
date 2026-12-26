"""Exact separation oracle and saddle point over unknown reply laws."""
from dataclasses import dataclass
from fractions import Fraction as F
from itertools import combinations,product
from math import lcm
from ..direct_flight.simulator import check
from ..direct_flight_belief.tree import mass,UNIT

LAWS = ("p2","persistent","spread","load")
N = len(LAWS)
WIDTH = 4
ZERO = (0,)*N
PRIORS = tuple(tuple(int(i==j) for i in range(N)) for j in range(N))


def weights(rows,bits,cut):
    base = tuple(int(row[3]>=cut) for row in rows)
    m = sum(bits==z for z in (base,tuple(1-x for x in base)))*(UNIT//2)
    return (*(mass(rows,bits,law) for law in LAWS[:-1]),m)


def scenarios(rows,cut):
    check(len(rows)<=WIDTH and cut in (12,15),"envelope")
    total = [0]*N
    for bits in product((0,1),repeat=len(rows)):
        m = weights(rows,bits,cut)
        for i,value in enumerate(m):
            total[i] += value
        yield rows,bits,m
    check(total==[UNIT]*N,"mass")


def symbol(t,size,reply,previous,clock):
    check(1<=t<=143 and t%12 and size in (3,6) and reply==2,"narrow")
    check(previous in (0,1,2),"past status")
    return 6*(t if clock else 0)+2*previous+int(size==6)


def dot(x,y):
    return sum(a*b for a,b in zip(x,y,strict=True))


def subtract(x,y):
    return tuple(a-b for a,b in zip(x,y,strict=True))


def add(x,y):
    return tuple(a+b for a,b in zip(x,y,strict=True))


@dataclass
class Node:
    path:tuple
    immediate:tuple
    skip:tuple
    probe:tuple


def partition(samples,clock,path=(),asked=False):
    j = len(path)
    groups = {}
    for rows,bits,m in samples:
        if j<len(rows):
            prev = bits[j-1]+1 if asked else 0
            key = symbol(*rows[j][:3],prev,clock)
            groups.setdefault(key,[]).append((rows,bits,m))
    nodes = []
    for key,items in sorted(groups.items()):
        now = path+(key,)
        benefit = [0]*N
        for rows,bits,m in items:
            net = bits[j]*rows[j][3]-rows[j][2]-9
            for i,mass_i in enumerate(m):
                benefit[i] += net*mass_i
        nodes.append(Node(now,tuple(benefit),partition(items,clock,now),
                          partition(items,clock,now,True)))
    return tuple(nodes)


def best(tree,prior):
    """Weighted dynamic program. A tie declines deterministically."""
    denom = lcm(*(F(x).denominator for x in prior))
    coeff = tuple(int(v*denom) for v in prior)

    def optimize(nodes):
        score,active = ZERO,[]
        for node in nodes:
            decline,a = optimize(node.skip)
            extra,b = optimize(node.probe)
            inquiry = add(extra,node.immediate)
            if dot(coeff,inquiry)>dot(coeff,decline):
                score = add(score,inquiry)
                active.append(node.path)
                active.extend(b)
            else:
                score = add(score,decline)
                active.extend(a)
        return score,active

    value,active = optimize(tree)
    return value,tuple(sorted(active))


def mix(values,weights):
    return tuple(dot(row,weights) for row in zip(*values,strict=True))


def linear(rows):
    """Square augmented full rank system with exact arithmetic."""
    matrix = [list(map(F,row)) for row in rows]
    for k in range(len(matrix)):
        pivot = next((i for i in range(k,len(matrix)) if matrix[i][k]),None)
        if pivot is None:
            return None
        matrix[k],matrix[pivot] = matrix[pivot],matrix[k]
        a = matrix[k][k]
        matrix[k] = [x/a for x in matrix[k]]
        for i,row in enumerate(matrix):
            if i!=k and row[k]:
                matrix[i] = [x-row[k]*y for x,y in zip(row,matrix[k],strict=True)]
    return tuple(row[-1] for row in matrix)


def distribution(matrix,active,size):
    s = len(active)
    answer = linear([(*row,-1,0) for row in matrix]+[(1,)*s+(0,1)])
    if answer is None or min(answer[:-1])<0:
        return None
    weights = [F(0)]*size
    for i,x in zip(active,answer[:-1],strict=True):
        weights[i] = x
    return tuple(weights),answer[-1]


def saddle(regrets):
    """A candidate is accepted only after checking both global inequalities."""
    m,n = len(regrets[0]),len(regrets)
    for s in range(1,min(m,n)+1):
        for laws in combinations(range(m),s):
            for routes in combinations(range(n),s):
                block = [tuple(regrets[i][j] for j in laws) for i in routes]
                lower = distribution(block,laws,m)
                if lower is None:
                    continue
                prior,value = lower
                if any(dot(prior,row)<value for row in regrets):
                    continue
                upper = distribution(list(zip(*block)),routes,n)
                if upper is None:
                    continue
                q,v = upper
                if v==value and max(mix(regrets,q))==value:
                    return prior,q,value
    raise ValueError("no exact saddle")


def solve(tree):
    solo = [best(tree,prior) for prior in PRIORS]
    opt = tuple(x[0][i] for i,x in enumerate(solo))
    equal = best(tree,(1,)*N)
    candidates = dict([*solo,equal])
    cuts = 0
    while True:
        gains = list(candidates)
        regrets = [subtract(opt,row) for row in gains]
        prior,q,value = saddle(regrets)
        gain,route = best(tree,prior)
        lower = dot(prior,subtract(opt,gain))
        check(lower<=value,"separation")
        if lower==value:
            usable = [(w,candidates[g],g) for w,g in zip(q,gains,strict=True) if w]
            target = mix([g for w,r,g in usable],[w for w,r,g in usable])
            check(min(subtract(opt,target))>=0 and max(subtract(opt,target))==value,"upper")
            return opt,prior,value,usable,solo,equal,cuts
        check(gain not in candidates,"new cut")
        candidates[gain] = route
        cuts += 1
