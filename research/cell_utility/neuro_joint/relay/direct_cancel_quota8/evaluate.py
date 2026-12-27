"""Complete labels enter only after the paid-only forecast hashes match."""
from collections import Counter
from fractions import Fraction as F
from ..direct_repeated.study import check
from ..direct_cancel_shift8.score import Q,FACTOR,UNIT,BYTE,READ,SCOPES
from .service import (STATIC,PERIODS,ORDERS,PANELS,QUOTAS,PRIMARY,status,key,sender)


TAGS = tuple(STATIC)+("local","sync")
GROUPS = ("all","paid","unverified","after_cap","later","past_paid","today_paid",
          "past_after","today_after")
VIEWS = ("all","paid")


def loss(v,y):
    check(sum(v)==Q and min(v)>=0 and 0<=y<3,"score")
    return sum((entry-Q*int(j==y))**2 for j,entry in enumerate(v))*FACTOR


def floor(counts):
    n = sum(counts)
    return n-F(sum(v*v for v in counts),n) if n else F(0)


def panel(records,labels,quota,receipt):
    total = {g:[0]*len(TAGS) for g in GROUPS}
    counts = Counter({g:0 for g in GROUPS})
    purchases = Counter()
    frequencies = {v:{k:[0,0,0] for k in PERIODS} for v in VIEWS}
    pairs = {g:[0,0,0] for g in GROUPS}
    seen = set()
    for item,c,p,a,b,actual in records:
        check(item not in seen and p==key(item[1],"period") and c==sender(item[0]),"route")
        seen.add(item)
        y = labels[item]
        paid = p!="3" and purchases[c,p]<quota
        check(actual==(y if paid else None),"reconciled")
        frequencies["all"][p][y] += 1
        if paid:
            purchases[c,p] += 1
            frequencies["paid"][p][y] += 1
            groups = ("all","paid","past_paid" if p=="1" else "today_paid")
        elif p=="3":
            groups = ("all","unverified","later")
        else:
            groups = ("all","unverified","after_cap","past_after" if p=="1" else "today_after")
        rows = [tab[p] for tab in STATIC.values()]+[a,b]
        scores = [loss(r,y) for r in rows]
        for g in groups:
            counts[g] += 1
            total[g] = [u+v for u,v in zip(total[g],scores,strict=True)]
            pairs[g][0 if scores[-1]<scores[-2] else 1 if scores[-1]==scores[-2] else 2] += 1
    check(seen==set(labels),"all appointments")
    check(counts["paid"]==sum(purchases.values())==receipt["local"]["calls"]==receipt["sync"]["calls"],"calls")
    check(counts["past_paid"]==receipt["sync"]["tally"].get("1",0),"past")
    check(counts["today_paid"]==receipt["sync"]["tally"].get("2",0),"date")
    return dict(counts=counts,loss=total,pairs=pairs,frequencies=frequencies,
                wire=receipt["sync"]["bytes"])


def combine(items):
    counts = {g:sum(t["counts"][g] for t in items) for g in GROUPS}
    wire = sum(t["wire"] for t in items)
    def merged(field,g):
        return [sum(row) for row in zip(*(v[field][g] for v in items),strict=True)]
    losses = {g:merged("loss",g) for g in GROUPS}
    pairs = {g:merged("pairs",g) for g in GROUPS}
    for full,a,b in (("all","paid","unverified"),("unverified","after_cap","later"),
                     ("after_cap","past_after","today_after"),("paid","past_paid","today_paid")):
        check(counts[full]==counts[a]+counts[b],"partition")
        check(losses[full]==[x+y for x,y in zip(losses[a],losses[b],strict=True)],"loss partition")
    purchases = counts["paid"]*READ
    verification = counts["unverified"]*READ
    start = len(items)*2000*READ
    forecasts = {}
    for g in VIEWS:
        best = sum((floor(t["frequencies"][g][p]) for t in items for p in PERIODS),F(0))
        upper = losses[g][0]-UNIT*best
        row = dict(zip(TAGS,losses[g],strict=True))
        check(all(UNIT*best<=row[k] for k in STATIC),"constant floor")
        bill = {}
        for learner,charge in (("local",0),("sync",wire*BYTE)):
            cost = charge+purchases
            comparable = {k:row[k]-row[learner] for k in STATIC}
            paid = {k:v-cost for k,v in comparable.items()}
            bill[learner] = dict(equal=comparable,net=paid,census_net=paid["default"]-start,
                                 pay_missing=paid["default"]-verification if g=="all" else None,
                                 service=(counts[g]*2*UNIT-row[learner])-cost)
        gain = row["local"]-row["sync"]
        forecasts[g] = dict(by_rule=bill,local_equal=gain,local_net=gain-wire*BYTE,
                            constant_ceiling=[upper.numerator,upper.denominator])
    passed = all(v["local_net"]>0 and v["by_rule"]["sync"]["net"]["default"]>0
                 for v in forecasts.values())
    return dict(counts=counts,loss=losses,pairs=pairs,wire=wire,views=forecasts,success=passed)


def audit(fx,choice,traces):
    results = {}
    calls = 0
    for order in ORDERS:
        partial = {}
        for side in PANELS:
            ref = traces[order,side,PRIMARY]
            check(len({k for k,*_ in ref})==len(ref),"distinct")
            labels = {k:status(fx.tools,k) for k,*_ in ref}
            calls += len(labels)
            for k in QUOTAS:
                receipt = choice[f"{order}/{side}/{k}"]
                partial[side,k] = panel(traces[order,side,k],labels,k,receipt)
        for scope,members in SCOPES.items():
            results[order+"/"+scope] = {str(k):combine([partial[side,k] for side in members])
                                         for k in QUOTAS}
    check(calls==22208,"audit calls")
    return dict(audit_calls=calls,tags=list(TAGS),primary=PRIMARY,scenarios=results,
                success=all(v[str(PRIMARY)]["success"] for v in results.values()))
