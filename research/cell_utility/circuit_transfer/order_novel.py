"""Distinguish available complete paths, switch support, and actual open-loop generation."""
from collections import Counter,defaultdict
from fractions import Fraction as F
from pathlib import Path
import json
import sys

import order_admit as a

u,f,check = a.u,a.f,a.check
GROUPS = ("all","unseen","known","first","repeat")
KEYS = ("local","shared")


class Support:
    def __init__(self,records):
        self.paths = set(records)
        self.prefix,self.suffix = set(),set()
        self.seen = defaultdict(list)
        self.start,self.end,self.edges = set(),set(),set()
        self.lines = sorted(self.paths)
        for j,y in enumerate(self.lines):
            check(len(y)>=2)
            self.start.add(y[0])
            self.end.add(y[-1])
            self.edges.update(zip(y,y[1:]))
            for i,k in enumerate(y):
                self.prefix.add(y[:i+1])
                self.suffix.add(y[i:])
                self.seen[k].append((j,i))

    def minimum(self,y):
        current = {(j,i):0 for j,i in self.seen.get(y[0],()) if i==0}
        for pos,key in enumerate(y):
            if not current:
                return None
            # Keep the cursor for free, or splice at this occurrence for unit cost.
            best = min(current.values())+1
            after = {(j,i):min(best,current.get((j,i),best)) for j,i in self.seen[key]}
            if pos==len(y)-1:
                return min((v for (j,i),v in after.items() if i+1==len(self.lines[j])),default=None)
            current = {(j,i+1):v for (j,i),v in after.items()
                       if i+1<len(self.lines[j]) and self.lines[j][i+1]==y[pos+1]}
        raise ValueError("empty label path")

    def score(self,y):
        full = y in self.paths
        any_two = any(y[:j] in self.prefix and y[j:] in self.suffix for j in range(1,len(y)))
        splice = any(y[:j+1] in self.prefix and y[j:] in self.suffix for j in range(len(y)))
        chain = y[0] in self.start and y[-1] in self.end and all(p in self.edges for p in zip(y,y[1:]))
        vocab = all(z in self.seen for z in y)
        jumps = self.minimum(y)
        check(full<=splice<=any_two<=vocab and splice<=chain<=vocab)
        check(full==(jumps==0) and splice==(jumps in (0,1)) and chain==(jumps is not None))
        return [int(x) for x in (1,full,any_two,splice,chain,vocab,jumps==2,jumps==3,
                                  jumps is not None and jumps>=4)]


def rank(words,rows):
    if not words:
        return []
    found = []
    for r in rows:
        c = len(words&r.words)
        if c:
            found.append((-F(c,len(words|r.words)),r.target,r.owner,r.number,r.cues,r))
    found.sort(key=lambda t:t[:-1])
    return [v[-1] for v in found[:8]]


def solve(table,cues):
    z,ok,_,_ = f.p.solve(f.p.edges(table),cues,f.ARM,None)
    return z if ok else ()


def predictor(rows):
    base = f.s.fit(rows,False)
    cold = {}
    memo = {}
    def predict(q,words):
        if q not in cold:
            cold[q] = solve(base,q)
        if (q,words) not in memo:
            nearby = rank(words,rows)
            if nearby:
                mode = u.most(Counter(r.target for r in nearby))
                amended = base.copy()
                for k,n in f.s.fit(nearby,False).items():
                    amended[k] += 8*n
                hot = solve(amended,q)
            else:
                mode = hot = cold[q]
            memo[q,words] = (mode,cold[q],hot)
        return memo[q,words]
    return predict


def empty():
    return dict(support={k:[0]*9 for k in KEYS},hits=[0]*14)


def plus(row,name,values):
    for i,x in enumerate(values):
        row[name][i] += int(x)


def combine(items):
    out = {g:empty() for g in GROUPS}
    for data in items:
        for g,v in data.items():
            for k in KEYS:
                plus(out[g]["support"],k,v["support"][k])
            plus(out[g],"hits",v["hits"])
    return out


def fold(train,test,h):
    out = {g:empty() for g in GROUPS}
    for tick in sorted({r.number for r in test if r.owner==h}):
        prev = [r for r in test if r.number<tick]
        own = [r for r in prev if r.owner==h]
        previous,known = {r.group for r in prev},{r.group for r in own}
        bank = {k:[(r.words,r.target) for r in prev if r.owner==k] for k in range(4)}
        shared = train+prev
        local = train+own
        supports = [Support(r.target for r in rows) for rows in (local,shared)]
        fs = [predictor(rows) for rows in (local,shared)]
        for r in test:
            if r.owner!=h or r.number!=tick:
                continue
            p,q = (fn(r.cues,r.words) for fn in fs)
            here = a.bid(r.words,bank[h])
            fallback = here.mode if here.value>=a.LIMIT else p[1]
            _,_,old = a.policies(fallback,here,[a.bid(r.words,v) for j,v in bank.items() if j!=h])
            y = r.target
            l,d = (s.score(y) for s in supports)
            check(all(x<=z for x,z in zip(l[:6],d[:6],strict=True)))
            groups = ("all","unseen" if r.group not in previous else "known",
                      "first" if r.group not in known else "repeat")
            new = set(q)|set(p)
            numbers = [1,y==fallback,y in old,*[x==y for x in p+q],y in new,y in old|new,
                       y==q[2] and y!=p[2],y!=q[2] and y==p[2],y in new and y not in old]
            for g in groups:
                plus(out[g]["support"],"local",l)
                plus(out[g]["support"],"shared",d)
                plus(out[g],"hits",numbers)
    return out


def report(archive,tele):
    folds = {}
    ref = json.loads((u.HERE/"order_admit.json").read_bytes())["folds"]
    for name,rows,split in u.recordset(archive,tele):
        test = [r for r in rows if r.group in split[2]]
        for h,teacher in enumerate(u.NAMES):
            train = [r for r in rows if r.owner!=h and r.group in split[0]]
            k = name+"/"+teacher
            output = fold(train,test,h)
            for g in ("all","first","unseen","repeat"):
                v = output[g]["hits"]
                check(v[:2]==ref[k]["summary"][g]["local"][:2] and v[2]==ref[k]["info"][g][3])
                check(v[8]==v[5]+v[11]-v[12] and v[10]==v[2]+v[13])
            folds[k] = output
    return dict(folds=folds,summary=combine(folds.values()),live=False)


if __name__=="__main__":
    print(u.tc.wire(report(*map(Path,sys.argv[1:]))),end="")
