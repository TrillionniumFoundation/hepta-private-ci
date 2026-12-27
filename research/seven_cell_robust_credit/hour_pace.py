"""Exact lower bounds on transfer between buckets, plus a constant-rate ablation."""
from itertools import combinations,product
from pathlib import Path
import sys

from deferred_check import wire
from fremont_reference import amount,direct,recorded
from hour_develop import settle,totals
from hour_numeric import Kernel,actions,budget,scoring
from scale_audit import check
from settle_split_check import digest


def frontier(buckets,counts):
    chosen = []
    missed = []
    for b,q in zip(buckets,counts,strict=True):
        desc = sorted(b,reverse=True)
        check(0<=q<=len(desc))
        chosen.extend(desc[:q])
        missed.extend(desc[q:])
    hit = sum(d>20 for d in chosen)+sum(d<=20 for d in missed)
    loss = sum(missed)+20*len(chosen)
    path = [[hit,loss]]
    for add,drop in zip(sorted(missed,reverse=True),sorted(chosen)):
        if add<=drop:
            break
        loss -= add-drop
        hit += 2*(int(add>20)-int(drop>20))
        path.append([hit,loss])
    return path


def brute():
    n = 0
    for vals in product([0,20,21,50],repeat=4):
        for quota in product(range(3),range(2),range(2)):
            seq = frontier([vals[:2],vals[2:3],vals[3:]],quota)
            for cap in range(3):
                best = [0,1000000]
                for pos in combinations(range(4),sum(quota)):
                    new = [sum(i<2 for i in pos),int(2 in pos),int(3 in pos)]
                    if sum(max(0,x-y) for x,y in zip(new,quota))>cap:
                        continue
                    h = sum((i in pos)==(d>20) for i,d in enumerate(vals))
                    c = sum(20 if i in pos else d for i,d in enumerate(vals))
                    best = [max(h,best[0]),min(c,best[1])]
                check(best==seq[min(cap,len(seq)-1)])
                n += 1
    return n


def gap(buckets,counts,target):
    seq = frontier(buckets,counts)
    m = next(i for i,(h,c) in enumerate(seq) if h>=target["hits"] and c<=target["loss_ceiling"])
    check(seq[-1]==target["hour"]["at_budget"][:2])
    return dict(unmoved=seq[0],moves=m,prior=seq[m-1] if m else None,enough=seq[m],
                optimum_moves=len(seq)-1,optimal=seq[-1],curve=digest(wire(seq)))


def section(source,lib,years,label):
    reference = recorded("hour_develop.json")
    target = recorded("fremont_space.json")[label]
    old = reference["years"]
    counts = [old[str(y)]["old"][2] for y in years]
    day_counts = [n for y in years for n in old[str(y)]["same"]["quota"]]
    check(sum(counts)==sum(day_counts)==target["budget"])
    weekly = []
    by_year = []
    by_day = []
    for y in years:
        rows = sorted(t for group in direct(source,y,"C")[0] for t in group)
        truth = {t[0]:amount(t) for t in rows}
        days = scoring([(s,x) for s,x,_ in rows],[(28,0,16)],lib)
        by_year.append(list(truth.values()))
        by_day.extend([[truth[t] for t,_ in batch] for batch in days])
        weekly.append((days,truth))
    bounds = {"years":gap(by_year,counts,target),"days":gap(by_day,day_counts,target)}
    for unit,record in (("years","year_truth"),("days","daily_truth")):
        check(bounds[unit]["unmoved"]==reference["periods"][label]["same"][record][:2])
    # Entire task list and period total supplied, no individual year's answer used for pacing.
    size = sum(map(len,by_year))
    seen = 0
    equal = []
    for rows in by_year:
        prev = seen
        seen += len(rows)
        equal.append(seen*sum(counts)//size-prev*sum(counts)//size)
    check(sum(equal)==sum(counts))
    new = []
    for q,(days,truth) in zip(equal,weekly,strict=True):
        caps = budget(list(map(len,days)),q,lib)
        new.append([settle(truth,actions(days,caps,lambda row:row[i])) for i in (0,1)])
    out = {"years":list(years),"old":counts,"pacing":equal,"scores":new,
           "moved":sum(max(0,v-u) for v,u in zip(equal,counts,strict=True)),
           "year_oracle":frontier(by_year,equal)[0],
           "X":totals(row[0] for row in new),"A16":totals(row[1] for row in new)}
    return dict(bounds=bounds,constant=out)


def main(source,native):
    lib = Kernel(native)
    try:
        rows = {label:section(source,lib,block,label) for label,block in
                (("early",range(2013,2020)),("late",range(2020,2025)))}
        return dict(blocks=rows,cases=brute(),native=lib.calls)
    finally:
        lib.close()


if __name__=="__main__":
    sys.stdout.buffer.write(wire(main(*map(Path,sys.argv[1:]))))
