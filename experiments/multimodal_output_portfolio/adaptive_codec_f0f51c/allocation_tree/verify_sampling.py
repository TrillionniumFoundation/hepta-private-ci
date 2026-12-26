"""Verify binomial tail probabilities with integers and recompute exact values."""

import argparse
import json
from fractions import Fraction as F
from pathlib import Path

from certify import certificate


def small_lower_tail(n, x, a, scale, inverse_alpha):
    # Integer arithmetic for inverse_alpha * P[Bin(n,a/scale)<=x] <= 1.
    if not (0 <= a <= scale and 0 <= x <= n and inverse_alpha >= 1):
        raise ValueError("tail domain")
    b = scale - a
    if b == 0:
        return x < n
    term = b**n
    total = term
    for i in range(x):
        term, residue = divmod(term * (n - i) * a, (i + 1) * b)
        if residue:
            raise ArithmeticError("inexact binomial recurrence")
        total += term
    return inverse_alpha * total <= scale**n


def verify(row, budget, scale, alpha_inverse):
    n, x, L, U = [row[k] for k in ("n", "x", "lo_int", "hi_int")]
    if (
        len(n) != 8
        or sum(n) + (512 if row["pilot_counts"] is not None else 0) != budget
    ):
        raise ValueError("cost")
    tested = 0
    for trials, wins, lo, hi in zip(n, x, L, U, strict=True):
        if not 0 <= lo <= hi <= scale or not 0 <= wins <= trials or not 0 < trials:
            raise ValueError("invalid binomial event")
        if lo:
            if not small_lower_tail(
                trials, trials - wins, scale - lo, scale, alpha_inverse
            ):
                raise ValueError("lower endpoint too high")
            tested += 1
        if hi != scale:
            if not small_lower_tail(trials, wins, hi, scale, alpha_inverse):
                raise ValueError("upper endpoint too low")
            tested += 1
    intervals = [
        (F(lo, scale), F(k, t), F(hi, scale))
        for lo, k, t, hi in zip(L, x, n, U, strict=True)
    ]
    cert = certificate(intervals)
    if abs(cert["gap_float"] - row["gap"]) > 1e-13:
        raise ValueError("certificate disagreement")
    return {"design": row["design"], "tail_checks": tested, "exact": cert}


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("source", type=Path)
    p.add_argument("output", type=Path)
    args = p.parse_args()
    stats = json.loads(args.source.read_bytes())
    result = []
    if stats["alpha_one_sided"] != 1 / 262144 or stats["outward_scale"] != 262144:
        raise ValueError("unrecognized bands")
    for row in stats["witness"]:
        verified = verify(row, stats["primary"], 262144, 262144)
        print(
            verified["design"],
            verified["tail_checks"],
            verified["exact"]["gap_float"],
            flush=True,
        )
        result.append(verified)
    with args.output.open("x") as f:
        print(json.dumps(result, indent=2, allow_nan=False), file=f)
