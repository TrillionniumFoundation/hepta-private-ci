"""Evaluate only after freezing complete sets and offset witnesses."""
from collections import Counter
from fractions import Fraction as F
from itertools import product
from math import comb
from prefix import root
from ..direct_repeated.study import check,bit,serialize
from ..direct_repeated.scoring import price
from .envelope import admitted,observed


def signed_cost(ep):
    charges = [price(ep[k]) for k in ("agent_cost","user_cost")]
    check(None not in charges,"prices")
    return sum(charges)


def improvements(retail):
    return {(k,t):(bit(rows[1][t])-bit(rows[2][t]),signed_cost(rows[1][t])-signed_cost(rows[2][t]))
            for k,rows in retail.items() for t in range(4)}


def score(selected,delta):
    h = sum(delta[k][0] for k in selected)
    price_delta = sum(delta[k][1] for k in selected)
    complete = sum(n==4 for n in Counter(k for k,_ in selected).values())
    # Every partially changed task still has exactly one switch, including the entry.
    return dict(success_delta=h,net10_delta=10*h+complete,cost_delta=price_delta,
                switches_avoided=complete)


def ranges(items):
    return {k:(min(item[k] for item in items),max(item[k] for item in items)) for k in items[0]}


def arbitrary(retail,delta):
    dp = Counter({(0,0,0):1})
    for k in sorted(retail):
        local = Counter()
        for mask in product((0,1),repeat=4):
            chosen = [(k,t) for t,x in enumerate(mask) if x]
            row = score(chosen,delta)
            local[len(chosen),row["success_delta"],row["net10_delta"]] += 1
        nextdp = Counter()
        for (n,h,g),v in dp.items():
            for (m,k2,r),w in local.items():
                if n+m<=5:
                    nextdp[n+m,h+k2,g+r] += w*v
        dp = nextdp
    entries = sorted((h,g,v) for (n,h,g),v in dp.items() if n==5)
    check(sum(row[2] for row in entries)==comb(len(delta),5),"mass")
    diffs = sorted(c for _,c in delta.values())
    return dict(histogram=entries,success_delta=[entries[0][0],entries[-1][0]],
                net10_delta=[min(q for _,q,_ in entries),max(q for _,q,_ in entries)],
                cost_delta=[sum(diffs[:5]),sum(diffs[-5:])])


def assess(all_tasks,starts,sets):
    delta = improvements(all_tasks["retail"])
    anchor = dict(successes=sum(bit(ep) for tasks in all_tasks.values() for panel in tasks.values()
                                for ep in panel[2]),switches=len(all_tasks["retail"]),
                  price=sum(signed_cost(ep) for tasks in all_tasks.values() for panel in tasks.values()
                            for ep in panel[2]))
    anchor["net10"] = 10*anchor["successes"]-anchor["switches"]
    rows = {k:score(k,delta) for k in sets}
    ids = {k:i for i,k in enumerate(sorted(sets))}
    at_zero = admitted(sets,0)[0]
    def entry(k):
        width,strict,shift,*_ = sets[k]
        return dict(id=ids[k],width_us=width,strict=strict,shift_us=shift,**rows[k])
    def summary(keys):
        return dict(sets=len(keys),limits=ranges([rows[k] for k in keys]))
    def first(predicate):
        return min(((v[0],v[1]) for k,v in sets.items() if predicate(k)),default=None)
    radii = {str(v):summary(admitted(sets,None if v is None else v*1000000))
             for v in (0,60,600,3600,None)}
    ordered = sorted(sets,key=lambda k:(sets[k][0],sets[k][1],ids[k]))
    grid = []
    for shifts in product((-1,0,1),repeat=3):
        k = observed(starts,[3600000000*s for s in shifts],5)
        check(k in admitted(sets,3600000000),"grid inclusion")
        grid.append(dict(hours=shifts,id=ids[k],**rows[k]))
    single = []
    for i in range(3):
        keys = tuple(sorted(k for _,k in sorted((v[i],k) for k,v in starts.items())[:5]))
        single.append(dict(teacher=i,id=ids[keys],**rows[keys]))
    return serialize(dict(anchor=anchor,zero=entry(at_zero),critical=[entry(k) for k in ordered],
                          radii=radii,grid=grid,single=single,
                          first_change=first(lambda k:k!=at_zero),
                          first_nonpositive=first(lambda k:rows[k]["net10_delta"]<=0),
                          first_negative=first(lambda k:rows[k]["net10_delta"]<0),
                          arbitrary=arbitrary(all_tasks["retail"],delta)))
