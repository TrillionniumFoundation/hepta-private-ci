"""Signed stopping times. Positive = pass, negative = retain, zero = no changes."""
from collections import Counter, defaultdict
import ctypes
from fractions import Fraction
from itertools import product
import json
from pathlib import Path
import random
import sys


def require(test, message):
    if not test:
        raise ValueError(message)


def fees(values):
    cost = {1: 1, -15: 1, 17: 1, -1: -1, 15: -1, -17: -1}
    return [cost[x] for x in values]


def stop(values, threshold=20, mode="finite", guard=None):
    n = len(values)
    if not n:
        return 0
    shifted = mode in ("cost", "cost_exact")
    capital = [1]*4
    denominator = 1
    if shifted:
        costs = fees(values)
        saved = costs.count(1)
        # Known action changes fix these costs before labels are opened.
        offset = -((-sum(costs))//16)
        width = 1
    else:
        offset, width = 0, 17
    total = offset
    for i, raw in enumerate(values):
        x = (raw-costs[i])//16 if shifted else raw
        r = n-i
        if mode not in ("exact", "cost_exact"):
            c = 0 if mode == "fixed" else min(width*r, -total)
            divisor = 4*(width*r+c)
            require(divisor >= 0, "passed deterministic boundary")
            if divisor:
                denominator *= divisor
                for j in range(4):
                    factor = divisor+(j+1)*(r*x-c)
                    require(factor >= 0, "negative wealth")
                    capital[j] *= factor
        total += x
        t = i+1
        bound = width*(n-t)
        code = 2 if total > bound else int(total > -bound)
        if guard is not None:
            require(shifted and guard(n, saved, t, t+total-offset) == code, "HIA disagreement")
        if code == 0:
            return -t
        if code == 2 or sum(capital) >= 4*threshold*denominator:
            return t
    raise RuntimeError("unreachable")


def load_guard(path):
    lib = ctypes.CDLL(str(Path(path).resolve()))
    fn = lib.finite_guard
    fn.argtypes = [ctypes.c_uint64]*4
    fn.restype = ctypes.c_uint64
    return fn


def verify_guard(guard):
    count = 0
    invalid = (1<<64)-1

    def compare(m, k, t, v):
        nonlocal count
        expected = invalid
        if m <= 4096 and k <= m and t <= m and v <= 2*t:
            gain = 16*(v-t)+2*k-m
            bound = 16*(m-t)
            expected = 2 if gain > bound else int(gain > -bound)
        require(guard(m,k,t,v) == expected, f"ABI {(m,k,t,v)}")
        count += 1

    for m in range(33):
        for k in range(m+1):
            for t in range(m+1):
                for v in range(2*t+1):
                    compare(m, k, t, v)
    for m in (0, 1, 16, 31, 2047, 4095, 4096, 4097, invalid):
        for k in (0, m//2, m, min(m+1, invalid), invalid):
            for t in (0, m//2, m, min(m+1, invalid), invalid):
                for v in (0, t, min(2*t,invalid), min(2*t+1,invalid), invalid):
                    compare(m,k,t,v)
    return count


def exhaustive(guard):
    # Each distinct permutation within a multiset has the same probability.
    groups = defaultdict(Counter)
    paths = 0
    for n in range(1, 9):
        for x in product((-17,-1,1,17), repeat=n):
            paths += 1
            row = groups[tuple(sorted(x))]
            row["n"] += 1
            for mode in ("finite","cost"):
                for level in (2,20):
                    d = stop(x, level, mode, guard if mode=="cost" else None)
                    if sum(x)>0:
                        require(d>0, "missed positive")
                    row[mode+str(level)] += int(d>0)
            for mode in ("exact","cost_exact"):
                d = stop(x, 20, mode, guard if mode=="cost_exact" else None)
                require((d>0)==(sum(x)>0), "deterministic certificate")
    worst = {}
    for mode in ("finite","cost"):
        for level in (2,20):
            name = mode+str(level)
            risk, population = max((Fraction(r[name],r["n"]), x)
                                   for x,r in groups.items() if sum(x)<=0)
            require(risk*level<=1, "type I bound")
            worst[name] = [str(risk), population]
    return dict(guard_calls=verify_guard(guard), paths=paths, groups=len(groups), worst=worst)


def measured(root, replay, kernel, guard):
    from circuit import Circuit, digest
    import cross
    from evaluate import gain
    from evidence import histogram
    from replay import read, same
    import shared

    same(digest(kernel), read("shared_lock.json")["kernel"], "kernel")
    api = Circuit(replay)
    same(api.libs, read("shared_lock.json")["native"], "libraries")
    data = dict(cross.sources(root, replay, api))
    training = cross.train({k:v[:, :, :2].copy() for k,v in data.items()}, api, shared.load(kernel))
    results = defaultdict(Counter)
    by_source = defaultdict(Counter)
    rng = random.Random(731957)
    summary = Counter()
    for name in cross.NAMES:
        for i, (parent, offers, improvement) in enumerate(training[name]["threshold"]):
            chosen = offers[1]
            if chosen == parent:
                continue
            b, c = data[name][i//2, i%2, 1:].tolist()
            values = sorted(histogram(b, parent, chosen).elements())
            rng.shuffle(values)
            count = len(values)
            bound = sum(1 for x in fees(values) if x==1)
            same(bound, sum(g[0] for j,g in enumerate(b)
                            if (parent>>j & 1) and not (chosen>>j & 1)), "known fees")
            same(sum(values), improvement[1], "B")
            # Terminal gain is never passed to the stopping rule.
            stops = {}
            for mode in ("exact","finite","fixed","cost_exact","cost"):
                for h in ((20,92160) if mode in ("finite","fixed","cost") else (20,)):
                    stops[mode,h] = stop(values, h, mode, guard if mode.startswith("cost") else None)
            require(abs(stops["cost_exact",20]) <= abs(stops["exact",20]), "weaker bounds")
            holdout = [r[:4] for r in c]
            dc = gain(holdout,chosen)-gain(holdout,parent)
            positive = int(sum(values)>0)
            summary.update(offers=1, nonempty=int(count>0), changed=count, all_rows=sum(g[0] for g in b),
                           passes=positive, b=max(0,sum(values)), c=positive*dc)
            for (mode, h), t in stops.items():
                for part in (1,2,4):
                    # Round up to give a nonempty population a first observation.
                    budget = (count*part+3)//4
                    yes = int(0<t<=budget)
                    tag = f"{mode}/{h}/{part}"
                    results[tag].update(paid=min(budget,abs(t)), limit=budget, passes=yes,
                                        false_b=yes*(1-positive), missed_b=positive*(1-yes),
                                        b=yes*sum(values), c=yes*dc, negative_c=yes*(dc<0),
                                        positive_c=yes*(dc>0))
                    by_source[tag][name] += yes*dc
    same([summary[k] for k in ("offers","passes","c")], [466,234,-64], "original totals")
    return dict(source=summary, totals=results, destinations=by_source)


if __name__ == "__main__":
    guard = load_guard(sys.argv[2])
    if sys.argv[1]=="paths":
        result = exhaustive(guard)
    elif sys.argv[1]=="old":
        result = measured(*map(Path, sys.argv[3:]), guard)
    else:
        raise SystemExit("paths lib | old lib rdata replay shared")
    print(json.dumps(result, sort_keys=True, indent=2))
