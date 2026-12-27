"""Use the published request clock, precommitted mask and released histograms."""
from collections import Counter
from fractions import Fraction as F
from ..direct_repeated.study import check
from ..direct_cancel_exposure8.clock import clock
from ..direct_cancel_quota8.service import INITIAL,PERIODS,QUOTAS,ORDERS,PANELS
from ..direct_cancel_quota8.evaluate import SCOPES
from .limit import LAW,capacity,moments,increment,pack,tests


VIEWS = ("paid","all")


def profile(points,quota):
    bins = Counter()
    for p,c,counts in points:
        cap = quota if p!="3" else 0
        L = min(counts[c],cap)
        M = sum(min(n,cap) for n in counts)-L
        bins[p,c,L,M,counts[c]<cap] += 1
    return bins


def gains(classes,cube):
    rows = {(law,view):Counter() for law in LAW for view in VIEWS}
    bits = {v:Counter() for v in VIEWS}
    period = {p:tuple(map(sum,zip(*classes[p],strict=True))) for p in PERIODS}
    for (p,c,L,M,bought),count in cube.items():
        h = period[p]
        h0,h1,h2 = sorted(h,reverse=True)
        check(h2==0,"binary support required for the bit bound")
        width = (capacity(h0,h1,L,M)-1).bit_length()
        n = sum(h)
        own = tuple(classes[p][c])
        D,V = moments(h,INITIAL[p])
        nonpool,_ = moments(own,INITIAL[p])
        local = increment(h,L)
        synced = increment(h,L+M)
        diff = V*n*M/((n-1)*(n-L)*(n-L-M)) if n>1 else F(0)
        check(diff==synced-local,"pool increment")
        owner = increment(own,L)
        for view in VIEWS if bought else ("all",):
            bits[view][str(width)] += count
            for law,start,a,b in (("owner",nonpool,owner,owner),
                                  ("pool",D,local,synced),("iid",D,F(0),F(0))):
                row = rows[law,view]
                row["n"] += count
                row["fixed"] += count*start
                row["local"] += count*(start+a)
                row["sync"] += count*(start+b)
    return rows,bits


def scope(panels):
    acquired = sum(v[2] for v in panels)
    sent = sum(v[3] for v in panels)
    total = sum(v[4] for v in panels)
    check(acquired and sent and total>=acquired,"quantities")
    display = {}
    width = {}
    for view in VIEWS:
        sizes = sum((v[1][view] for v in panels),Counter())
        width[view] = dict(sizes)
        check(sum(sizes.values())==(acquired if view=="paid" else total),"coverage")
        display[view] = {}
        for law in LAW:
            entries = [v[0][law,view] for v in panels]
            row = {k:sum(v[k] for v in entries) for k in ("n","fixed","local","sync")}
            check(sum(sizes.values())==row["n"],"law")
            item = tests(row,acquired,sent,len(panels),total,view=="paid")
            display[view][law] = dict(tests=item,**{k:pack(row[k]) for k in ("fixed","local","sync")})
    return dict(calls=acquired,wire=sent,events=total,deployments=len(panels),bits=width,views=display)


def score(streams,previous,chosen):
    outcomes = {}
    for order in ORDERS:
        panels = {}
        for side in PANELS:
            name = order+"/"+side
            points,summary = clock(streams[side],order)
            info = previous[name]
            check(summary["clock"]==info["clock"] and summary["stats"]==info["stats"],"clock")
            for k in QUOTAS:
                item = chosen[name+"/"+str(k)]
                cube = profile(points,k)
                p = Counter()
                for (period,c,L,M,paid),count in cube.items():
                    if paid:
                        p[period] += count
                n = sum(p.values())
                wire = 644*summary["stats"]["barriers"]
                for arm in ("local","sync"):
                    check(item[arm]["calls"]==n and p==item[arm]["tally"],"payment")
                    check(item[arm]["bytes"]==(wire if arm=="sync" else 0),"traffic")
                rows,bits = gains(info["classes"],cube)
                panels[side,k] = (rows,bits,n,wire,len(points))
        for tag,members in SCOPES.items():
            outcomes[order+"/"+tag] = {str(k):scope([panels[side,k] for side in members]) for k in QUOTAS}
    return outcomes
