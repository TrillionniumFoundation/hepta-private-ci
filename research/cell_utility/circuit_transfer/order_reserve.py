"""Allocate slots to paths outside the known complete demonstrations without future labels."""
from collections import Counter
from fractions import Fraction as F
from heapq import heappop,heappush
from pathlib import Path
import json
import sys

import order_blend as b

u,f,r,check = b.u,b.f,b.r,b.check
LEVELS = ("quarter","one")
SLOTS = (0,1,2,4,8)


def decode(lookup,q,support,limit=16):
    """Simultaneous exact top K and top K absent from the set of whole paths."""
    check(limit>0)
    heap = [(-F(1),0,(),False)]
    visits = Counter()
    regular,fresh = [],[]
    popped = 0
    while heap:
        p,length,y,ended = heappop(heap)
        popped += 1
        if ended:
            if len(regular)<limit:
                regular.append(y)
            if y not in support.paths:
                fresh.append(y)
                if len(fresh)==limit:
                    break
            continue
        # The second coordinate is a trie node, or the unique outside state.
        state = (f.s.key(y,f.ARM[0]),y if y in support.prefix or not y else None)
        if visits[state]>=limit:
            continue
        visits[state] += 1
        votes,total = lookup(y,q,f.ARM)
        for z,w in votes.items():
            prob = p*F(w,total)
            if z==f.s.STOP:
                heappush(heap,(prob,length,y,True))
            else:
                heappush(heap,(prob,length+1,y+(z,),False))
    check(len(regular)==len(set(regular)) and len(fresh)==len(set(fresh)))
    return regular,fresh,sum(visits.values()),popped


def select(old,regular,fresh,n):
    check(n in SLOTS)
    if not old:
        return regular[:16]
    result = old[:16-n]
    reserve = [v for v in fresh if v not in result][:n]
    result.extend(reserve)
    for v in old+regular:
        if len(result)==16:
            break
        if v not in result:
            result.append(v)
    check(result[0]==old[0] and len(set(result))==len(result)<=16)
    return result


def make(rows):
    base = f.p.edges(f.s.fit(rows,False))
    index = r.b.Support(row.target for row in rows)
    versions = {k:b.blend(base,k) for k in LEVELS}
    saved,extra = {},{}
    def predict(q):
        if q not in saved:
            saved[q] = r.run(base,q)
        old,initial,_ = saved[q]
        arms = {}
        for level,fn in versions.items():
            key = level,(q if level=="quarter" else None)
            if key not in extra:
                extra[key] = decode(fn,q,index)
            reg,new,taken,pops = extra[key]
            arms[level] = ({j:select(old,reg,new,j) for j in SLOTS},initial,taken,pops,reg)
        return old,arms
    def evaluate(row):
        old,choices = predict(row.cues)
        y = row.target
        novel = y not in index.paths
        out = {}
        for k,(maps,initial,taken,pops,raw) in choices.items():
            basehit = y in maps[0]
            for n,v in maps.items():
                hit = y in v
                up,down = hit and not basehit,not hit and basehit
                check(not n or v[:1]==maps[0][:1])
                check(n or all(x in v for x in old))
                out[k+"/"+str(n)] = [1,len(v),sum(x not in index.paths for x in v),
                    v[:1]==[y],hit,hit and novel,up,down,up and novel,down and novel,
                    initial,taken,pops,y in old,y in raw,not old]
        return out
    return evaluate


def empty():
    return {s+"/"+k+"/"+str(n):[0]*16 for s in b.BANKS for k in LEVELS for n in SLOTS}


def combine(rows):
    out = {g:empty() for g in r.b.GROUPS}
    for d in rows:
        for g,v in d.items():
            for key,vec in v.items():
                r.b.plus(out[g],key,vec)
    return out


def fold(train,test,h):
    z = {g:empty() for g in r.b.GROUPS}
    for tick in sorted({t.number for t in test if t.owner==h}):
        prior = [t for t in test if t.number<tick]
        own = [t for t in prior if t.owner==h]
        shared,personal = {t.group for t in prior},{t.group for t in own}
        models = dict(local=make(train+own),shared=make(train+prior))
        for t in test:
            if t.owner!=h or t.number!=tick:
                continue
            for bank,model in models.items():
                metrics = model(t)
                for g in ("all","unseen" if t.group not in shared else "known",
                          "first" if t.group not in personal else "repeat"):
                    for k,v in metrics.items():
                        r.b.plus(z[g],bank+"/"+k,v)
    return z


def report(archive,tele):
    ref = json.loads((u.HERE/"order_blend.json").read_bytes())["folds"]
    data = {}
    for domain,rows,split in u.recordset(archive,tele):
        test = [t for t in rows if t.group in split[2]]
        for h,name in enumerate(u.NAMES):
            train = [t for t in rows if t.group in split[0] and t.owner!=h]
            key = domain+"/"+name
            panels = fold(train,test,h)
            for g,table in panels.items():
                for k,v in table.items():
                    bank,level,n = k.split("/")
                    compare = table[bank+"/"+level+"/0"]
                    check(v[4]==compare[4]+v[6]-v[7] and v[5]==compare[5]+v[8]-v[9])
                    check(v[13]==ref[key][g][bank+"/old"][5])
                    check(v[14]==ref[key][g][bank+"/"+level][5])
                    check(v[3]==compare[3] and v[1]<=v[0]*16)
            data[key] = panels
    total = combine(data.values())
    main = total["unseen"]["shared/quarter/4"]
    return dict(folds=data,summary=total,passed=main[8]>0 and main[6]>main[7],live=False)


if __name__=="__main__":
    print(u.tc.wire(report(*map(Path,sys.argv[1:]))),end="")
