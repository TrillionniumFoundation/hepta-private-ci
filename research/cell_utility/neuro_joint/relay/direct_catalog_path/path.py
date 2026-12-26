"""Exact append-only order under a uniform positive budget horizon."""
from math import lcm

from stream_owner import require
from ..direct_registry.catalog import groups


def nested(values):
    n = len(values)
    require(n>=2 and n&(n-1)==0 and all(type(x) is int and x>=0 for x in values),"integer profile")
    prev = [0]*n
    optimum = [0]*n
    for subset in range(1,n):
        candidates = subset
        parent = None
        while candidates:
            predecessor = subset^(candidates&-candidates)
            if (parent is None or optimum[predecessor]>optimum[parent] or
                (optimum[predecessor]==optimum[parent] and predecessor<parent)):
                parent = predecessor
            candidates &= candidates-1
        prev[subset] = parent
        optimum[subset] = optimum[parent]+values[subset]
    path = []
    state = n-1
    while state:
        path.append(state)
        state = prev[state]
    require(len(path)==n.bit_length()-1 and sum(values[s] for s in path)==optimum[-1],"path traceback")
    return path[::-1]


def independent(values):
    return [max(v,key=values.__getitem__) for v in groups(len(values).bit_length()-1)[1:]]


def worst(series):
    denom = lcm(*(d for v,d in series))
    scaled = [[(denom//d)*x for x in v] for v,d in series]
    return [min(row) for row in zip(*scaled,strict=True)],denom


def describe(values,denom):
    path = nested(values)
    static = independent(values)
    plan = sum(values[i] for i in path)
    upper = sum(values[i] for i in static)
    scale = denom*len(static)
    require(plan<=upper,"independent upper limit")
    return dict(path=path,static=static,drops=sum((a&~b).bit_count() for a,b in zip(static,static[1:])),
                mean=plan/scale,upper=upper/scale,gap=(upper-plan)/scale)


def select_paths(cal):
    info = {}
    for name,axis in (("rows",1),("correct",3)):
        inputs = [(table[axis],d[axis]) for table,d in cal]
        info[name] = describe(*inputs[0])
        info["worst_"+name] = describe(*worst(inputs))
    return info
