from collections import Counter
from itertools import permutations

from stream_owner import require
from ..direct_moments.replay import delta,tick
from .flow import flow,verify


ORDERS = tuple(permutations(range(4)))
DIRECT = ("same","uniform","unmatched_zero","unmatched_one")


def construct(records):
    # Each record is an integer task weight and four (class, y, z, equal_prompt) entries.
    nodes = {}
    for w,rows in records:
        require(type(w) is int and w>0 and len(rows)==4,"task")
        for key,y,z,equal in rows:
            require(y in (0,1) and z in (0,1) and type(equal) is bool,"outcomes")
            if key is not None and key not in nodes:
                nodes[key] = 2+len(nodes)
    edges = Counter()
    additional = {k:Counter() for k in DIRECT}
    first = len(nodes)+2
    for pos,(w,rows) in enumerate(records):
        s = sum(r[2] for r in rows)
        t = first+pos
        edges[t,1] += 10*w*(4-s)
        for key,y,z,equal in rows:
            if key is None:
                continue
            a = nodes[key]
            charge = 10*y+1
            edges[0,a] += 10*w
            edges[a,1] += charge*w
            edges[a,t] += 10*w
            additional["same"][key] += (10*z-charge)*w
            additional["uniform"][key] += (10*s-4*charge)*w
            additional["unmatched_zero"][key] += (10*(z if equal else 0)-charge)*w
            additional["unmatched_one"][key] += (10*(z if equal else 1)-charge)*w
    scores = {k:sum(max(0,v) for v in values.values()) for k,values in additional.items()}
    return first+len(records),dict(+edges),nodes,scores


def evaluate(records,chosen):
    total = units = episodes = switches = 0
    for w,rows in records:
        g = [int(key in chosen) for key,_,_,_ in rows]
        y,z = [r[1] for r in rows],[r[2] for r in rows]
        m = sum(g)
        success = min(sum(g[i]*z[p[i]] for i in range(4)) for p in ORDERS)
        require(success==max(0,m+sum(z)-4),"min assignment")
        units += w*(10*(success-sum(a*b for a,b in zip(g,y,strict=True)))-m)
        total += 40*w
        switches += m
        episodes += 4
    return units,total,episodes,switches


def optimize(records):
    started = tick()
    n,edges,nodes,scores = construct(records)
    built = tick()
    assigned,side = flow(n,edges)
    solved = tick()
    audit = verify(n,edges,assigned,side)
    selected = {k for k,v in nodes.items() if v in side}
    units,denom,count,switched = evaluate(records,selected)
    supply = sum(v for (a,_),v in edges.items() if a==0)
    require(supply-audit["cut"]==units and units>=0,"certificate")
    require(scores["uniform"]>=4*units and scores["same"]>=units,"best uniform and fixed")
    require(scores["unmatched_zero"]<=scores["same"]<=scores["unmatched_one"],"missing bounds")
    objective = {key:v/(denom*(4 if key=="uniform" else 1)) for key,v in scores.items()}
    audit.update(supply=supply,units=units,denominator=denom,uniform_quarters=scores["uniform"],
                 same=scores["same"],unmatched_zero=scores["unmatched_zero"],
                 unmatched_one=scores["unmatched_one"])
    result = dict(classes=len(nodes),selected=len(selected),trials=count,switches=switched,robust=units/denom,
                  other=objective,certificate=audit)
    clocks = dict(construct=delta(started,built),solve=delta(built,solved),verify=delta(solved,tick()))
    return result,clocks
