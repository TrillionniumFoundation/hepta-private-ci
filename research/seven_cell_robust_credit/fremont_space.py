"""Post hoc necessary resources. Results here use future outcomes and are not deployable policies."""
from itertools import product
import json
from pathlib import Path
import sys

from fremont_reference import ARMS,amount,direct,recorded
from scale_audit import check


def total(cases,name):
    return [sum(t) for t in zip(*(r["whole"][name] for r in cases),strict=True)]


def support(row):
    check(row["proposed"] and row["margin"] in range(-5,6,2))
    return (5+row["margin"])//2


def choice(cases,mask):
    return [sum(t) for t in zip(*(v["whole"]["read" if v["proposed"] and mask>>support(v)&1
                                                else "keep"] for v in cases),strict=True)]


def all_gates(early,late):
    masks = list(range(64))
    rows = [early,late]
    table = {m:[choice(group,m) for group in rows] for m in masks}
    check(table[0]==[total(g,"keep") for g in rows] and table[63]==[total(g,"train") for g in rows])
    check(table[48]==[total(g,"selected") for g in rows])
    def better(x,y):
        return x[0]>=y[0] and x[1]<y[1]
    valid = {name:[m for m in masks if all(better(table[m][i],total(group,name))
                                           for i,group in enumerate(rows))] for name in ARMS}
    best = [[m for m in masks if table[m][i][1]==min(table[j][i][1] for j in masks)] for i in (0,1)]
    fees = [total(g,"selected")[2] for g in rows]
    same = [m for m in valid["selected"] if all(v[2]<=q for v,q in zip(table[m],fees,strict=True))]
    return dict(beats=valid,best_loss=best,beats_selected_at_its_budget=same,
                monotone={t:table[(64-2**t)] for t in range(7)})


def options(cases,role):
    selected = []
    for i,r in enumerate(cases):
        if not r["proposed"] and role!="all":
            continue
        a,b = r["whole"]["keep"],r["whole"]["read"]
        h,c,n = b[0]-a[0],b[1]-a[1],b[2]
        if h>0 or c<0:
            selected.append((h,c,n,i))
    return selected


def efficient(rows):
    best = None
    out = {}
    for h in sorted(rows,reverse=True):
        c,mask = rows[h]
        if best is None or c<best:
            best = c
            out[h] = (c,mask)
    return out


def dynamic(cases,role,cap=None):
    hits,cost,_ = total(cases,"keep")
    ledger = {0:{hits:(cost,0)}}
    for dh,dc,size,i in options(cases,role):
        # Descending capacity prevents reuse in this step.
        for q in sorted(ledger,reverse=True):
            target = q+size
            if cap is not None and target>cap:
                continue
            other = ledger.get(target,{})
            for h,(c,mask) in ledger[q].items():
                pair = (c+dc,mask|(1<<i))
                if h+dh not in other or pair<other[h+dh]:
                    other[h+dh] = pair
            ledger[target] = efficient(other)
    return [(h,c,q,mask) for q,r in ledger.items() for h,(c,mask) in r.items()]


def brute(cases,role):
    answer = set()
    allowed = [i for i,r in enumerate(cases) if role=="all" or r["proposed"]]
    for flags in product((0,1),repeat=len(allowed)):
        chosen = {i for i,v in zip(allowed,flags,strict=True) if v}
        h,c,q = [sum(t) for t in zip(*(r["whole"]["read" if i in chosen else "keep"]
                                      for i,r in enumerate(cases)),strict=True)]
        answer.add((h,c,q))
    return answer


def pareto(view):
    return {p for p in view if not any(v!=p and v[0]>=p[0] and v[1]<=p[1] and v[2]<=p[2] for v in view)}


def reconstruct(cases,p):
    h,c,q,mask = p
    subset = []
    totals = [0,0,0]
    for i,r in enumerate(cases):
        on = (mask>>i)&1
        if on:
            subset.append([r["year"],r["slot"]])
        value = r["whole"]["read" if on else "keep"]
        totals = [v+x for v,x in zip(totals,value,strict=True)]
    check(totals==[h,c,q])
    return dict(score=totals,read_groups=subset)


def discrete(cases,role,budget,hit_floor,loss_cap):
    points = dynamic(cases,role)
    within = [p for p in points if p[2]<=budget]
    loss = min(within,key=lambda p:(p[1],-p[0],p[2],p[3]))
    hits = min(within,key=lambda p:(-p[0],p[1],p[2],p[3]))
    legal = [p for p in points if p[0]>=hit_floor and p[1]<=loss_cap]
    required = min(legal,key=lambda p:(p[2],p[1],-p[0],p[3])) if legal else None
    exact = [p for p in points if p[2]<=budget and p[0]>=hit_floor]
    return dict(min_loss=reconstruct(cases,loss),max_hits=reconstruct(cases,hits),
                at_hits=min(v[1] for v in exact) if exact else None,
                best_without_budget=min(v[1] for v in points),
                lowest=reconstruct(cases,required) if required else None)


def hour(root,cases,budget,hit_floor,loss_cap):
    errors = []
    for y in sorted({r["year"] for r in cases}):
        groups,_ = direct(root,y,"C")
        for g,r in zip(groups,[r for r in cases if r["year"]==y],strict=True):
            d = list(map(amount,g))
            n = sum(x>20 for x in d)
            check(r["whole"]["keep"]==[len(d)-n,sum(d),0] and r["whole"]["read"]==[n,20*len(d),len(d)])
            errors.extend(d)
    h,c,_ = total(cases,"keep")
    first = None
    best = [h,c,0]
    if h>=hit_floor and c<=loss_cap:
        first = best
    for i,d in enumerate(sorted(errors,reverse=True),1):
        if d<=20:
            break
        h += 1
        c -= d-20
        if i<=budget:
            best = [h,c,i]
        if first is None and h>=hit_floor and c<=loss_cap:
            first = [h,c,i]
    return dict(at_budget=best,lowest=first)


def section(root,cases):
    target = [total(cases,v) for v in ARMS[1:]]
    hits = max(p[0] for p in target)
    bound = min(p[1] for p in target)-1
    q = total(cases,"selected")[2]
    test = dict(budget=q,hits=hits,loss_ceiling=bound)
    for role in ("eligible","all"):
        test[role] = discrete(cases,role,q,hits,bound)
    test["hour"] = hour(root,cases,q,hits,bound)
    return test


def audit(root):
    data = recorded("fremont_offline.json")["cases"]
    early,late = data[:56],data[56:]
    check(max(v["year"] for v in early)==2019 and min(v["year"] for v in late)==2020)
    count = 0
    for i in range(0,len(data),8):
        subset = data[i:i+8]
        for role in ("eligible","all"):
            check(pareto({p[:3] for p in dynamic(subset,role)})==pareto(brute(subset,role)))
            count += 1
    return dict(early=section(root,early),late=section(root,late),masks=all_gates(early,late),verified=count)


if __name__=="__main__":
    print(json.dumps(audit(Path(sys.argv[1])),sort_keys=True,indent=2))
