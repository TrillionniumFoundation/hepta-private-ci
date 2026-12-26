"""Descriptive paired cold starts. Repeat count never promoted to independent task count."""
from collections import Counter
import json
from math import ceil
from pathlib import Path
from statistics import median

from .start import CASES

ROOT = Path(__file__).resolve().parent
PAIRS = {
    "avoid_serial": ("twice_serial", "once_serial"),
    "avoid_parallel": ("twice_parallel", "once_parallel"),
    "overlap_twice": ("twice_serial", "twice_parallel"),
    "overlap_once": ("once_serial", "once_parallel"),
    "together": ("twice_serial", "once_parallel"),
}


def read(name):
    return json.loads((ROOT/name).read_text())


def dist(items):
    return dict(n=len(items), total=sum(items), median=median(items), minimum=min(items),
                maximum=max(items), p90=sorted(items)[ceil(0.9*len(items))-1])


def describe(costs):
    return {k: dist([entry[k] for entry in costs]) for k in costs[0]}


def effect(records, pair):
    left, right = pair

    def delta(entries, key):
        return [r["costs"][left][key]-r["costs"][right][key] for _, r in entries]

    def differences(entries):
        samples = delta(entries, "elapsed_ns")
        return dict(**dist(samples), faster=sum(t > 0 for t in samples), slower=sum(t < 0 for t in samples))

    archives = {m: differences([(k, r) for k, r in records if k == m]) for m in sorted({k for k, _ in records})}
    cuts = {str(i): differences([(k, r) for k, r in records if r["point"] == i])
            for i in sorted({r["point"] for _, r in records})}
    elapsed = differences(records)
    units = Counter()
    for archive, row in records:
        units[archive, row["point"]] += row["costs"][left]["elapsed_ns"]-row["costs"][right]["elapsed_ns"]
    return dict(elapsed=elapsed, units=len(units), faster_units=sum(v > 0 for v in units.values()),
                by_archive=archives, by_point=cuts, ready=dist(delta(records, "ready_ns")),
                supervisor_cpu=dist(delta(records, "supervisor_cpu")))


def summary():
    raw = read("results.json")
    records = [(k, row) for k, group in raw["streams"].items() for row in group["paired"]]
    totals = {case: describe([r["costs"][case] for _, r in records]) for case in CASES}
    paired = {name: effect(records, pair) for name, pair in PAIRS.items()}
    exits = raw["synthetic"]["cuts"]
    interruptions = {case: describe([fault[case] for fault in exits.values()]) for case in CASES}
    return dict(overall=totals, paired=paired, synthetic=interruptions)


if __name__ == "__main__":
    print(json.dumps(summary(), sort_keys=True, indent=2))
