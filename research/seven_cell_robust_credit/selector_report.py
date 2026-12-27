"""Compare two uninstrumented builds with an unchanged action, receipt and restart contract."""
import json
from pathlib import Path
from statistics import median
import sys

from deferred_check import wire
from fremont_reference import recorded
from scale_audit import check
from settle_driver import audit
from settle_observed_check import build_pin,canonical
from settle_split_check import digest
from settle_timing_report import LIMITS,MAX

CASES = (("reference","clock"),("selector","clock"),("selector","value"),("reference","value"),
         ("selector","clock"),("reference","clock"),("reference","value"),("selector","value"))


def export(work,z):
    records = []
    for j,(label,mode) in enumerate(CASES):
        row = json.loads((work/f"{j}.json").read_bytes())
        check(row["mode"]==mode and row["build"]==label)
        rebuilt = audit(work/str(j),z,label)
        check(all(wire(v)==wire(row[k]) for k,v in rebuilt.items()))
        records.append(row)
    return records


def summary(records):
    old = {k["mode"]:k for k in recorded("settle_observed_local.json")}
    stamps = set()
    for (label,mode),r in zip(CASES,records,strict=True):
        check((label,mode)==(r["build"],r["mode"]) and r["limits"]==LIMITS)
        check(r["binary"]==build_pin(label) and r["counts"]==old[mode]["counts"])
        check(r["transcript"]==old[mode]["transcript"] and canonical(r["channel"]))
        check(r["receipts"]==recorded(f"settle_observed_ac_{mode}.json")["receipts"])
        check(all(canonical(s) for s in r["stamps"]+r["source"]) and len(set(r["stamps"]))==8)
        check(stamps.isdisjoint(r["stamps"]))
        stamps.update(r["stamps"])
        check(0<r["after"]["memory.peak"]<=2147483648 and r["after"]["memory.swap.peak"]==0)
        check(0<r["after"]["pids.peak"]<=256 and use(r)>0)
        times = r["elapsed_ns"]
        check(len(times)==8 and all(type(t)==int and t>0 for t in times) and sum(times)<r["runtime_ns"])
        check(r["trace"] is None and r["sections"] is None)
    comparisons = []
    for i in (0,2,4,6):
        a,b = sorted(records[i:i+2],key=lambda x:x["build"])
        check(a["mode"]==b["mode"] and a["counts"]==b["counts"] and a["transcript"]==b["transcript"])
        diff = [x-y for x,y in zip(a["elapsed_ns"],b["elapsed_ns"],strict=True)]
        comparisons.append(dict(first=records[i]["build"],mode=a["mode"],saved_ns=sum(diff),
                                faster=sum(t>0 for t in diff),saved_cpu_us=use(a)-use(b)))
    totals = {}
    for label in ("reference","selector"):
        trials = [r for r in records if r["build"]==label]
        times = [t for r in trials for t in r["elapsed_ns"]]
        check(len(times)==32)
        totals[label] = dict(fastest=min(times),slowest=max(times),median=median(times),slots=len(times),
                            within=sum(t<=MAX for t in times),elapsed_ns=sum(times),
                            runtime_ns=sum(t["runtime_ns"] for t in trials),group_cpu_us=sum(map(use,trials)),
                            peak=max(t["after"]["memory.peak"] for t in trials))
    return dict(archive=digest(wire(records)),unique_starts=len(stamps),comparisons=comparisons,totals=totals)


def use(row):
    return row["after"]["usage_usec"]-row["prior"]["usage_usec"]


if __name__=="__main__":
    if sys.argv[1:]:
        sys.stdout.buffer.write(wire(export(*map(Path,sys.argv[1:]))))
    else:
        print(json.dumps(summary(recorded("selector_records.json")),indent=2,sort_keys=True))
