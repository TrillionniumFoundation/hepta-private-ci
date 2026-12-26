"""Rebuild all necessary rows from original public cases and check integer certificates."""
from collections import defaultdict
from functools import lru_cache
import json
from pathlib import Path
import sys

from ..student_teacher_headvisible import bound as b

m,check=b.m,b.check
HERE=Path(__file__).parent


def derive(all_cases,mode,head):
    data=[]
    for n in (1,2,3):
        data.extend(all_cases[mode,n])
    tables={}
    sets=defaultdict(list)
    for t,c in data:
        sets[t,len(c.state.seen)].append(c)
        rows=tables.setdefault(c.features,[[0,0,0] for _ in c.features])
        for values,hits in zip(rows,c.counts,strict=True):
            values[t]+=hits
    needed={}
    for x,rows in tables.items():
        best=max(rows)
        winners=[i for i,v in enumerate(rows) if v==best]
        # Independent full-support check. The estimator always picks the earliest maximizer.
        scores=[sum(u*v for u,v in zip(y,head,strict=True)) for y in x]
        check(rows[scores.index(max(scores))]==best)
        i=winners[0]
        if any(x[k]!=x[i] for k in winners):
            continue
        for j,competitor in enumerate(x):
            if j in winners:
                continue
            d=tuple(v-w for v,w in zip(x[i],competitor,strict=True))
            needed[d]=max(int(i>j),needed.get(d,0))
    reference=json.loads((b.HERE/"bound.json").read_bytes())
    verify={}
    for (t,n),items in sorted(sets.items()):
        score=m.evaluate(items,head,True)
        actual=sum(score["hits"].values())
        check(actual==reference["rows"][mode+"/"+str(n)]["matrix"]["preserve"][t])
        verify[b.TASKS[t]+"/"+str(n)]=actual
    return sorted(needed.items()),verify,len(tables)


def verify_cuts(matrix,cuts):
    masks=[]
    terms=0
    for fields,proof in cuts:
        x=[0]*85
        required=0
        for row,factor in proof:
            check(type(factor) is int and factor>0 and 0<=row<len(matrix))
            diff,strict=matrix[row]
            for i,t in enumerate(diff):
                x[i]+=factor*t
            required+=factor*strict
            terms+=1
        check(required>0 and fields and [i for i,t in enumerate(x) if t]==fields)
        masks.append(frozenset(fields))
    return masks,terms


def prove(masks,dimension):
    # Feasibility for dimension - 1. Unlike the search procedure, no dominance pruning.
    @lru_cache(maxsize=400000)
    def feasible(ids,left):
        if not ids:
            return True
        if left<=0:
            return False
        pool=set()
        distinct=0
        for j in ids:
            if pool.isdisjoint(masks[j]):
                pool.update(masks[j])
                distinct+=1
        if distinct>left:
            return False
        first=min(ids,key=lambda j:len(masks[j]))
        for i in sorted(masks[first]):
            rest=tuple(j for j in ids if i not in masks[j])
            if feasible(rest,left-1):
                return True
        return False
    check(not feasible(tuple(range(len(masks))),dimension-1))
    return feasible.cache_info().misses


def verify(cases,mode,item):
    head=[0]*85
    for i,w in item["head"]:
        check(0<=i<85 and type(w) is int and 0<abs(w)<=m.LIMIT and not head[i])
        head[i]=w
    matrix,actual,size=derive(cases,mode,head)
    check(len(matrix)==item["mandatory"] and size==item["keys"])
    masks,count=verify_cuts(matrix,item["cuts"])
    lower=item["lower"]
    candidates=set(item["candidate"])
    check(len(candidates)==lower and all(mask&candidates for mask in masks))
    calls=prove(masks,lower)
    width=len(item["head"])
    check(width>=lower and (width==lower)==item["solved"])
    return dict(lower=lower,feasible=width,matched=width==lower,tree_states=calls,clauses=len(masks),
                terms=count,head_bytes=5*width,score=actual)


def run(repo):
    start=m.a.tick()
    cases=b.groups(repo)
    selected=json.loads((HERE/"solve.json").read_bytes())
    result={mode:verify(cases,mode,selected[mode]) for mode in m.MODES}
    return result,dict(total=m.a.elapsed(start))


if __name__=="__main__":
    check(len(sys.argv)==3)
    m.p.emit(*run(Path(sys.argv[2])),Path(sys.argv[1]))
