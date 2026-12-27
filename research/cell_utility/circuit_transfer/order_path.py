"""Optimize a completed path with rational costs over a learned suffix automaton."""
from collections import Counter,defaultdict
from fractions import Fraction as F
from heapq import heappop,heappush
from pathlib import Path
import sys

import order_stop as s

check = s.check


def edges(counts):
    rows = defaultdict(Counter)
    for (k,h,x,y),v in counts.items():
        rows[k,h,x][y] += v
    def lookup(history,cue,arm):
        depth,features,limit = arm
        for k in range(depth,-1,-1):
            h = s.key(history,k)
            for x in ((cue,None) if features else (None,)):
                freq = rows.get((k,h,x))
                if freq:
                    size = sum(freq.values())
                    if size>=limit or k==0 and x is None:
                        return freq,size
        raise ValueError("empty prefix model")
    return lookup


def solve(lookup,cue,arm,bound):
    # Path priority is descending exact mass, ascending length, then lexical.
    heap = [(-F(1),0,())]
    done = set()
    best = None
    while heap:
        mass,n,history = heappop(heap)
        if best is not None and mass>best[0]:
            break
        state = (s.key(history,arm[0]),n if bound is not None else None)
        if state in done:
            continue
        done.add(state)
        votes,total = lookup(history,cue,arm)
        for y,v in votes.items():
            p = mass*F(v,total)
            if y==s.STOP:
                record = (p,n,history)
                best = min(record,best) if best is not None else record
            elif bound is None or n<bound:
                if best is None or p<=best[0]:
                    heappush(heap,(p,n+1,history+(y,)))
    if best is None:
        return (),False,F(0),len(done)
    return best[2],True,-best[0],len(done)


def fold(rows,splits,h):
    train = [x for x in rows if x.owner!=h and x.group in splits[0]]
    test = [x for x in rows if x.owner==h and x.group in splits[2]]
    limit = max(len(r.target) for r in train)
    counts = s.fit(train,False)
    lookup = edges(counts)
    greedy = s.reader(counts)
    out = {}
    for arm in s.ARMS:
        memo = {}
        full = [0]*12
        short = [0]*12
        for r in test:
            if r.cues not in memo:
                memo[r.cues] = (solve(lookup,r.cues,arm,None),solve(lookup,r.cues,arm,limit),
                                s.generate(greedy,r.cues,arm,limit))
            a,b,g = memo[r.cues]
            check(a[2]>=b[2])
            if len(a[0])<=limit:
                check(a[:3]==b[:3])
            if g[1]:
                check(b[1])
            for result,panel in ((a,full),(b,short)):
                seq,ok,prob,n = result
                v = s.u.hits(r.target,seq)
                if not ok:
                    v[1] = v[2] = v[7] = 0
                for i,value in enumerate((*v,ok,n,ok==g[1] and seq==g[0],a[:3]!=b[:3])):
                    panel[i] += value
        out["/".join(map(str,arm))] = dict(full=full,limited=short)
    return out


def summary(folds):
    return {k:{tag:s.u.tc.reduce_rows(v[k][tag] for v in folds.values()) for tag in ("full","limited")}
            for k in next(iter(folds.values()))}


def report(archive,tele):
    data = {}
    for tag,rows,splits in s.u.recordset(archive,tele):
        for h,name in enumerate(s.u.NAMES):
            data[tag+"/"+name] = fold(rows,splits,h)
    return dict(folds=data,combined=summary(data),live=False)


if __name__=="__main__":
    print(s.u.tc.wire(report(*map(Path,sys.argv[1:]))),end="")
