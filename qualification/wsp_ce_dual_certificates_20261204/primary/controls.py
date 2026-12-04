"""Corroborating arithmetic and exact-feasibility controls; no research inputs."""
import time
from fractions import Fraction
import json
from pathlib import Path
import sys
import io_contract
import outward as bounds
from verify_gap import bound_one, dyadic_array, exact_feasibility
import mpmath as mp
import numpy as np


def run():
    start = time.perf_counter()
    mp.mp.dps = 110
    cases = []
    for n, d in [(1, 1), (2, 1), (1, 2), (3, 2), (7, 8), (1, 1 << 52),
                 ((1 << 52) - 1, 1 << 52), (10**30 + 7, 10**13 + 1), (3, 1 << 120)]:
        lo, hi = bounds.logarithm(n, d)
        reference = mp.log(mp.mpf(n) / d)
        assert mp.mpf(lo) / bounds.SCALE <= reference <= mp.mpf(hi) / bounds.SCALE
        cases.append("positive_rational_log")
    for n, d in [(0, 1), (1, 1), (1, 2), (3, 4), (17, 2), (100, 1),
                 (1000, 1), (1 << 20, 1), (1, 1 << 200)]:
        lo, hi = bounds.negative_exponential(n, d)
        reference = mp.exp(-mp.mpf(n) / d)
        assert mp.mpf(lo) / bounds.SCALE <= reference <= mp.mpf(hi) / bounds.SCALE
        cases.append("negative_exponential")
    for logits, denominator, label in [([0] * 12, 1, 0),
        ([10, 0, -10] + [0] * 9, 7, 2), ([1000, -1000] + [0] * 10, 1, 1)]:
        lo, hi = bounds.logsumexp_loss(logits, denominator, label)
        reference = mp.log(sum(mp.exp(mp.mpf(value) / denominator) for value in logits))
        reference -= mp.mpf(logits[label]) / denominator
        assert mp.mpf(lo) / bounds.SCALE <= reference <= mp.mpf(hi) / bounds.SCALE
        cases.append("logsumexp_loss")
    X = np.array([[0.1, -0.25], [float.fromhex("0x0.0000000000001p-1022"), 0.75]])
    W = np.array([[0.3], [-0.5]])
    XI, sx = dyadic_array(X)
    WI, sw = dyadic_array(W)
    actual = XI @ WI
    for i in range(2):
        expected = sum(Fraction.from_float(float(X[i, j])) * Fraction.from_float(float(W[j, 0]))
                       for j in range(2))
        assert Fraction(int(actual[i, 0]), 1 << (sx + sw)) == expected
    cases.append("exact_integer_dot_including_subnormal")
    denominator = 1 << 52
    y = np.arange(1845, dtype=np.int64) % 12
    Q = np.zeros((1845, 12), dtype=np.int64)
    Q[np.arange(1845), y] = denominator
    result = bound_one(np.zeros((1845, 1)), y, np.zeros((1, 12)), np.zeros(12),
                       Q, denominator, Fraction(1), time.perf_counter() + 15)
    lo, hi = map(int, result["primal_grid"])
    assert mp.mpf(lo) / bounds.SCALE <= mp.log(12) <= mp.mpf(hi) / bounds.SCALE
    assert result["dual_grid"] == ["0", "0"]
    cases.append("analytic_zero_model_primal_dual")
    negatives = 0
    for kind in ("negative", "row_sum", "column_margin"):
        bad = Q.copy()
        if kind == "negative":
            bad[0, 1] = -1
        elif kind == "row_sum":
            bad[0, 0] -= 1
        else:
            bad[0, 0] -= 1
            bad[0, 1] += 1
        try:
            exact_feasibility(bad, y, denominator)
        except ValueError:
            negatives += 1
        else:
            raise AssertionError(kind)
    for function, arguments in [(bounds.logarithm, (0, 1)),
        (bounds.negative_exponential, (-1, 1)),
        (bounds.negative_exponential, ((1 << 20) + 1, 1))]:
        try:
            function(*arguments)
        except ValueError:
            negatives += 1
        else:
            raise AssertionError("invalid transcendental contract accepted")
    return {"schema": "exact_ce_certificate_controls_v1", "passed": True,
        "positive_checks": len(cases), "negative_checks": negatives,
        "corroborating_reference": "mpmath at 110 decimal digits; not used by acceptance arithmetic",
        "acceptance_arithmetic": "Python integer outward bounds and exact dyadic dot products",
        "no_research_arrays_read": True, "wall_seconds": time.perf_counter() - start}


if __name__ == "__main__":
    result = run()
    if len(sys.argv) == 2:
        io_contract.publish(Path(sys.argv[1]), result)
    print(json.dumps(result), flush=True)
