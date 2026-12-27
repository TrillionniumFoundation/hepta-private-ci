"""Broaden the stopped language without reading future events or target support."""
from collections import Counter
from pathlib import Path
import json
import sys

import order_rank as r

u,f,check = r.u,r.f,r.check
LEVELS = ("old","quarter","one")
BANKS = ("local","shared")


def blend(lookup,kind):
    check(kind in LEVELS)
    if kind=="old":
        return lookup
    def get(history,q,arm):
        low,b = lookup(history,q,(1,0,1))
        if kind=="one":
            return low,b
        high,a = lookup(history,q,arm)
        check(high.keys()<=low.keys())
        weights = {k:3*b*high[k]+a*v for k,v in low.items()}
        check(sum(weights.values())==4*a*b)
        return weights,4*a*b
    return get


def empty():
    return {s+"/"+k:[0]*22 for s in BANKS for k in LEVELS}


def combine(rows):
    out = {g:empty() for g in r.b.GROUPS}
    for d in rows:
        for g,v in d.items():
            for key,vec in v.items():
                r.b.plus(out[g],key,vec)
    return out


def make(rows):
    base = f.p.edges(f.s.fit(rows,False))
    methods = {k:blend(base,k) for k in LEVELS}
    index = r.b.Support(row.target for row in rows)
    cache = {}
    def predict(q):
        output = {}
        for kind,fn in methods.items():
            key = (kind,None if kind=="one" else q)
            if key not in cache:
                cache[key] = r.run(fn,q)
            output[kind] = cache[key]
        return output
    def evaluate(row):
        ans = predict(row.cues)
        y = row.target
        existed,chain = y in index.paths,bool(index.score(y)[4])
        support = {k:r.inspect(fn,row.cues,y,index.seen.keys())==4 for k,fn in methods.items()}
        check(support["old"]<=chain==support["quarter"]==support["one"])
        old = ans["old"][0]
        out = {}
        for k,(found,exp,pops) in ans.items():
            covered = [y in found[:j] for j in r.WIDTHS]
            check(not covered[-1] or support[k])
            out[k] = [1,*covered,*(v and not existed for v in covered),support[k],
                      support[k] and not existed,y in found and y not in old,
                      y in old and y not in found,y in found[:1] and y not in old[:1],
                      y in old[:1] and y not in found[:1],len(found),exp,pops,
                      not support["old"] and y in found,not support["old"] and y in found[:1]]
        return out
    return evaluate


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
    ref = json.loads((u.HERE/"order_rank.json").read_bytes())["folds"]
    data = {}
    for domain,rows,split in u.recordset(archive,tele):
        test = [v for v in rows if v.group in split[2]]
        for h,name in enumerate(u.NAMES):
            train = [v for v in rows if v.group in split[0] and v.owner!=h]
            key = domain+"/"+name
            result = fold(train,test,h)
            for group,arms in result.items():
                for bank in BANKS:
                    prev = ref[key][group][bank]
                    old = arms[bank+"/old"]
                    check(old[:6]==prev[:6] and old[10]==prev[5]-prev[13])
                    check(old[11]==prev[10] and old[17:20]==prev[14:17])
                    for level in LEVELS:
                        x = arms[bank+"/"+level]
                        check(x[5]==old[5]+x[13]-x[14] and x[1]==old[1]+x[15]-x[16])
                        check(x[10]<=x[12] and x[20]<=x[13] and x[21]<=x[15])
            data[key] = result
    overall = combine(data.values())
    base = overall["unseen"]["shared/old"]
    main = overall["unseen"]["shared/quarter"]
    return dict(folds=data,summary=overall,passed=main[10]>0 and main[5]>base[5] and main[1]>=base[1],live=False)


if __name__=="__main__":
    print(u.tc.wire(report(*map(Path,sys.argv[1:]))),end="")
