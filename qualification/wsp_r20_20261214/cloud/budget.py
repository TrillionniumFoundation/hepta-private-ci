"""Finite validation-set accuracy versus scalar write count. No F examples used."""
from fractions import Fraction
import json
import sys
from pathlib import Path
from inspect_arms import inspect, read


def score(key, m, cost):
    new, old = m["new"], m["old"]
    assert (new["n"], old["n"]) == (2569, 1000)
    return dict(key=key, cost=cost, new=round(new["em_child"] * new["n"]),
                old=round(old["em_child"] * old["n"]))


def dominates(a, b):
    return (a["new"] >= b["new"] and a["old"] >= b["old"] and a["cost"] <= b["cost"]
            and (a["new"], a["old"], a["cost"]) != (b["new"], b["old"], b["cost"]))


def slope(a, b):
    return Fraction(b["new"]-a["new"], b["cost"]-a["cost"])


def analyze(paths):
    report, rc = inspect(paths)
    cube = read("scan_validation_cube.json")["arms"]
    edits = [score(k, v["metrics"], v["changed"]) for k,v in cube.items()]
    assert len(edits) == 8 and all(e["old"] == 997 for e in edits)
    train = []
    for j in read("scan_receipts.json") + rc.items:
        r = j.get("study") or {}
        if not (j.get("state") == "COLLECTED" and j.get("compute_succeeded") and r.get("shard")):
            continue
        for c in r["candidates"]:
            train.append(score(c["key"], c["validation"], c["changed"]))
    assert len(train) == report["candidates"] == len({x["key"] for x in train})
    rows = train + edits
    nondominated = [x for x in rows if not any(dominates(y,x) for y in rows)]
    # Rank by new, then old, then smaller change. This budget comparison does
    # not replace the original per-arm selection with steps/lr tie breaks.
    allowed = [x for x in rows if x["old"] >= 992]
    levels = []
    for budget in sorted({x["cost"] for x in allowed}):
        best = max((x for x in allowed if x["cost"] <= budget),
                   key=lambda x:(x["new"],x["old"],-x["cost"],x["key"]))
        if not levels or levels[-1] != best:
            levels.append(best)
    # Upper concave hull for U = new hits - price * changed scalars.
    hull = []
    for x in levels:
        if hull and x["new"] <= hull[-1]["new"]:
            continue
        while len(hull) > 1 and slope(hull[-2],hull[-1]) <= slope(hull[-1],x):
            hull.pop()
        hull.append(x)
    prices = [slope(a,b) for a,b in zip(hull,hull[1:])]
    for i, p in enumerate(prices):
        values = [x["new"] - p * x["cost"] for x in allowed]
        assert all(x["new"]-p*x["cost"] == max(values) for x in hull[i:i+2])
    def short(x):
        return {k:x[k] for k in ("key","cost","new","old")}
    direct = cube["111"]
    full = score("111", direct["metrics"], direct["changed"])
    return dict(validation_only=True, gradient_points=len(train), missing=report["missing"],
                feasible_gradients=sum(x["old"] >= 992 for x in train),
                dominated_by_111=sum(dominates(full,x) for x in train),
                not_dominated_by_111=[short(x) for x in train if not dominates(full, x)],
                nondominated=sorted(nondominated,key=lambda x:x["cost"]),
                budget_winners=levels, utility_hull=hull, break_even_ratios=[str(p) for p in prices])


if __name__ == "__main__":
    print(json.dumps(analyze(list(map(Path,sys.argv[1:]))),indent=2))
