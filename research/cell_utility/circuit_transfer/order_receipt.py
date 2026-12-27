"""Compile SDK receipts and compare active, passive and hindsight queries."""
from collections import Counter
from hashlib import sha256
from itertools import combinations
import json
from pathlib import Path
import sys

from order_graph import (ALL,ARCS,PAIRS,TASKS,check,next_pair,observe_pair,possible,
                         relations,respects,sort)

ORDER = ("bag","first","repeat","active","full")


def bits(edges):
    return sum(1<<i for i,e in enumerate(ARCS) if e in edges)


def expected(task,w,order):
    if order is None:
        return [0,1,0,0]
    check(tuple(sorted(order))==task)
    for j,t in enumerate(order):
        if any(a in task and b==t and a not in order[:j] for a,b in w):
            return [0,0,1,j+1]
    return [1,0,0,len(order)]


def references(w):
    first = frozenset(observe_pair(w,p,False) for p in PAIRS)
    other = [observe_pair(w,p,True) for p in PAIRS]
    def after(idx):
        return first.union(other[i] for i in idx)
    ask = []
    while True:
        p = next_pair(possible(after(ask)),[PAIRS[i] for i in ask])
        if p is None:
            break
        ask.append(PAIRS.index(p))
    graph = possible(after(ask))
    check(sort(ALL,graph) is not None and w<=graph)
    before,all_seen = possible(first),possible(after(range(6)))
    check(w==all_seen)
    chosen = {key:[task if key=="bag" else sort(task,g) for task in TASKS] for key,g in
              (("bag",before),("first",before),("repeat",before),("active",graph),("full",all_seen))}
    scores = {k:[expected(task,w,s) for task,s in zip(TASKS,plans)] for k,plans in chosen.items()}
    best = next(n for n in range(7) if any(sort(ALL,possible(after(p))) is not None
                for p in combinations(range(6),n)))
    fixed = possible(after(range(len(ask))))
    control = sum(sort(t,fixed) is not None for t in TASKS)
    inverse = frozenset((j,i) for i,j in w)
    forced = [not respects(chosen[k][-1],inverse) for k in ("full","active")]
    check(forced==[bool(w)]*2)
    return (dict(lessons=22,asked=ask,received=list(map(bits,(first,after(ask),after(range(6))))),
                 scores=scores),dict(best=best,fixed=control,alternate=int(not forced[0]),
                                     true_edges=len(w),possible_edges=len(graph)))


def pack(row):
    def code(t):
        ok,decline,reject,n = t
        check(ok+decline+reject==1 and all(x in (0,1) for x in t[:3]) and 0<=n<=4)
        return ok+2*decline+4*reject+8*n
    seq = [code(t) for key in ORDER for t in row["scores"][key]]
    check(len(seq)==25)
    return [*row["received"],row["asked"],bytes(seq).hex()]


def decode(index,data):
    a,b,c,asked,h = data
    v = bytes.fromhex(h)
    check(len(v)==25)
    scores = {}
    for j,key in enumerate(ORDER):
        scores[key] = [[q&1,(q>>1)&1,(q>>2)&1,q>>3] for q in v[5*j:5*j+5]]
    return dict(case=index,received=[a,b,c],asked=asked,lessons=22,scores=scores)


def dump(row):
    return json.dumps(row,sort_keys=True,separators=(",",":"))+"\n"


def summarize(rows):
    cases = list(relations())
    check(len(rows)==len(cases)==219)
    totals = {k:[0,0,0,0] for k in ORDER}
    active,best = Counter(),Counter()
    lower = fixed = changed = true = potential = calls = 0
    for j,w in enumerate(cases):
        r = rows[j]
        actual,control = references(w)
        check(r==dict(case=j,**actual))
        for k in ORDER:
            for ix,column in enumerate(zip(*r["scores"][k])):
                totals[k][ix] += sum(column)
        m = len(r["asked"])
        active[m] += 1
        best[control["best"]] += 1
        lower += control["best"]
        fixed += control["fixed"]
        changed += control["alternate"]
        true += control["true_edges"]
        potential += control["possible_edges"]
        calls += m
    return dict(totals=totals,active_histogram={str(k):n for k,n in sorted(active.items())},
                best_histogram={str(k):n for k,n in sorted(best.items())},active=calls,minimum=lower,
                fixed=fixed,reverse_pass=changed,edges=[true,potential],worlds=len(cases),
                teachers=22*len(cases),students=25*len(cases),live=False)


def make(src):
    raw = Path(src).read_bytes()
    rows = [json.loads(r) for r in raw.splitlines()]
    small = [pack(r) for r in rows]
    check(b"".join(dump(decode(i,q)).encode() for i,q in enumerate(small))==raw)
    return dict(records=small,raw=sha256(raw).hexdigest(),summary=summarize(rows))


if __name__=="__main__":
    print(dump(make(sys.argv[1])),end="")
