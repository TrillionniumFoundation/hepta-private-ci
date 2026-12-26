"""Exact conditional deletion of directed seed notifications."""
from dataclasses import dataclass
from itertools import combinations
from ..direct_flight.simulator import check
from ..direct_flight_synergy.links import INF
from ..direct_flight_half.codec import transfer
from ..direct_flight_hintcode.codec import cost
from ..direct_flight_hint.wire import send

LIMIT = 12


@dataclass(frozen=True)
class Message:
    t:int
    half:tuple
    questions:tuple
    raw:dict
    answers:dict
    old:dict
    updated:dict
    mandatory:frozenset


def calc(row,edges,keep):
    replies = {k:v for k,v in row.answers.items() if k in keep}
    ordinary = {k:v for k,v in row.raw.items() if k not in replies}
    known = row.old | ordinary | replies
    missing = {k:v for k,v in row.updated.items() if v<known.get(k,INF)}
    check(known | missing == row.updated,"exact price path")
    passed = tuple(item for item in row.questions if item[0] in keep)
    _,_,_,h,a = send(row.t,row.half,replies,ordinary)
    _,_,p,b = transfer(row.t,passed,missing)
    up = cost(row.t,edges,True,row.half,replies,ordinary,h)[2] if h else 0
    down = cost(row.t,edges,False,passed,{},missing,p)[2] if p else 0
    return up,down,a,b


def path(rows,edges,keep):
    return [sum(items) for items in zip(*(calc(r,edges,keep) for r in rows),strict=True)]


def subsets(items):
    v = sorted(items)
    for n in range(len(v)+1):
        yield from combinations(v,n)


def solve(rows,edges):
    offered,answered,required = set(),set(),set()
    for r in rows:
        check(r.answers.keys()<=offered and r.mandatory<=r.answers.keys(),"causal")
        check(all(v<min(r.old.get(k,INF),r.raw.get(k,INF)) and
                  v>=r.updated[k] for k,v in r.answers.items()),"strict reply")
        check(all(r.answers[k]==r.updated[k] for k in r.mandatory),"actual winning reply")
        answered.update(r.answers)
        required.update(r.mandatory)
        for row in r.questions:
            check(row[0] not in offered,"single copy")
            offered.add(row[0])
    optional = answered-required
    previous = path(rows,edges,offered)
    minimum = path(rows,edges,required) if offered else previous
    best = sum(minimum),0,()
    width = len(optional)
    search = 0
    if width<=LIMIT:
        for extra in subsets(optional):
            search += 1
            if extra:
                best = min(best,(sum(path(rows,edges,required.union(extra))),len(extra),extra))
        lower = best[0]
    else:
        lower = 6*len(required)+4*sum(len(required & r.answers.keys()) for r in rows)
    check(lower<=best[0]<=sum(minimum),"range")
    check(width>LIMIT or best[0]<=sum(previous),"optimized cost")
    return [len(offered),len(answered),len(required),width,search,int(width>LIMIT),
            *previous,*minimum,best[0],best[1],lower]
