"""Audit the cap without calling the operational encoder, pricing function or group DP."""
from collections import Counter, defaultdict
from fractions import Fraction
from itertools import groupby
import json
from math import comb, factorial
from pathlib import Path
import sys

from prefix import ACTIONS, DOMAINS
from stream_owner import require
from ..inventory.audit import roster, digits

ARMS = "UTESHXAB"
STAGES = ("early", "late", "repeat")
CASES = {"C4096", "C8192", "C16384", "F16384", "C16384R"}


def group_count(order, p):
    """Inclusion-exclusion on overlong runs in each consecutive stretch of tools."""
    if not p:
        return 1
    coefficients = [1]+[0]*p
    for nonzero, subset in groupby(order, bool):
        if not nonzero:
            continue
        n = len(list(subset))
        block = [sum((-1)**j * comb(i, j) * comb(n-15*j, 2*i)
                     for j in range(i+1) if n-15*j >= 2*i) for i in range(p+1)]
        coefficients = [sum(block[j]*coefficients[i-j] for j in range(i+1)) for i in range(p+1)]
    return coefficients[p]


def width(n):
    require(n > 0, "cardinality")
    return ((n-1).bit_length()+7)//8


def length(prefix, m):
    k = len(prefix)
    labels = [x-m if x > m else x for x in prefix]
    p = sum(0 < a <= m and b > m for a, b in zip(prefix, prefix[1:]))
    count = factorial(k)
    for v in Counter(labels).values():
        count //= factorial(v)
    return (2+width(comb(k+m, m)*(1+k//2))+width(count)+width(group_count(labels, p)),
            2*(m+3)+width((2*m+1)**k))


def hand(xs, domain, adaptive):
    """Evaluate both new rules using normalized fractions. No integer tables shared with the codec."""
    inverse = [4 if name.split("_")[0] in ("get", "find", "list", "search") else 1
               for name in ACTIONS[domain][1:]]
    m = len(inverse)
    prior = [Fraction(1, 2)]+[Fraction(31*v, 64*sum(inverse)) for v in inverse]+[Fraction(1, 64*m)]*m
    require(sum(prior) == 1, "normalization")
    counts = Counter()
    conditional = defaultdict(Counter)
    prev, turns, run = None, 0, 0
    left, unit = Fraction(0), Fraction(1)
    for i, x in enumerate(xs):
        mass = []
        for y, value in enumerate(prior):
            if (y > m and run in (0, 16)) or (0 < y <= m and turns == 64):
                mass.append(Fraction(0))
                continue
            if adaptive:
                value = 4*(4*value+counts[y])/(4+i)+conditional[prev][y]
            mass.append(value)
        delta = unit/sum(mass)
        left += delta*sum(mass[:x])
        unit = delta*mass[x]
        counts[x] += 1
        conditional[prev][x] += 1
        prev = x
        turns = turns+int(x <= m) if x else 0
        run = run+1 if x > m else int(x > 0)
    j = 0
    while Fraction(-(-left.numerator//left.denominator)) >= left+unit:
        left, unit = left*256, unit*256
        j += 1
    return j


def project(domain, m, samples, limit):
    history = {k: (Counter(), Counter()) for k in ARMS}
    terms = defaultdict(list)
    ordinal = 0
    for stage in STAGES:
        if stage == "repeat":
            history["X"] = (Counter(), Counter())
        for j, xs in enumerate(samples[stage]):
            if ordinal >= limit:
                return terms
            c, f = length(xs, m)
            for k in ARMS:
                flag = 3
                if k == "H" or (k == "S" and stage == "early"):
                    flag = 0
                if k == "X" and stage != "repeat":
                    flag = ordinal % 3
                if k in ("A", "B"):
                    d = hand(xs, domain, k == "B")
                elif k == "U":
                    d = width((2*m+1)**len(xs))
                else:
                    d, next_pair = digits(history[k], xs, m, k == "T")
                    if not flag:
                        history[k] = next_pair
                terms[k].append((stage, bool(ordinal and j == 0), flag, 6+d, c, f))
            ordinal += 1
    return terms


def check(key, k, row, terms):
    maximum = int(key[1:].rstrip("R"))
    paid = defaultdict(lambda: [0, 0, 0])

    def add(tag, ask, reply):
        fees = paid[tag]
        fees[0] += 1
        fees[1] += ask+4
        fees[2] += reply+4
        return ask+reply+8

    fixed = 0
    # Only the shared registration payload size depends on ephemeral host directories.
    learning = k in "SHX"
    for _ in range(2):
        fixed += add("I", row["wire"]["I"][1]//2-4, 1)
        fixed += add("T", 1, 1)+add("Z", 1, 1)
        if learning:
            fixed += add("G", 98, 1)+add("W", 1, 1)+add("T", 1, 1)
    require(fixed == row["fixed"] and fixed <= maximum, "opening or reserved closure")
    total, short = fixed, 0
    stats, stages, costs = Counter(), Counter(), []
    for i, (stage, boundary, flag, d, c, f) in enumerate(terms):
        r = f if key.startswith("F") else c
        lines = [("B", 4, 1), ("B", 4, 1)] if boundary else []
        lines.append(("D", d+1, r))
        if key.endswith("R") or not i:
            lines.append(("R", d+1, r))
        lines.extend([("V", d+r+1, 3), ("C", 3, 3)])
        new = sum(a+b+8 for _, a, b in lines)
        if total+new > maximum:
            short = total+new-maximum
            break
        for values in lines:
            total += add(*values)
        stages[stage] += 1
        stats.update({f"flag{flag}": 1, "request_bytes": d, "order_bytes": r})
        costs.append(new)
    require(row["short"] == short and row["used"] == total and row["stats"] == stats, "clipped")
    require(row["stages"] == stages and row["wire"] == paid, "all crossings")
    return costs, [len(costs)-stages["repeat"], stages["repeat"], maximum-total, short]


def run(archive, result):
    summary = {}
    for domain in DOMAINS:
        sample = result["runs"][domain]
        m, records, active, logs = roster(archive, domain)
        require(logs == sample["screen"] and set(sample["cases"]) == CASES, "coverage")
        bound = max(x["sdk"]["trials"] for x in sample["cases"].values())
        terms = project(domain, m, records, bound)
        reports, curves = {}, {}
        for key, case in sample["cases"].items():
            routes = case["routes"]
            require(set(routes) == set(ARMS), "controls")
            reports[key], curves[key] = {}, {}
            for k, row in routes.items():
                curves[key][k], reports[key][k] = check(key, k, row, terms[k])
                observed = sum(row["stages"].values())+int(row["short"] > 0)
                require(observed <= case["sdk"]["trials"], "unobserved")
            through = max(u+v+int(short > 0) for u, v, _, short in reports[key].values())
            require(through == case["sdk"]["trials"], "suffix processed")
            want = [x for stage in STAGES for x in records[stage]][:through]
            require(case["sdk"]["windows"] == sum(1+x.count(0) for x in want), "windows")
        for k in ARMS:
            left, right = curves["C16384"][k], curves["F16384"][k]
            n = min(len(left), len(right))
            require(sample["paired"][k] == [n, sum(left[:n]), sum(right[:n])], "paired price")
        summary[domain] = reports
    return summary


if __name__ == "__main__":
    original = json.loads(Path(__file__).with_name("results.json").read_bytes())
    print(json.dumps(run(sys.argv[1], original), sort_keys=True, separators=(",", ":")))
