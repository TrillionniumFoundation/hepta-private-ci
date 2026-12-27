"""Score one already committed three-year policy. Ranking receives only a list of dated cache values."""
from collections import defaultdict
from itertools import groupby
from pathlib import Path
import sys
from time import perf_counter_ns as now

from deferred_check import wire
from fremont_rank_review import independent,sufficient
from fremont_rank_score import Kernel,NAMES,allocate,fit
from fremont_rank_stage import BLOCKS,LOCK,add,freeze,path
from fremont_reference import YEARS,amount,direct,recorded
from scale_audit import check
from settle_split_check import digest


def schedule(c):
    public = defaultdict(list)
    private = {}
    for g,part in enumerate(c):
        for t,x,y in part:
            check(t not in private)
            public[t[:10]].append((g,t,x))
            private[t] = abs(y-x)
    days = [sorted(public[d],key=lambda row:row[1]) for d in sorted(public)]
    return days,private


def daily(model,days,kernel):
    stamps,times = {},{}
    for name in NAMES:
        t = now()
        picks = []
        for row in days:
            places = allocate(name,row,len(row)//4,model,kernel)
            picks.extend(row[j][1] for j in places)
        times[name] = now()-t
        stamps[name] = picks
    return stamps,times


def objective(picks,loss):
    active = set(picks)
    check(len(picks)==len(active) and active<=loss.keys())
    hits = sum((stamp in active)==(d>20) for stamp,d in loss.items())
    cost = sum(20 if stamp in active else d for stamp,d in loss.items())
    return [hits,cost,len(picks)]


def confirm(name,model,raw,selected):
    key = independent(name,model)
    dated = sorted((t[0],g,t) for g,part in enumerate(raw) for t in part)
    checked,actions = [],[]
    for day,items in groupby(dated,key=lambda r:r[0][:10]):
        rows = list(items)
        q = len(rows)//4
        # Pop the best one at a time. The calendar is the secondary key.
        remaining = {t[0]:key(g,t[1]) for _,g,t in rows}
        chosen = []
        for _ in range(q):
            hour = min(remaining,key=lambda u:(-remaining[u],u))
            chosen.append(hour)
            del remaining[hour]
        actions.extend(sorted(chosen))
        misses = sum(amount(t)>20 for _,_,t in rows)
        repaired = sum(amount(t)>20 for s,_,t in rows if s in chosen)
        hits = len(rows)-misses+2*repaired-q
        cost = sum(amount(t) for _,_,t in rows)+20*q-sum(amount(t) for s,_,t in rows if s in chosen)
        checked.append([hits,cost,q])
    check(actions==selected)
    return add(checked)


def evaluate(ab,c,y,programs,kernel):
    a,b = [direct(ab,y,p)[1] for p in "AB"]
    combined = [p+q for p,q in zip(a,b,strict=True)]
    model = fit(combined)
    reference = sufficient(combined)
    anchor = recorded(LOCK)["years"][str(y)]["AB"]
    check(digest(wire(model))==anchor==digest(wire(reference)))
    raw,_ = direct(c,y,"C")
    days,private = schedule(raw)
    quota = sum(len(row)//4 for row in days)
    selections,times = daily(model,days,kernel)
    scores = {}
    for name,picks in selections.items():
        scores[name] = objective(picks,private)
        check(len(picks)==quota and scores[name]==confirm(name,reference,raw,picks))
    change = {m:{n:len(set(selections[m])^set(selections[n])) for n in NAMES} for m in NAMES}
    trace = {n:digest(wire(v)) for n,v in selections.items()}
    report = dict(days=len(days),count=len(private),reads=quota,schedule=digest(wire(days)),
                  fit=anchor,actions=trace,flips=change,programs=programs,scores=scores)
    return report,times


def limit(folder,expected):
    check(folder.is_dir() and not folder.is_symlink())
    check({f.name for f in folder.iterdir()}==expected and
          all(f.is_file() and not f.is_symlink() for f in folder.iterdir()))


def release(n,ab,c,native):
    plan = freeze(n)
    check(wire(plan)==wire(recorded(path(n))))
    limit(ab,{f"{y}{p}.csv" for y in YEARS for p in "AB"})
    limit(c,{f"{y}C.csv" for y in BLOCKS[n]})
    kernel = Kernel(native)
    try:
        reports,timing = {},{}
        for y in BLOCKS[n]:
            reports[y],timing[y] = evaluate(ab,c,y,plan["years"][str(y)],kernel)
        check(kernel.calls=={"load_score":4*sum(r["count"] for r in reports.values())})
        return dict(block=n,frozen=digest(wire(plan)),years=reports,operations=kernel.calls),timing
    finally:
        kernel.close()


if __name__=="__main__":
    n,a,c,image,timefile = sys.argv[1:]
    result,times = release(int(n),Path(a),Path(c),Path(image))
    with Path(timefile).open("xb") as dst:
        dst.write(wire(times))
    sys.stdout.buffer.write(wire(result))
