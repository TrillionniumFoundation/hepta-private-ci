"""Conditional pair choices with progressively coarser evidence and fixed fallback."""
from collections import Counter,defaultdict
from itertools import combinations
import json
from pathlib import Path
import sys

import order_sparse as s
from order_repeat import NAMES,check,steps,score,ask,remove

PRIOR = (4,0)
FIXED = (0,2)
RULES = (PRIOR,*((i,n) for i in range(4) for n in (1,2,4,8)))


def keys(p,a,b,x,y):
    return ((0,p,a,b,x,y),(1,p,a,b,min(x,2),min(y,2)),(2,p,a,b),(3,a,b))


def bank(rows):
    counts = Counter()
    for seq in rows:
        for q,p,pick in steps(seq):
            counts[(p,pick)] += 1
            for other in set(q)-{pick}:
                a,b = sorted((other,pick))
                for key in keys(p,a,b,q.count(a),q.count(b)):
                    counts[key,pick] += 1
    return counts


def table(c):
    votes = defaultdict(lambda:[0,0])
    size = Counter()
    for (k,a),v in c.items():
        if isinstance(k,tuple):
            i = 1 if k[0]==3 else 2
            votes[k][int(a!=k[i])] += v
    totals = {k:sum(z) for k,z in votes.items()}
    for level,n in RULES:
        size[level,n] = sum(k[0]>=level and v>=n for k,v in totals.items())
    return {k:(sum(z),z[0]-z[1]) for k,z in votes.items()},size


def behavior(c):
    votes,size = table(c)
    cache = {}
    def predict(q,p):
        if (q,p) in cache:
            return cache[q,p]
        opts = sorted(set(q))
        order = sorted(opts,key=lambda a:(-c[p,a],a))
        if len(opts)==1:
            best = {u:opts[0] for u in RULES}
        else:
            wins = {u:Counter() for u in RULES}
            for a,b in combinations(opts,2):
                base = a if c[p,a]>=c[p,b] else b
                records = [votes.get(k,(0,0)) for k in keys(p,a,b,q.count(a),q.count(b))]
                for u in RULES:
                    level,n = u
                    margin = next((z for v,z in records[level:] if v>=n),0)
                    winner = a if margin>0 else b if margin<0 else base
                    wins[u][winner] += 1
            best = {u:max(order,key=wins[u].__getitem__) for u in RULES}
        check(best[PRIOR]==order[0])
        cache[q,p] = best
        return best
    return predict,size


def rollout(pred,query,u):
    p = -1
    acts = []
    switches = 0
    while query:
        choices = pred(query,p)
        p = choices[u]
        switches += int(p!=choices[PRIOR])
        acts.append(p)
        query = remove(query,p)
    return tuple(acts),switches


def select(pred,size,dev):
    def value(u):
        exact = sum(rollout(pred,ask(s),u)[0]==s for s in dev)
        return exact,-size[u],u[1],u[0]
    return max(RULES,key=value)


def label(u):
    return f"{u[0]}/{u[1]}"


def fold(train,dev,h,test):
    counts = {i:bank(rows) for i,rows in enumerate(train) if i!=h}
    c = sum(counts.values(),Counter())
    check(c==bank(s.unite(train,h)))
    for i,r in counts.items():
        left = c.copy()
        left.subtract(r)
        check(min(left.values(),default=0)>=0 and +left==bank(s.unite(train,h,i)))
    predict,size = behavior(c)
    chosen = select(predict,size,s.unite(dev,h))
    data = {}
    for u in RULES:
        traces = [rollout(predict,ask(seq),u) for seq in test]
        y = [seq for seq,_ in traces]
        gain = sum(n for _,n in traces)
        count = score(test,y,set())["all"]
        data[label(u)] = [*count,size[u],gain]
    data["selected"] = data[label(chosen)]
    possible = [seq for seq in test if all(y in predict(q,p).values() for q,p,y in steps(seq))]
    limit = s.opt.fast(possible,"conditional")[0]
    check(max(v[1] for v in data.values())<=limit)
    return dict(chosen=label(chosen),results=data,ceiling=limit)


def summary(folds):
    out = {}
    for key in ("airline","retail",*s.tele.td.TOPICS,"combined"):
        use = [v for k,v in folds.items() if key=="combined" or k.split("/")[0]==key]
        vals = {k:s.tele.reduce_rows(x["results"][k] for x in use) for k in use[0]["results"]}
        out[key] = dict(results=vals,ceiling=sum(v["ceiling"] for v in use))
    return out


def report(folder,tel):
    folds = {n:fold(*args) for n,*args in s.panels(folder,tel)}
    fixed = json.loads(Path(__file__).with_name("order_sparse.json").read_bytes())
    for name,value in folds.items():
        check(value["results"][label(PRIOR)][:5]==fixed["folds"][name]["measures"]["default"])
    return dict(folds=folds,summary=summary(folds))


if __name__=="__main__":
    print(s.tele.wire(report(*map(Path,sys.argv[1:]))),end="")
