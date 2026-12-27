"""All nonnegative real prices, arbitrary ties and ordered ties, on the widened family."""
from collections import Counter
from fractions import Fraction as F
from itertools import product
import json
from pathlib import Path
import sys

from threadpoolctl import threadpool_limits

from calendar_method import ANCHOR,WIDTH,REPLAY,RIDGE,mutate
from deferred_check import wire
from fremont_reference import recorded
from price_graph import check_year,edge
from price_trial import CONTROL,YEARS
from scale_audit import check
from settle_split_check import digest


def feasible(rows,ordered):
    # Lower and upper limits with two flags for excluded endpoints.
    out = {}
    for code,(a,h,_) in rows.items():
        lo,hi,sl,sh = F(0),None,False,False
        for alt,(b,z,_) in rows.items():
            tie_loses = ordered and alt<code
            if h==z:
                if a>b or (a==b and tie_loses):
                    break
                continue
            q = F(a-b,h-z)
            if h>z and q>=lo:
                sl = (q==lo and sl) or tie_loses
                lo = q
            if h<z and (hi is None or q<=hi):
                sh = (q==hi and sh) or tie_loses
                hi = q
            if hi is not None and (lo>hi or (lo==hi and (sl or sh))):
                break
        else:
            out[code] = (lo,hi,sl,sh)
    return out


def accepts(rec,x):
    lo,hi,a,b = rec
    return (x>lo or (x==lo and not a)) and (hi is None or x<hi or (x==hi and not b))


def meet(a,b):
    if a is None or b is None:
        return False
    lo = max(a[0],b[0])
    high = min([v[1] for v in (a,b) if v[1] is not None],default=lo+2)
    mid = (lo+high)/2
    return accepts(a,mid) and accepts(b,mid)


def verify(rows):
    any_tie = feasible(rows,False)
    fixed = feasible(rows,True)
    xs = sorted({t for v in any_tie.values() for t in v[:2] if t is not None})
    check(xs[0]==0)
    pts = xs+[(a+b)/2 for a,b in zip(xs,xs[1:])]+[xs[-1]+1]
    for x in pts:
        costs = {k:v[0]-x*v[1] for k,v in rows.items()}
        best = min(costs.values())
        ties = [k for k in costs if costs[k]==best]
        check(sorted(ties)==sorted(k for k,v in any_tie.items() if accepts(v,x)))
        check([min(ties)]==[k for k,v in fixed.items() if accepts(v,x)])
    return any_tie,fixed,len(pts)


def decor(book):
    return [[list(k),str(a),None if b is None else str(b),c,d] for k,(a,b,c,d) in sorted(book.items())]


def run(original,history,root):
    study = recorded("price_trial.json")
    wide = recorded("price_wide.json")
    codes = set(product(range(2),WIDTH,RIDGE,range(1,9),REPLAY))|{ANCHOR}
    prev,tab = [],[]
    for y,r,mark in zip(YEARS,study["years"],wide["replay"],strict=True):
        frame = check_year(y,original,history,root,r,codes,prev)
        check(digest(wire(list(frame.values())))==mark)
        tab.append(frame)
    x,xx,m = verify({k:v["total"] for k,v in tab[0].items()})
    y,yy,n = verify({k:v["total"] for k,v in tab[1].items()})
    bars = [min(r["totals"][k][0] for k in ("E0","W0")) for r in study["years"][1:]]
    limit = min(study["comparison"]["costs"][k][0] for k in CONTROL)
    floor = max(study["comparison"]["costs"][k][1] for k in CONTROL)
    live = []
    for u in sorted(codes):
        if not edge(tab[1],ANCHOR,u)["passed"]:
            continue
        a,h,_ = tab[1][u]["total"]
        if a>bars[0]:
            continue
        for v in sorted(codes):
            b,z,_ = tab[2][v]["total"]
            if b>bars[1] or a+b>=limit or h+z<floor or not edge(tab[2],u,v)["passed"]:
                continue
            live.append([a+b,-h-z,u,v])
    live.sort()
    check(wide["routes"]["full"]["sign"]==digest(wire(live)))
    dist = Counter()
    for _,_,a,b in live:
        dist[sum(i!=j for i,j in zip(a,b,strict=True))] += 1
    def support(left,right):
        return dict(entry=sum(a in left for _,_,a,b in live),exit=sum(b in right for _,_,a,b in live),
                    both=sum(a in left and b in right for _,_,a,b in live),
                    fixed=sum(meet(left.get(a),right.get(b)) for _,_,a,b in live),
                    intervals=[decor(left),decor(right)])
    return dict(possible=len(live),bound=[limit,floor],annual=bars,dist=dist,tests=[m,n],
                weak=support(x,y),ordered=support(xx,yy))


if __name__=="__main__":
    with threadpool_limits(limits=1):
        print(json.dumps(run(*map(Path,sys.argv[1:])),sort_keys=True,indent=2))
