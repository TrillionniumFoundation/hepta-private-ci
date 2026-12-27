"""Exact top-k stopped paths for suffix policies. Measure answer support after prediction."""
from collections import Counter
from fractions import Fraction as F
from heapq import heappop,heappush
from pathlib import Path
import json
import sys

import order_novel as b

u,f,check = b.u,b.f,b.check
WIDTHS = (1,2,4,8,16)
ARMS = ("local","local_plus","shared","shared_plus")


def top(lookup,q,limit=16):
    # A queue entry describes a complete answer or an upper bound for descendants.
    # Each state only needs its first limit prefixes, even with probability-one cycles.
    check(limit>0)
    heap = [(-F(1),0,(),False)]
    taken = Counter()
    result = []
    pops = 0
    while heap:
        mass,n,prefix,final = heappop(heap)
        pops += 1
        if final:
            result.append((prefix,-mass))
            if len(result)==limit:
                break
            continue
        ident = f.s.key(prefix,f.ARM[0])
        if taken[ident]>=limit:
            continue
        taken[ident] += 1
        votes,den = lookup(prefix,q,f.ARM)
        for z,w in votes.items():
            prob = mass*F(w,den)
            if z==f.s.STOP:
                heappush(heap,(prob,n,prefix,True))
            else:
                heappush(heap,(prob,n+1,prefix+(z,),False))
    check(len({y for y,_ in result})==len(result))
    return result,sum(taken.values()),pops


def inspect(lookup,q,y,vocab):
    if set(y)-vocab:
        return 0
    for j,z in enumerate(y+(f.s.STOP,)):
        votes,_ = lookup(y[:j],q,f.ARM)
        if not votes.get(z):
            return 1 if j==0 else 3 if j==len(y) else 2
    return 4


def run(lookup,q):
    paths,exp,pops = top(lookup,q)
    first,ok,prob,_ = f.p.solve(lookup,q,f.ARM,None)
    check(bool(paths)==ok and (not ok or paths[0]==(first,prob)))
    return [y for y,_ in paths],exp,pops


def model(rows):
    paths = {r.target for r in rows}
    vocab = {z for y in paths for z in y}
    base = f.s.fit(rows,False)
    ref = f.p.edges(base)
    cold = {}
    def score(r):
        q = r.cues
        if q not in cold:
            cold[q] = run(ref,q)
        nearby = b.rank(r.words,rows)
        if nearby:
            extra = f.s.fit(nearby,False)
            check(extra<=base)
            table = base.copy()
            for key,n in extra.items():
                table[key] += 8*n
            hot = f.p.edges(table)
            edited = run(hot,q)
        else:
            hot,edited = ref,cold[q]
        # Only now use the target. Support must be identical under positive reweighting.
        y = r.target
        reason = inspect(ref,q,y,vocab)
        check(reason==inspect(hot,q,y,vocab))
        def result(v):
            found,exp,pops = v
            row = [int(y in found[:k]) for k in WIDTHS]
            check(not row[-1] or reason==4)
            return [1,*row,*(int(reason==i) for i in range(5)),
                    int(y in paths),int(y in paths and reason==4),int(y in paths and row[-1]),
                    len(found),exp,pops]
        return result(cold[q]),result(edited)
    return score


def empty():
    return {k:[0]*17 for k in ARMS}|{"diff":[0]*20}


def combine(items):
    out = {g:empty() for g in b.GROUPS}
    for rows in items:
        for g,v in rows.items():
            for k,row in v.items():
                b.plus(out[g],k,row)
    return out


def fold(train,test,h):
    out = {g:empty() for g in b.GROUPS}
    for tick in sorted({r.number for r in test if r.owner==h}):
        prev = [r for r in test if r.number<tick]
        own = [r for r in prev if r.owner==h]
        seen,personal = {r.group for r in prev},{r.group for r in own}
        local,shared = model(train+own),model(train+prev)
        for r in test:
            if r.owner!=h or r.number!=tick:
                continue
            cold,hot = local(r)
            mixed,voted = shared(r)
            rows = dict(zip(ARMS,(cold,hot,mixed,voted),strict=True))
            rows["diff"] = [int(a[j]>z[j]) for a,z in
                            ((voted,hot),(hot,voted),(mixed,cold),(cold,mixed))
                            for j in range(1,6)]
            for g in ("all","unseen" if r.group not in seen else "known",
                      "first" if r.group not in personal else "repeat"):
                for k,row in rows.items():
                    b.plus(out[g],k,row)
    return out


def report(archive,tele):
    old = json.loads((u.HERE/"order_novel.json").read_bytes())["folds"]
    folds = {}
    for domain,rows,split in u.recordset(archive,tele):
        test = [r for r in rows if r.group in split[2]]
        for h,teacher in enumerate(u.NAMES):
            train = [r for r in rows if r.owner!=h and r.group in split[0]]
            key = domain+"/"+teacher
            panels = fold(train,test,h)
            for group,panel in panels.items():
                past = old[key][group]
                for k,col in zip(ARMS,(4,5,7,8),strict=True):
                    v = panel[k]
                    support = past["support"][k.split("_")[0]]
                    check(v[1]==past["hits"][col] and v[11]==support[1])
                    check(v[0]-v[6]==support[5] and sum(v[6:11])==v[0])
                    check(v[1:6]==sorted(v[1:6]) and v[5]<=v[10])
            folds[key] = panels
    return dict(folds=folds,summary=combine(folds.values()),live=False)


if __name__=="__main__":
    print(u.tc.wire(report(*map(Path,sys.argv[1:]))),end="")
