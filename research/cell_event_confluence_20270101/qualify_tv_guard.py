#!/usr/bin/env python3
"""Freeze finite HIA cases from exact integer and independent Decimal oracles.

The kernel validates a proposed Q24 bound; it does not establish the actual
likelihood interval or admit a cell update. Decimal is used only as an
independent finite comparison; the mathematical contract uses integer squares.
"""

import argparse
from decimal import Decimal, localcontext
import hashlib
import json
from pathlib import Path
import random


SCALE = 1 << 24
MASK = (1 << 64) - 1


def exact_guard(m, upper, d):
    return (1 <= m <= upper <= 4095 and 0 <= d <= SCALE
            and m * (SCALE + d)**2 >= upper * (SCALE - d)**2)


def wrapped_guard(m, upper, d):
    left = (m * (((SCALE + d) & MASK)**2 & MASK)) & MASK
    right = (upper * (((SCALE - d) & MASK)**2 & MASK)) & MASK
    return 1 <= m <= upper <= 4095 and 0 <= d <= SCALE and left >= right


def minimum_q24(m, upper):
    lo, hi = 0, SCALE
    while lo < hi:
        mid = (lo + hi) // 2
        if exact_guard(m, upper, mid):
            hi = mid
        else:
            lo = mid + 1
    return lo


def build_cases():
    rng = random.Random(783604)
    intervals = {(1, 1), (1, 4), (1, 9), (1, 16), (1, 4095),
                 (4094, 4095), (4095, 4095), (2, 3), (1024, 4095)}
    for _ in range(70):
        m = rng.randint(1, 4095)
        intervals.add((m, rng.randint(m, 4095)))
    args = set()
    for m, upper in sorted(intervals):
        threshold = minimum_q24(m, upper)
        for d in (0, max(0, threshold - 1), threshold, min(SCALE, threshold + 1), SCALE):
            args.add((m, upper, d))
        with localcontext() as ctx:
            ctx.prec = 90
            root_m, root_upper = Decimal(m).sqrt(), Decimal(upper).sqrt()
            bound = (root_upper - root_m) / (root_upper + root_m)
            assert Decimal(threshold) / SCALE >= bound
            if threshold:
                assert Decimal(threshold - 1) / SCALE < bound
    # Invalid domains and large raw words exercise false results after wrapping.
    for triple in ((0, 1, 0), (0, 0, SCALE), (2, 1, SCALE),
                   (1, 4096, SCALE), (4096, 4096, SCALE),
                   (1, 1, SCALE + 1), (1, 4095, (1 << 32) - 1),
                   ((1 << 32) - 1, 4095, 0),
                   (1, (1 << 32) - 1, SCALE),
                   (0, (1 << 32) - 1, (1 << 32) - 1),
                   (1, 1, 1 << 63), (1, 1, MASK),
                   (1, 1 << 63, SCALE), (1, MASK, SCALE),
                   (1 << 63, 1 << 63, 0), (MASK, MASK, 0),
                   (MASK, 4095, SCALE)):
        args.add(triple)
    cases = []
    for triple in sorted(args):
        expected = exact_guard(*triple)
        assert wrapped_guard(*triple) == expected
        cases.append({"function": "tv_bound_q24_ok", "arguments": list(triple),
                      "expected": {"status": "returned", "values": [expected]}})
    assert len(cases) <= 512
    # This additional randomized comparison is local. The frozen workload's
    # u64 decimal words must be retained as UTF-8 JSON text, without an
    # intermediate parse/stringify through JavaScript Number.
    for _ in range(10000):
        triple = tuple(rng.randrange(1 << 64) for _ in range(3))
        assert wrapped_guard(*triple) == exact_guard(*triple)
    return cases, len(intervals)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--out-dir", type=Path, required=True)
    args = parser.parse_args()
    args.out_dir.mkdir(parents=True, exist_ok=True)
    cases, interval_count = build_cases()
    workload = {"schema": "hepta.hia.agent.workload.v1", "cases": cases,
                "warmup_iterations": 0, "repetitions": 1}
    raw = (json.dumps(workload, sort_keys=True, separators=(",", ":")) + "\n").encode()
    (args.out_dir / "hia_workload.json").write_bytes(raw)
    report = {"schema": "hepta.cell.tv-guard-reference.v1", "scale": SCALE,
              "likelihood_integer_max": 4095, "intervals": interval_count,
              "frozen_native_cases": len(cases), "wide_invalid_word_cases": 10000,
              "decimal_precision": 90, "workload_sha256": hashlib.sha256(raw).hexdigest(),
              "native_executed": False, "owner_adoption_authorized": False}
    (args.out_dir / "hia_reference_result.json").write_text(json.dumps(report, indent=2) + "\n")
    print(json.dumps(report, sort_keys=True))
