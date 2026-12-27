"""Exact request suppression with cardinality summaries in public trajectory replay."""
from fractions import Fraction as F
from itertools import combinations
from pathlib import Path
import json
import sys
import order_admit as a

u,check = a.u,a.check


def bound(n,lengths):
    return max((F(min(n,k),max(n,k)) for k in lengths if n and k),default=F(0))


def useful(top,own):
    return top>=a.LIMIT and top>own


def certain(local,own,known,unknown):
    # Each unseen offer can abstain or choose any label up to its upper similarity limit.
    answer = a.policies(local,own,known)[0]["clean"]
    ceiling = max(unknown,default=F(0))
    high = max((q.value for q in known),default=F(0))
    sure = (not useful(ceiling,own.value) or high>ceiling or
            (high==ceiling and answer==local))
    return answer,sure


def lazy(local,own,bounds,read,cap=None):
    """Only call read when the current answer can still change."""
    order = sorted(bounds,key=lambda i:(-bounds[i],i))
    known = []
    for j in range(len(order)+1):
        answer,done = certain(local,own,known,[bounds[i] for i in order[j:]])
        if done:
            return answer,j,True
        if cap is not None and j>=cap:
            return local,j,False
        k = order[j]
        item = read(k)
        check(item.value<=bounds[k])
        known.append(item)
    raise ValueError("unreachable state")


def minimum(local,own,bounds,observed):
    for n in range(len(bounds)+1):
        for group in combinations(bounds,n):
            q = [observed[k] for k in group]
            left = [b for k,b in bounds.items() if k not in group]
            if certain(local,own,q,left)[1]:
                return n
    raise ValueError("no certificate")


def compare(local,own,offers,bounds,y):
    full = a.policies(local,own,list(offers.values()))[0]["clean"]
    partial = {k:o for k,o in offers.items() if useful(bounds[k],own.value)}
    check(a.policies(local,own,list(partial.values()))[0]["clean"]==full)
    if own.value==1:
        check(full==local)
    reads = []
    def get(k):
        check(k not in reads)
        reads.append(k)
        return offers[k]
    out,conn,done = lazy(local,own,bounds,get)
    check(done and full==out and conn==len(reads))
    reads.clear()
    fast,cost,proved = lazy(local,own,bounds,get,1)
    check(cost==len(reads) and cost<=1)
    check(fast==full if proved else fast==local)
    limit = minimum(local,own,bounds,offers)
    check(limit<=conn<=len(partial)<=len(offers))
    return (1,len(offers),len(offers)*int(own.value<1),len(partial),conn,limit,
            int(full==y),int(full!=local),cost,int(proved),int(fast!=full),int(fast==y),
            int(fast==y and full!=y),int(fast!=y and full==y))


def gather(rows):
    return [sum(col) for col in zip(*rows,strict=True)] if rows else [0]*14


def fold(train,held,h):
    panels = {"all":[]}
    panels.update({str(j):[] for j in range(4) if j!=h})
    seen = {}
    for tick in sorted({r.number for r in held if r.owner==h}):
        past = [r for r in held if r.number<tick]
        own = [r for r in past if r.owner==h]
        predict = a.f.make(a.f.fit(train+own))
        bank = {j:[(r.words,r.target) for r in past if r.owner==j] for j in range(4)}
        sizes = {j:sorted({len(x) for x,_ in b if x}) for j,b in bank.items() if j!=h and b}
        for j,values in sizes.items():
            check(max([len(values),*values])<65536)
            seen[j,tick] = 2*(1+len(values))
        for r in held:
            if r.owner!=h or r.number!=tick:
                continue
            seq,done = predict(r.cues)[1]
            local = a.bid(r.words,bank[h])
            default = local.mode if local.value>=a.LIMIT else (seq if done else ())
            caps = {j:bound(len(r.words),v) for j,v in sizes.items()}
            offers = {j:a.bid(r.words,bank[j]) for j in sizes}
            check(all(offers[j].value<=caps[j] for j in sizes))
            for absent,rows in panels.items():
                selected = {j:v for j,v in offers.items() if str(j)!=absent}
                upper = {j:caps[j] for j in selected}
                rows.append(compare(default,local,selected,upper,r.target))
    return {k:gather(v) for k,v in panels.items()},seen


def report(archive,tele):
    frozen = json.loads((u.HERE/"order_admit.json").read_bytes())["folds"]
    folds = {}
    meta = {}
    for domain,rows,split in u.recordset(archive,tele):
        held = [r for r in rows if r.group in split[2]]
        unique = {}
        sizes = []
        for h,name in enumerate(u.NAMES):
            train = [r for r in rows if r.group in split[0] and r.owner!=h]
            label = domain+"/"+name
            q,seen = fold(train,held,h)
            for k,c in seen.items():
                check(unique.setdefault(k,c)==c)
                sizes.append(c)
            prev = frozen[label]
            check(q["all"][6:8]==prev["summary"]["all"]["clean"][1:3])
            for k,v in prev["without"].items():
                check(v[a.METHODS.index("clean")]==q[k][6])
            folds[label] = q
        meta[domain] = [len(unique),sum(unique.values()),len(sizes),sum(sizes)]
    total = gather([v["all"] for v in folds.values()])
    dropped = gather([s for v in folds.values() for k,s in v.items() if k!="all"])
    return dict(total=total,dropped=dropped,metadata=meta,folds=folds,live=False)


if __name__=="__main__":
    print(u.tc.wire(report(*map(Path,sys.argv[1:]))),end="")
