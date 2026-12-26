"""Fixed arithmetic/behavior checks for the supplied Q24 protected-action gate."""
from dataclasses import replace
from fractions import Fraction as F
from hashlib import sha256
import json
from pathlib import Path

from q24_protected_guard import (Head, Observation, Q, evaluate, freeze_error_bound_q24,
                                 preservation_guard, score_interval, sufficient_margin_guard)


def main():
    zero = (0,) * 8
    parent = Head((zero, zero, zero, zero), (0, 1, 0, 0), 2, 0)
    rounded = replace(parent, weights=((1, -1) * 4, zero, zero, zero))
    repaired = replace(parent, weights=((1, -2) * 4, zero, zero, zero))
    old = Observation("protected-old", (Q, Q // 2) * 4)
    new = Observation("new-key", (Q, 0) * 4)
    records = []
    for name, head, expected in (("identity", parent, True), ("naive-rounding", rounded, False),
                                 ("integer-repair", repaired, True)):
        receipt = preservation_guard(parent, head, (old,))
        assert receipt["accepted"] == expected
        records.append({"name": name, "result": receipt})
    assert evaluate(rounded, new.features_q24) == evaluate(repaired, new.features_q24) == (4, 1, 0, 0)
    records.append({"name": "new-key-improvement-retained", "scores": [4, 1, 0, 0]})
    rejections = []
    bad_calls = (
        ("nonaction-mutated", lambda: preservation_guard(parent, replace(repaired, bias=(0, 1, 1, 0)), (old,))),
        ("parent-tie", lambda: preservation_guard(replace(parent, bias=(0, 0, 0, 0)), repaired, (old,))),
        ("duplicate-panel", lambda: preservation_guard(parent, repaired, (old, old))),
        ("no-panel", lambda: preservation_guard(parent, repaired, ())),
        ("float-features", lambda: preservation_guard(parent, repaired, (replace(old, features_q24=(float(Q),) * 8),))),
    )
    for name, call in bad_calls:
        try:
            call()
        except ValueError as exc:
            rejections.append({"name": name, "reason": str(exc)})
        else:
            raise AssertionError(f"Expected rejection: {name}")
    assert not preservation_guard(parent, repaired, (old,), minimum_margin_q24=2)["accepted"]
    cw = (F(3, 5 * Q), F(-6, 5 * Q)) * 4
    bound = freeze_error_bound_q24(cw, F(0), rounded.weights[0], 0, old.features_q24)
    assert bound == 2
    assert not sufficient_margin_guard((0, 1), (2, 0))
    assert not sufficient_margin_guard((0, 2), (2, 0))
    assert sufficient_margin_guard((0, 3), (2, 0))
    # Check each finite interval boundary and its immediate exterior in both signs.
    interval_checks = 0
    for score in (-3, -1, 0, 1, 3):
        lo, hi = score_interval(score)
        for a, expected in ((lo, True), (hi, True), (lo - 1, False), (hi + 1, False)):
            actual = (1 if a >= 0 else -1) * (abs(a) // Q)
            assert (actual == score) == expected
            interval_checks += 1
    result = {"schema": "q24-protected-guard-checks-v1", "records": records,
              "rejected_contracts": rejections, "requested_margin_enforced": True,
              "freeze_error_integer_bound": bound, "sufficient_margin_checks": 3,
              "signed_interval_boundary_checks": interval_checks,
              "native_production_runtime_executed": False,
              "source_sha256": sha256(Path(__file__).with_name("q24_protected_guard.py").read_bytes()).hexdigest()}
    output = Path(__file__).with_name("q24_guard_results.json")
    output.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n")
    print(json.dumps({"result": str(output), "status": "all_declared_checks_passed",
                      "scope": "independent exact numerical guard; no adoption authority"}))


if __name__ == "__main__":
    main()
