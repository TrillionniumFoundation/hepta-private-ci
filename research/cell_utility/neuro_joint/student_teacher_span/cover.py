"""Cover a contrast subspace by complete, visible three-detail states. No labels enter selection."""
from collections import Counter
from math import ceil
from pathlib import Path
import sys

from . import rank as r

b,m,check=r.b,r.m,r.check
LIMIT=10000


def extend(subspace,group):
    return b.Basis((*subspace,*group)).key()


def projected_groups(targets,kernel):
    # The index is a visible state identifier. Zero and duplicated increment spaces add no information.
    distinct={}
    for j,c in enumerate(targets):
        vec=b.contrasts(c.features)
        space=b.Basis(b.project(v,kernel) for v in vec).key()
        if space:
            distinct.setdefault(space,j)
    full=b.Basis(v for key in distinct for v in key)
    columns=sorted(full.rows)
    groups={}
    # Restriction to the common pivot columns is injective on the aggregate span.
    for key,j in distinct.items():
        short=b.Basis(tuple(v[k] for k in columns) for v in key).key()
        check(len(short)==len(key) and short not in groups.values())
        groups[j]=short
    check(len(b.Basis(z for group in groups.values() for z in group).rows)==len(columns))
    return groups,len(columns)


def prune(groups):
    keep={}
    for j,g in sorted(groups.items(),key=lambda v:(-len(v[1]),v[0])):
        if not any(len(h)>len(g) and len(extend(g,h))==len(h) for h in keep.values()):
            keep[j]=g
    return keep


def greedy(groups,rank):
    current=()
    selected=[]
    while len(current)<rank:
        idx,extension=max(((j,extend(current,g)) for j,g in groups.items()),
                          key=lambda item:(len(item[1]),-item[0]))
        check(len(extension)>len(current))
        current=extension
        selected.append(idx)
    return selected


class Exhausted(Exception):
    pass


def search(groups,rank,k,stats):
    rejected=set()
    def solve(current,depth):
        if len(current)==rank:
            return ()
        if depth==0 or (current,depth) in rejected:
            return None
        stats["nodes"]+=1
        if stats["nodes"]>LIMIT:
            raise Exhausted
        options={j:extend(current,g) for j,g in groups.items()}
        options={j:x for j,x in options.items() if len(x)>len(current)}
        sizes=sorted((len(v)-len(current) for v in options.values()),reverse=True)
        if sum(sizes[:depth])<rank-len(current):
            stats["pruned"]+=1
            return None
        # Every spanning extension must hit every nonzero orthogonal functional.
        probes=b.Basis(current).null(rank)
        def active(probe):
            return [j for j in options if any(m.r.dot(row,probe) for row in groups[j])]
        forced=min(map(active,probes),key=len)
        check(forced)
        for j in sorted(forced,key=lambda i:(-len(options[i]),i)):
            suffix=solve(options[j],depth-1)
            if suffix is not None:
                return (j,*suffix)
        rejected.add((current,depth))
        return None
    return solve((),k)


def cover(groups,rank):
    if not rank:
        check(not groups)
        return dict(rank=0,lower=0,upper=0,capacity=0,indices=[],proof={})
    essential=prune(groups)
    capacity=max(map(len,essential.values()))
    lower=ceil(rank/capacity)
    initial=greedy(essential,rank)
    best=initial
    stats=Counter()
    while lower<len(best):
        try:
            witness=search(essential,rank,lower,stats)
        except Exhausted:
            stats["truncated"]+=1
            break
        if witness is None:
            lower+=1
        else:
            best=witness
            break
    check(lower<=len(best))
    check(len(b.Basis(v for j in best for v in groups[j]).rows)==rank)
    return dict(rank=rank,distinct=len(groups),undominated=len(essential),
                lower=lower,upper=len(best),capacity=capacity,greedy=len(initial),
                indices=list(best),proof=dict(stats))


def measure(source,targets):
    basis=b.Basis(source)
    kernel=basis.null(b.WIDTH)
    groups,rank=projected_groups(targets,kernel)
    solution=cover(groups,rank)
    held=b.Basis(source)
    for j in solution["indices"]:
        for row in b.contrasts(targets[j].features):
            held.add(row)
    check(len(held.rows)==len(basis.rows)+rank)
    check(all(not any(held.reduce(vec)) for case in targets for vec in b.contrasts(case.features)))
    return solution


def run(repo):
    now=m.a.tick()
    cases,targets,_=r.material(repo)
    start=m.a.tick()
    result={}
    for name in (*r.MAIN,"retail_only","air_only"):
        result[name]={mode:measure(x,targets) for mode,x in r.source_rows(cases[name]).items()}
    return dict(limit=LIMIT,rows=result),dict(startup=[start[i]-now[i] for i in (0,1)],
                                            solve=m.a.elapsed(start),total=m.a.elapsed(now))


if __name__=="__main__":
    m.p.emit(*run(Path(sys.argv[2])),Path(sys.argv[1]))
