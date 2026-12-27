"""All within-period permutations. Conditional reference distributions only."""
from collections import Counter
from itertools import combinations,permutations
import json
from math import factorial,gcd

from contrast_gate_review import LABELS,MENU,RULES,recompute
from price_memory_review import check
from week_share_review import cases


def association(a,b):
    # Two points per concordance. A tie receives one point.
    t = [(a[i]-a[j])*(b[i]-b[j]) for i,j in combinations(RULES,2)]
    return sum(2*(k>0)+(k==0) for k in t)


def counts(scores):
    n = len(scores)
    check(all(len(row)==n for row in scores))
    states = [Counter() for _ in range(1<<n)]
    states[0][0] = 1
    for used,dist in enumerate(states[:-1]):
        row = scores[used.bit_count()]
        for j,v in enumerate(row):
            if used&(1<<j):
                continue
            after = states[used|(1<<j)]
            for a,c in dist.items():
                after[a+v] += c
    check(sum(states[-1].values())==factorial(n))
    return states[-1]


def combine(a,b):
    out = Counter()
    for x,u in a.items():
        for y,v in b.items():
            out[x+y] += u*v
    return out


def fraction(x,y):
    d = gcd(x,y)
    return [x//d,y//d]


def review(tables):
    distribution = Counter({0:1})
    observed = 0
    for table in tables:
        observed += sum(r[i] for i,r in enumerate(table))
        distribution = combine(distribution,counts(table))
    weight = factorial(10)**3
    check(sum(distribution.values())==weight and distribution[observed]>0)
    mean10 = sum(sum(r) for panel in tables for r in panel)
    check(10*sum(k*v for k,v in distribution.items())==weight*mean10)
    at_least = sum(v for k,v in distribution.items() if k>=observed)
    return dict(observed=observed,mean_times10=mean10,best=max(distribution),worst=min(distribution),
                at_least=fraction(at_least,weight),ties=fraction(distribution[observed],weight))


def report(label):
    groups = recompute(label)
    rows,_ = cases(label)
    tables = {k:[] for k in ("risk_order","loss_order","wins","best_loss")}
    actual = cost10 = 0
    for i in (0,10,20):
        block = groups[i:i+10]
        for k in tables:
            tables[k].append([])
        for g,r in zip(block,rows[i:i+10],strict=True):
            risk,loss = [],[]
            for t in RULES:
                e = [5*s-36*r[k][0] for s,k in zip(g["future"][t],MENU,strict=True)]
                risk.append(sum((x-y)**2 for x,y in combinations(e,2)))
                loss.append(r[g["frozen"][t]][0])
            choice = g["gate"]["routes"][0]
            actual += loss[choice]
            columns = [h["gate"]["routes"][0] for h in block]
            cost10 += sum(loss[c] for c in columns)
            tables["wins"][-1].append([int(loss[c]<r[g["best"]][0]) for c in columns])
            tables["best_loss"][-1].append([int(loss[c]==min(loss)) for c in columns])
            for name,outcome in [("risk_order",risk),("loss_order",loss)]:
                tables[name][-1].append([association([a[0] for a in h["gate"]["metrics"]],outcome)
                                         for h in block])
    return dict(actual_loss=actual,mean_loss_times10=cost10,comparisons={k:review(v) for k,v in tables.items()})


if __name__=="__main__":
    m = [[(i+2*j+i*j)%5 for i in range(6)] for j in range(6)]
    expected = Counter(sum(m[i][j] for i,j in enumerate(p)) for p in permutations(range(6)))
    check(counts(m)==expected)
    print(json.dumps({k:report(k) for k in LABELS},sort_keys=True,indent=2))
