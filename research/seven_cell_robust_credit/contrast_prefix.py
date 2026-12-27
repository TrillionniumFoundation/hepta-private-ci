"""Minimum combined prefix lengths, including unequal and zero lengths."""
from itertools import product
import json

from contrast_gate_review import LABELS,MENU,RULES,recompute
from group_credit_review import bounds
from price_memory_review import FIXED,check,total
from week_share_review import ARMS,cases


def panels(label):
    groups = recompute(label)
    rows,_ = cases(label)
    best = min((*FIXED,*ARMS),key=lambda k:(total(rows,k,0),-total(rows,k,1),k))
    for g,r in zip(groups,rows,strict=True):
        for key,source in (("F","F"),("V","V"),("E","best")):
            r[key] = r[g[source]]
        def ranks(t):
            return sorted(MENU,key=lambda a:(g["future"][t][MENU.index(a)],a!=g["best"],MENU.index(a)))
        g["rank"] = [ranks(t) for t in RULES]
    refs = ("G","E","F","V",best)
    low = min(refs,key=lambda k:total(rows,k,0))
    high = max(refs,key=lambda k:total(rows,k,1))
    for r in rows:
        r["hard"] = r[low][0],r[high][1]
    masks = []
    for t in RULES:
        accum = [0]
        for j in range(18):
            q = sum(1<<i for i,(g,r) in enumerate(zip(groups,rows,strict=True))
                    if r[g["rank"][t][j]][0]<r["E"][0])
            accum.append(accum[-1]|q)
        masks.append(accum)
    return rows,groups,masks


def union(masks,limits):
    common = 0
    for row,h in zip(masks,limits,strict=True):
        common |= row[h]
    return common.bit_count()


def examine(panel,limits):
    rows,groups,masks = panel
    sizes = []
    for g in groups:
        g["prefix"] = sorted({k for t,d in enumerate(limits) for k in g["rank"][t][:d]})
        sizes.append(len(g["prefix"]))
    result = bounds(rows,groups,"prefix","hard")
    check(result["max_wins"]==union(masks,limits))
    return dict(size=sum(sizes),maximum=max(sizes),**result)


def report():
    data = [panels(label) for label in LABELS]
    record = []
    witnesses = []
    for size in range(1,13):
        hist = []
        for limits in product(range(size+1),repeat=4):
            if sum(limits)!=size:
                continue
            score = [union(m,limits) for _,_,m in data]
            hist.append(min(score))
            if min(score)>=24:
                details = [examine(d,limits) for d in data]
                if all(t["passes"] for t in details):
                    witnesses.append(dict(depth=limits,details=details))
        record.append(dict(size=size,checked=len(hist),best=min(30,max(hist)),
                           plausible=sum(t>=24 for t in hist)))
        if witnesses:
            break
    check(bool(witnesses))
    return dict(history=record,witnesses=witnesses)


if __name__=="__main__":
    print(json.dumps(report(),sort_keys=True,indent=2))
