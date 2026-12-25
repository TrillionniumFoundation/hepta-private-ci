"""Exact independent integer-domain checks; not a substitute for native tests."""
from fractions import Fraction
import hashlib
import itertools
import json
from pathlib import Path
import time


def native_score(accumulator, q):
    # Fraction -> int truncates toward zero without binary floating point.
    return int(Fraction(accumulator, q))


def main():
    wall_start, cpu_start = time.perf_counter_ns(), time.process_time_ns()
    signed_cases = uncertainty_cases = box_cases = box_points = 0
    for q in (1, 2, 3, 4, 7, 16):
        for m in (0, 1, 2, 8):
            for a in range(-(m + 2) * q - 2, (m + 2) * q + 3):
                score = native_score(a, q)
                assert (-m <= score <= m) == (-(m + 1) * q + 1 <= a <= (m + 1) * q - 1)
                assert (0 <= score <= m) == (-q + 1 <= a <= (m + 1) * q - 1)
                signed_cases += 1
                uncertainty_cases += 1
    lower, upper = (-2, -1), (3, 2)
    for q in (1, 2, 3, 4, 7, 16):
        for weights in itertools.product(range(-2, 3), repeat=2):
            for bias in range(-2, 3):
                minimum = bias * q + sum(min(w * lo, w * hi) for w, lo, hi in zip(weights, lower, upper))
                maximum = bias * q + sum(max(w * lo, w * hi) for w, lo, hi in zip(weights, lower, upper))
                scores = []
                for point in itertools.product(*(range(lo, hi + 1) for lo, hi in zip(lower, upper))):
                    # Independent raw-row exact rational evaluation.
                    real = Fraction(bias) + sum((Fraction(w * x, q) for w, x in zip(weights, point)), Fraction(0))
                    scores.append(int(real))
                assert min(scores) == native_score(minimum, q)
                assert max(scores) == native_score(maximum, q)
                box_cases += 1
                box_points += len(scores)
    q = 1 << 24
    m = 8 * q
    boundaries = []
    for a in (-(m + 1) * q, -(m + 1) * q + 1, -q, -q + 1, 0, (m + 1) * q - 1, (m + 1) * q):
        score = native_score(a, q)
        signed = -m <= score <= m
        uncertainty = 0 <= score <= m
        assert signed == (-(m + 1) * q + 1 <= a <= (m + 1) * q - 1)
        assert uncertainty == (-q + 1 <= a <= (m + 1) * q - 1)
        boundaries.append(dict(accumulator=str(a), output_word=score, signed_ok=signed, uncertainty_ok=uncertainty))
    base = Path(__file__).resolve().parent
    sources = {name: hashlib.sha256((base / name).read_bytes()).hexdigest() for name in
               ("cell_head_box.rs", "cell_head_box_tests.rs", "qualify_box_integer_bounds.py", "README.zh-CN.md")}
    result = dict(schema="hepta.cell-head-box.exact-boundary-check.v1", complete=True,
                  signed_cases=signed_cases, uncertainty_cases=uncertainty_cases,
                  box_configurations=box_cases, raw_box_points=box_points,
                  q24_boundaries=boundaries, sources=sources,
                  cpu_ns=time.process_time_ns() - cpu_start, wall_ns=time.perf_counter_ns() - wall_start,
                  rust_tests_executed=False, source_bound_native_execution=False,
                  live_installation=False, performance_claim=False)
    with (base / "integer_bounds_results.json").open("x", encoding="utf-8") as handle:
        json.dump(result, handle, ensure_ascii=False, indent=2)
        handle.write("\n")
    print(json.dumps(result, ensure_ascii=False))


if __name__ == "__main__":
    main()
