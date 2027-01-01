#!/usr/bin/env python3
"""Exact controls for a proposed decayed-statistics contract, not a new optimizer."""
from fractions import Fraction as F
import hashlib
import json
from pathlib import Path
import sys
BETA = F(3, 4)
WIDTH, ACTIONS = 3, 2
ROWS = [
    ("a", 0, (1, 0, 1), (1, -1)),
    ("b", 2, (0, 2, 1), (2, 0)),
    ("c", 4, (-1, 1, 1), (0, 1)),
    ("d", 5, (2, -1, 1), (-1, 2)),
    ("e", 8, (1, 1, 1), (3, -2)),
    ("f", 11, (-2, 0, 1), (1, 1)),
]
def summarize(rows, at):
    gram = [F(0)] * (WIDTH * WIDTH)
    rhs = [F(0)] * (ACTIONS * WIDTH)
    energy = [F(0)] * ACTIONS
    ids = set()
    for ident, instant, x, y in rows:
        if ident in ids or instant > at:
            raise ValueError("duplicate event or observation after reference instant")
        ids.add(ident)
        weight = BETA ** (at - instant)
        for i in range(WIDTH):
            for j in range(WIDTH):
                gram[i * WIDTH + j] += weight * x[i] * x[j]
        for a in range(ACTIONS):
            energy[a] += weight * y[a] ** 2
            for i in range(WIDTH):
                rhs[a * WIDTH + i] += weight * y[a] * x[i]
    return {"at": at, "ids": ids, "values": gram + rhs + energy}
def merge(parts, at, align=True):
    ids = set()
    values = [F(0)] * (WIDTH * WIDTH + ACTIONS * WIDTH + ACTIONS)
    for part in parts:
        if part["at"] > at or ids.intersection(part["ids"]):
            raise ValueError("reference reversal or repeated event")
        ids.update(part["ids"])
        factor = BETA ** (at - part["at"]) if align else F(1)
        values = [a + factor * b for a, b in zip(values, part["values"])]
    return {"at": at, "ids": ids, "values": values}
def expect_reject(call):
    try:
        call()
    except ValueError:
        return True
    return False
def main():
    one, two = summarize(ROWS[::2], 8), summarize(ROWS[1::2], 11)
    central = summarize(ROWS, 12)
    merged = merge([one, two], 12)
    late = merge([one, two], 20)
    unaligned = merge([one, two], 12, align=False)
    mismatch = max(abs(a - b) for a, b in zip(central["values"], unaligned["values"]))
    beta = F(1, 2)
    previous_h, previous_c = F(2), F(1)
    fixed_prior_weight = F(1) / (beta + 1)
    naive_weight = (beta * previous_c) / (beta * previous_h)
    refreshed_weight = (beta * previous_c + 1 - beta) / (beta * previous_h + 1 - beta)
    checks = {
        "aligned_merge_equals_central_exactly": merged == central,
        "later_rebase_equals_central_exactly": late == summarize(ROWS, 20),
        "unrebased_merge_is_detectably_different": mismatch > 0,
        "overlap_rejected": expect_reject(lambda: merge([one, one], 12)),
        "time_reversal_rejected": expect_reject(lambda: merge([one, two], 10)),
        "naive_forgetting_changes_fixed_prior_objective": naive_weight != fixed_prior_weight,
        "prior_refresh_restores_fixed_prior_objective": refreshed_weight == fixed_prior_weight,
    }
    result = {
        "schema": "hepta.research.online-decay-merge.exact-control.v1",
        "scope": "constructed exact arithmetic; not user trajectories or a native contract change",
        "beta": str(BETA), "reference_instants": [8, 11], "merge_instant": 12,
        "rows": len(ROWS), "feature_width_including_bias": WIDTH, "actions": ACTIONS,
        "checks": checks, "all_passed": all(checks.values()),
        "central_moments": [str(v) for v in central["values"]],
        "unaligned_max_moment_error": str(mismatch),
        "prior_counterexample": {"target": str(fixed_prior_weight), "naive": str(naive_weight), "refreshed": str(refreshed_weight)},
        "source_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        "python": sys.version,
    }
    print(json.dumps(result, indent=2, sort_keys=True))
    return 0 if result["all_passed"] else 1
if __name__ == "__main__":
    raise SystemExit(main())
