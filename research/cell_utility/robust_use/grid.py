"""Run from cell_utility with python -B -m robust_use.grid [repository]."""
from collections import Counter
from fractions import Fraction as F
import json
import sys
from hashlib import sha256

from .source import REV, DIGESTS, load, bracket, need
from .envelope import enumerate_rules, guarantees


def report(repo="."):
    (a, b, q), methods = load(repo)
    tenth = [F(i, 10) for i in range(11)]
    groups = []
    for factor in (0, F(1, 2), 1, 2):
        price = factor * a/6
        fees = (0, F(1, 10000))
        bins = {c: Counter() for c in fees}
        for h in tenth:
            for p in tenth:
                for f in tenth:
                    if f > p:
                        continue
                    args = (a, b, q, h, p, f, price)
                    blind, gross = enumerate_rules(*args)
                    for fee in fees:
                        rule, floor = guarantees(*args, fee)
                        need(max(blind, gross-fee) == floor)
                        need((rule == "bit") == (gross-fee > blind))
                        bins[fee][rule] += 1
        groups.extend({"multiple_of_a_over_six": str(factor), "fee": str(c), "selected": dict(bins[c])}
                      for c in fees)
    n = sum(sum(row["selected"].values()) for row in groups)
    need(n == 5808)
    threshold = []
    for i in range(1, 5):
        h = F(i, 4)
        args = (a, b, q, h, F(9, 10), F(1, 10), 0)
        blind, gross = enumerate_rules(*args)
        premium = gross - blind
        need(guarantees(*args, premium)[1] == blind)
        threshold.append({"h": str(h), "exact_fraction_sha256": sha256(str(premium).encode()).hexdigest(),
                          "positive_worth": premium > 0, "display": float(premium)})
    return {"source": REV, "inputs": DIGESTS, "upstream": methods,
            "original_checks": {"rectangles": 10, "q": str(q), "q64": bracket(a/(a-b))},
            "grid": groups, "cases": n, "fee_independent_corner_payoffs": n//2*81*16,
            "p_9_f_1_tenths_at_zero_price": threshold,
            "new_observations": 0, "users": 0, "credits": 0}


if __name__ == "__main__":
    print(json.dumps(report(*sys.argv[1:]), sort_keys=True, indent=2, allow_nan=False))
