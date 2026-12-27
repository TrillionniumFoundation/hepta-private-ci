"""Compare both builds on the 12-year series. Partial panels and retries do not qualify."""
from collections import Counter
import json
from pathlib import Path
import sys

from deferred_check import wire
from fremont_reference import YEARS,recorded
from fremont_timing_report import MAX,report
from scale_audit import check
from selector_fremont import BUILDS,audit,order
from selector_report import use
from settle_split_check import digest


def export(root,build,years):
    check(build in BUILDS)
    folder = root/build
    for year in years:
        row = json.loads((folder/f"{year}.json").read_bytes())
        check(not (folder/f"{year}.error").exists())
        for k,value in audit(folder,year,build).items():
            check(wire(value)==wire(row[k]))
        check(row["build"]==build and row["year"]==year)
        yield row


def sequence(root):
    rows = [(int(y),key,int(code),int(start),int(end))
            for y,key,code,start,end in [s.split() for s in (root/"order").read_text().splitlines()]]
    base = rows[0][3]
    return [[y,k,a-base,b-base] for y,k,code,a,b in rows if code==0 and len(rows)==24]


def compare(panels,history,source):
    check(set(panels)==set(BUILDS) and len(history)==24 and history[0][2]==0)
    previous = 0
    expected = [(y,k) for y in YEARS for k in order(y)]
    for (year,k),(y,b,start,end) in zip(expected,history,strict=True):
        check((year,k)==(y,b) and previous<=start<end)
        previous = end
        trial = panels[k][y-YEARS.start]
        check(trial["year"]==y and trial["build"]==k and end-start>trial["wall_ns"])
    all_stamps = set()
    totals = {}
    for label,rows in panels.items():
        one = report(rows,source,build=label)
        check(one["operational_same_host"] and one["slots"]==96 and one["restores"]==192)
        for r in rows:
            check(r["after"]["memory.swap.peak"]==0 and r["after"]["pids.peak"]<=256)
            all_stamps.update(r["actor"]["stamps"])
        totals[label] = dict(one,group_cpu_us=sum(use(r) for r in rows),
                             peak=max(r["after"]["memory.peak"] for r in rows),
                             runtime_ns=sum(r["wall_ns"] for r in rows))
    check(len(all_stamps)==192)
    pairs = []
    deadline = Counter()
    for a,b in zip(*[panels[k] for k in BUILDS],strict=True):
        y = a["year"]
        check(y==b["year"] and a["cpu"]==b["cpu"] and a["limits"]==b["limits"])
        for role in ("actor","judge"):
            check(all(a[role][key]==b[role][key] for key in ("mode","role","cases","counts")))
        check(a["actor"]["binary"]!=b["actor"]["binary"] and a["actor"]["protocol"]==b["actor"]["protocol"])
        delta = []
        for x,t in zip(a["actor"]["elapsed_ns"],b["actor"]["elapsed_ns"],strict=True):
            delta.append(x-t)
            deadline[("on" if x<=MAX else "late")+"_"+("on" if t<=MAX else "late")] += 1
        pairs.append(dict(year=y,first=order(y)[0],saved_ns=sum(delta),faster=sum(v>0 for v in delta),
                          saved_cpu_us=use(a)-use(b)))
    return dict(actions_identical=True,unique_starts=len(all_stamps),order=digest(wire(history)),
                transitions=deadline,differences=pairs,totals=totals)


if __name__=="__main__":
    args = sys.argv[1:]
    if args[:1]==["export"]:
        home,build,first,last = args[1:]
        result = list(export(Path(home),build,range(int(first),int(last))))
        sys.stdout.buffer.write(wire(result))
    elif args[:1]==["order"]:
        sys.stdout.buffer.write(wire(sequence(Path(args[1]))))
    else:
        batches = {label:recorded(f"selector_{label}_early.json")+recorded(f"selector_{label}_late.json")
                   for label in BUILDS}
        result = compare(batches,recorded("selector_order.json"),Path(args[0]) if args else None)
        print(json.dumps(result,sort_keys=True,indent=2))
