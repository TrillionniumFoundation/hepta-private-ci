"""Retrospective granularity and information ablations on an already revealed station."""
from collections import defaultdict
from datetime import date
from itertools import product
from pathlib import Path
import sys

from deferred_check import wire
from fremont_reference import YEARS,amount,decision,direct,recorded
from hour_numeric import Kernel,actions,budget,scoring
from scale_audit import check
from settle_split_check import digest

DEV = tuple(product((7,14,28,56,128),(0,1),(0,1,4,8,16)))
FIXED = {"A16":(28,0,16),"A8":(28,0,8),"A4":(28,0,4),"D4":(28,1,4),"S8":(14,0,8)}
MEASURES = ("X",*FIXED,"daily_truth","year_truth")


def settle(truth,chosen):
    reads = set(chosen)
    check(reads<=set(truth) and len(reads)==len(chosen))
    return [sum((stamp in reads)==(err>20) for stamp,err in truth.items()),
            sum(20 if stamp in reads else err for stamp,err in truth.items()),len(reads)]


def totals(seq):
    return [sum(x) for x in zip(*seq,strict=True)]


def variants(pairs):
    # Preserve all 50 exploratory arms including the unshrunk and long-window ones.
    past = defaultdict(list)
    rows = defaultdict(list)
    for stamp,x in pairs:
        day = date.fromisoformat(stamp[:10])
        slot = (stamp[11:],day.weekday()>=5)
        history = past[slot]
        keys = []
        for days,same in product((7,14,28,56,128),(0,1)):
            observed = [abs(x-v) for dt,v in history
                        if (day-dt).days<=days and (not same or day.weekday()==dt.weekday())]
            m,n = sum(observed),len(observed)
            for p in (0,1,4,8,16):
                keys.append((4*m+p*(x+20))/(n+p) if n+p else x)
        rows[day].append((stamp,keys))
        history.append((day,x))
    return list(rows.values())


def oracle(truth,days,counts):
    return [stamp for rows,q in zip(days,counts,strict=True)
            for stamp in sorted((s for s,_ in rows),key=lambda s:(-truth[s],s))[:q]]


def compare(root,year,lib):
    a,b = [direct(root,year,p)[1] for p in "AB"]
    flags = [decision(x,y)[0]["selected"] for x,y in zip(a,b,strict=True)]
    groups = direct(root,year,"C")[0]
    whole = sorted(s for g,k in zip(groups,flags,strict=True) if k for s,_,_ in g)
    visible = sorted((s,x) for g in groups for s,x,_ in g)
    truth = {t[0]:amount(t) for g in groups for t in g}
    check(len(visible)==len(truth))
    series = scoring(visible,tuple(FIXED.values()),lib)
    dev = variants(visible)
    sizes = list(map(len,series))
    check(sizes==list(map(len,dev)))
    main = budget(sizes,len(whole),lib)
    old = settle(truth,whole)
    saved = recorded("fremont_offline.json")["cases"]
    check(old==totals(r["whole"]["selected"] for r in saved if r["year"]==year))
    report = {"old":old}
    profiles = {}
    for lane,daily in (("same",main),("quarter",[c//4 for c in sizes])):
        picked = {name:actions(series,daily,lambda row:row[i]) for i,name in enumerate(("X",*FIXED))}
        picked["daily_truth"] = oracle(truth,series,daily)
        picked["year_truth"] = sorted(sorted(truth,key=lambda t:(-truth[t],t))[:sum(daily)])
        scores = {name:settle(truth,pos) for name,pos in picked.items()}
        check(scores["daily_truth"][1]>=scores["year_truth"][1] and
              all(v[2]==sum(daily) and scores["daily_truth"][0]>=v[0] and
                  scores["daily_truth"][1]<=v[1] for label,v in scores.items() if label!="year_truth"))
        report[lane] = dict(quota=daily,score=scores,actions=digest(wire(picked)),
                            changed={k:len(set(pos)^set(picked["X"])) for k,pos in picked.items()})
        profiles[lane] = [settle(truth,actions(dev,daily,lambda row:row[i])) for i in range(len(DEV))]
    return report,profiles


def run(root,native):
    lib = Kernel(native)
    try:
        years = {}
        dev = {}
        for year in YEARS:
            years[year],dev[year] = compare(root,year,lib)
        periods = {}
        for key,include in (("early",range(2013,2020)),("late",range(2020,2025)),("all",YEARS)):
            block = [years[y] for y in include]
            r = {"old":totals(row["old"] for row in block)}
            for lane in ("same","quarter"):
                r[lane] = {method:totals(row[lane]["score"][method] for row in block) for method in MEASURES}
            periods[key] = r
        swept = {}
        for lane in ("same","quarter"):
            values = []
            for i,params in enumerate(DEV):
                def dif(y):
                    ours = dev[y][lane][i]
                    x = years[y][lane]["score"]["X"]
                    return [ours[0]-x[0],x[1]-ours[1]]
                rows = [dif(y) for y in YEARS]
                values.append([list(params),*totals(rows),sum(g[1]>0 for g in rows),sum(g[0]>=0 for g in rows)])
            swept[lane] = values
        return dict(periods=periods,sweep=swept,years=years,operations=lib.calls)
    finally:
        lib.close()


if __name__=="__main__":
    sys.stdout.buffer.write(wire(run(*map(Path,sys.argv[1:]))))
