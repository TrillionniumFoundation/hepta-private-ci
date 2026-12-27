"""Rebuild the two measured and two reference panels. Treat diagnostic marks as observations only."""
from collections import Counter
import json
from pathlib import Path
import sys

from deferred_check import wire
from fremont_reference import recorded
from intent_driver_marks import POINTS
from scale_audit import check
from settle_driver import audit
from settle_observed_check import build_pin,canonical
from settle_split_check import digest
from settle_timing_report import LIMITS

CASES = (("reference","clock"),("probe","clock"),("probe","value"),("reference","value"))


def export(work,z):
    records = []
    for j,(label,mode) in enumerate(CASES):
        row = json.loads((work/f"{j}.json").read_bytes())
        check(row["mode"]==mode and row["build"]==label)
        rebuilt = audit(work/str(j),z,label)
        check(all(wire(v)==wire(row[k]) for k,v in rebuilt.items()))
        records.append(row)
    return records


def score(records):
    old = {k["mode"]:k for k in recorded("settle_observed_local.json")}
    stamps = set()
    cpu,wall = Counter(),Counter()
    phases = {k:[0,0] for k in ("train","observe","rescore","use")}
    totals = {}
    stage_names = {key for key,marker in POINTS[1:]}
    for (label,mode),r in zip(CASES,records,strict=True):
        check((label,mode)==(r["build"],r["mode"]) and r["limits"]==LIMITS)
        check(r["binary"]==build_pin(label) and r["counts"]==old[mode]["counts"])
        check(r["transcript"]==old[mode]["transcript"] and canonical(r["channel"]))
        check(r["receipts"]==recorded(f"settle_observed_ac_{mode}.json")["receipts"])
        check(all(canonical(s) for s in r["stamps"]+r["source"]) and len(set(r["stamps"]))==8)
        check(stamps.isdisjoint(r["stamps"]))
        stamps.update(r["stamps"])
        check(r["after"]["memory.peak"]<=2147483648 and r["after"]["memory.swap.peak"]==0)
        check(r["after"]["pids.peak"]<=256)
        current = sum(r["elapsed_ns"])
        check(len(r["elapsed_ns"])==8 and all(t>0 for t in r["elapsed_ns"]) and current<r["runtime_ns"])
        use = r["after"]["usage_usec"]-r["prior"]["usage_usec"]
        value = dict(elapsed_ns=current,group_cpu_us=use,run_ns=r["runtime_ns"])
        if label=="probe":
            check(canonical(r["trace"]) and len(r["sections"])==8)
            inside = 0
            for t,row in zip(r["elapsed_ns"],r["sections"],strict=True):
                w,c = row["driver_ns"],row["cpu_us"]
                check(set(w)==set(c)==stage_names and min([*w.values(),*c.values(),row["outside_ns"]])>=0)
                check(sum(w.values())+row["outside_ns"]==t and row["groups"].keys()==phases.keys())
                check([sum(col) for col in zip(*row["groups"].values(),strict=True)]==[sum(w.values()),sum(c.values())])
                for k,pair in row["groups"].items():
                    for i,v in enumerate(pair):
                        phases[k][i] += v
                inside += sum(c.values())
                cpu.update(c)
                wall.update(w)
            check(0<inside<=use)
            value["internal_cpu_us"] = inside
        else:
            check(r["trace"] is None and r["sections"] is None)
        totals[f"{label}_{mode}"] = value
    return dict(archive=digest(wire(records)),inputs=len(stamps),measurements=16*27*16,
                totals=totals,cpu_us=cpu,wall_ns=wall,phases=phases)


if __name__=="__main__":
    if sys.argv[1:]:
        result = export(*map(Path,sys.argv[1:]))
        sys.stdout.buffer.write(wire(result))
    else:
        print(json.dumps(score(recorded("settle_driver_records.json")),indent=2,sort_keys=True))
