#!/usr/bin/env python3
"""Exact scalar checks of the stated fixed-feature, fixed-data ridge claims."""
from fractions import Fraction as F
import json
from pathlib import Path
import time


def update(parent, s, t, ridge=F(1)):
    assert s >= 0 and ridge > 0
    return (t + ridge * parent) / (s + ridge)


def main():
    start = time.process_time_ns()
    a = update(F(0), F(1), F(1))
    after_b = update(a, F(1), F(0))
    clean = update(F(0), F(1), F(0))
    assert (a, after_b, clean) == (F(1, 2), F(1, 4), F(0))
    parent = F(3, 7)
    source_a, source_b = (F(4), F(6)), (F(9), F(-3))
    pooled = tuple(x + y for x, y in zip(source_a, source_b))
    subtracted = tuple(x - y for x, y in zip(pooled, source_a))
    assert subtracted == source_b
    removed = update(parent, *subtracted, ridge=F(2))
    rebuilt = update(parent, *source_b, ridge=F(2))
    assert removed == rebuilt == F(-15, 77)
    left, right = F(1, 2), F(0)
    delta = left - right
    steps = []
    for s, t, ridge in [(F(1), F(0), F(1)), (F(3), F(2), F(2)),
                        (F(0), F(0), F(1)), (F(7), F(-2), F(3)),
                        (F(2), F(1), F(1, 2))]:
        left, right = update(left, s, t, ridge), update(right, s, t, ridge)
        delta = ridge * delta / (s + ridge)
        assert left - right == delta and delta != 0
        steps.append(str(delta))
    result = {
        "checks_passed": 3,
        "qualification": "exact scalar mathematics only; no model or native execution",
        "ancestor_example": {"after_A": str(a), "after_B_with_A_parent": str(after_b), "clean_parent_then_B": str(clean)},
        "same_parent_current_source_subtraction": str(removed),
        "five_step_nonzero_ancestral_difference": steps,
        "process_cpu_nanoseconds": time.process_time_ns() - start,
    }
    Path(__file__).with_name("WITHDRAWAL_EXACT_RESULTS.json").write_text(json.dumps(result, indent=2, sort_keys=True) + "\n")
    print(json.dumps(result, sort_keys=True))


if __name__ == "__main__":
    main()
