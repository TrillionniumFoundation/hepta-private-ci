"""Determine what additional rankings can change the negative gate result."""
from collections import Counter
from itertools import combinations
import json

from contrast_gate_review import LABELS,MENU,RULES,recompute
from group_credit_review import bounds
from price_memory_review import FIXED,check,total
from week_share_review import ARMS,cases


def levels(table,order):
    return [min(p.index(key)+1 for p in table) for key in order]


def report(label):
    groups = recompute(label)
    rows,_ = cases(label)
    best = min((*FIXED,*ARMS),key=lambda k:(total(rows,k,0),-total(rows,k,1),k))
    for g,r in zip(groups,rows,strict=True):
        for name,k in [("E","best"),("F","F"),("V","V")]:
            r[name] = r[g[k]]
        ranks = []
        for t in RULES:
            q = g["future"][t]
            order = sorted(MENU,key=lambda a:(q[MENU.index(a)],a!=g["best"],MENU.index(a)))
            check(order[0]==g["frozen"][t])
            ranks.append(order)
        g["ranks"] = ranks
    references = ("G","E","F","V",best)
    cheap = min(references,key=lambda a:total(rows,a,0))
    high = max(references,key=lambda a:total(rows,a,1))
    for r in rows:
        r["hard"] = r[cheap][0],r[high][1]
    depth = []
    subsets = {}
    lower = Counter()
    for g,r in zip(groups,rows,strict=True):
        wins = [a for a in MENU if r[a][0]<r["E"][0]]
        lower[min(levels(g["ranks"],wins),default=0)] += 1
    def test(depth,subset):
        sizes = []
        for g in groups:
            allowed = sorted({a for i in subset for a in g["ranks"][i][:depth]})
            g["permitted"] = allowed
            sizes.append(len(allowed))
        upper = bounds(rows,groups,"permitted","hard")
        return dict(depth=depth,items=sum(sizes),maximum=max(sizes),**upper)
    for d in range(1,19):
        value = test(d,RULES)
        check(value["max_wins"]==sum(v for k,v in lower.items() if 0<k<=d))
        depth.append(value)
        if value["passes"]:
            break
    check(depth[-1]["passes"])
    for size in range(1,5):
        for subset in combinations(RULES,size):
            key = "".join(map(str,subset))
            for d in range(depth[-1]["depth"],19):
                # The number of groups with a winning action is a necessary condition.
                if sum(any(r[a][0]<r["E"][0] for t in subset for a in g["ranks"][t][:d])
                       for g,r in zip(groups,rows,strict=True))<24:
                    continue
                candidate = test(d,subset)
                if candidate["passes"]:
                    subsets[key] = candidate
                    break
    check(len(subsets)==15)
    return dict(depths=depth,first_rank=lower,subsets=subsets)


if __name__=="__main__":
    print(json.dumps({label:report(label) for label in LABELS},sort_keys=True,indent=2))
