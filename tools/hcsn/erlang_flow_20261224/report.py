"""Consolidate scalar outcomes without editing or imputing failed target times."""
import csv
import json
from pathlib import Path
from statistics import mean, median
import sys


def read_rows(p):
    if p.suffix == ".jsonl":
        return [json.loads(s) for s in p.read_text().splitlines()]
    with p.open(newline="") as f:
        return [dict(row) for row in csv.DictReader(f)]


def store(p, rows):
    with p.open("w",newline="") as f:
        w = csv.DictWriter(f,list(rows[0]),lineterminator="\n")
        w.writeheader()
        w.writerows(rows)


def collect(d):
    raw = [r for p in sorted((d/"runs").glob("*.jsonl")) for r in read_rows(p)]
    for row in raw:
        row["curve"] = json.dumps([[e,round(a,8),round(t,6)] for e,a,t in row["curve"]],separators=(",",":"))
    store(Path("results.csv"),raw)
    store(Path("timing.csv"), read_rows(d/"time.jsonl"))


def summary():
    def group(path):
        groups = {}
        for r in read_rows(path):
            key = r["task"],r["mode"],r["method"]
            by_fold = groups.setdefault(key,{})
            assert int(r["fold"]) not in by_fold
            by_fold[int(r["fold"])] = r
        assert all(sorted(rows)==list(range(6)) for rows in groups.values())
        return groups
    quality = group(Path("results.csv"))
    timing = group(Path("timing.csv"))
    assert len(quality)==39 and len(timing)==12
    for key, rows in sorted(quality.items()):
        scores = [float(rows[i]["accuracy"]) for i in range(6)]
        print(*key,round(100*mean(scores),3),end=" ")
        if key in timing:
            t = timing[key]
            assert scores == [float(t[i]["accuracy"]) for i in range(6)]
            print("target hits",sum(bool(r["hit"]) for r in t.values()),
                  "median fit ms",round(1000*median(float(r["full"]) for r in t.values()),2),end=" ")
        print()
    for task in ("digits","pen","audio"):
        bp, write = [timing[task,"dual",m] for m in ("bp","write")]
        ratios = [float(bp[k]["hit"])/float(write[k]["hit"]) for k in bp
                  if bp[k]["hit"] and write[k]["hit"]]
        print(task,"joint hits",len(ratios),"median paired ratio",median(ratios) if ratios else None)


if __name__ == "__main__":
    if len(sys.argv)>1:
        collect(Path(sys.argv[1]))
    summary()
