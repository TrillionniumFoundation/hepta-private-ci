#!/usr/bin/env python3
"""Independent exact fixtures for protected edits; no projection or pseudoinverse solver.

Primal constraints plus a supplied, checked dual identity establish minimum norm.
Infeasibility is checked by an explicit target relation. Only Python stdlib is used.
"""

import argparse
import json
import math
import struct
from fractions import Fraction as Q
from pathlib import Path


def canonical(a):
    return [[str(Q(x)) for x in row] for row in a]


def matrix(a, rows, cols):
    if len(a) != rows or any(len(row) != cols for row in a):
        raise ValueError(f"expected matrix shape {rows} x {cols}")
    return [[Q(x) for x in row] for row in a]


def zeros(rows, cols):
    return [[Q(0) for _ in range(cols)] for _ in range(rows)]


def transpose(a, rows, cols):
    return [[a[i][j] for i in range(rows)] for j in range(cols)]


def product(a, b, rows, inner, cols):
    return [[sum((a[i][k] * b[k][j] for k in range(inner)), Q(0))
             for j in range(cols)] for i in range(rows)]


def subtract(a, b, rows, cols):
    return [[a[i][j] - b[i][j] for j in range(cols)] for i in range(rows)]


def norm_squared(a):
    return sum((x * x for row in a for x in row), Q(0))


def fixture(name, f, x, y, delta=None, dual_l=None, dual_k=None,
            minimum=None, budgets=(), relation_v=None, relation_c=None):
    d, r = len(f), len(y)
    p, n = len(f[0]), len(x[0])
    result = {"id": name, "shape": {"d": d, "p": p, "n": n, "r": r},
              "F": canonical(f), "X": canonical(x), "Y": canonical(y)}
    if delta is None:
        result["expected"] = {"feasible": False,
                              "relation_v": canonical(relation_v),
                              "relation_c": canonical(relation_c)}
    else:
        result["expected"] = {
            "feasible": True, "delta": canonical(delta),
            "dual_L": canonical(dual_l), "dual_K": canonical(dual_k),
            "minimum_norm_squared": str(Q(minimum)),
            "budgets": [{"squared": str(Q(b)), "within": ok} for b, ok in budgets]}
    return result


def build_fixtures():
    e1, e2 = [[1], [0]], [[0], [1]]
    f3, e23 = [[1], [0], [0]], [[0], [1], [0]]
    eps = Q(1, 10**12)
    common_x = [[0, 0], [1, 2]]
    items = [
        fixture("T01_basic", e1, e2, [[2]], [[0, 2]], [[2]], [[0]], 4,
                [(4, True), (Q(399, 100), False)]),
        fixture("T02_zero_target", e1, common_x, [[0, 0]], [[0, 0]],
                [[0, 0]], [[0]], 0, [(0, True)]),
        fixture("T03_capacity_exhausted_zero_target", [[1, 0], [0, 1]], e1,
                [[0]], [[0, 0]], [[0]], [[0, 0]], 0, [(0, True)]),
        fixture("T04_capacity_exhausted_nonzero_target", [[1, 0], [0, 1]], e1,
                [[1]], relation_v=[[1]], relation_c=[[1], [0]]),
        fixture("T05_target_in_protected_span", e1, e1, [[1]],
                relation_v=[[1]], relation_c=[[1]]),
        fixture("T06_compatible_targets", e1, common_x, [[1, 2]], [[0, 1]],
                [[1, 0]], [[0]], 1, [(1, True)]),
        fixture("T07_incompatible_targets", e1, common_x, [[1, 3]],
                relation_v=[[-2], [1]], relation_c=[[0]]),
        fixture("T08_conflict_after_projection", e1, [[1, 2], [1, 1]], [[1, 2]],
                relation_v=[[-1], [1]], relation_c=[[1]]),
        fixture("T09_multiple_outputs", f3, [[0, 0], [1, 0], [0, 1]],
                [[1, 2], [-3, 4]], [[0, 1, 2], [0, -3, 4]],
                [[1, 2], [-3, 4]], [[0], [0]], 30, [(30, True), (29, False)]),
        fixture("T10_redundant_protection", [[1, 2], [0, 0]], e2, [[2]],
                [[0, 2]], [[2]], [[0, 0]], 4, [(4, True)]),
        fixture("T11_free_direction_minimum", f3, e23, [[1]], [[0, 1, 0]],
                [[1]], [[0]], 1, [(1, True)]),
        fixture("T12_near_zero_large_edit", e1, [[1], [eps]], [[1]],
                [[0, 1 / eps]], [[1 / (eps * eps)]], [[-1 / (eps * eps)]],
                10**24, [(10**24, True), (10**24 - 1, False)]),
        fixture("T13_near_zero_small_target", e1, [[1], [eps]], [[eps]],
                [[0, 1]], [[1 / eps]], [[-1 / eps]], 1, [(1, True)]),
        fixture("T14_no_protection", [[], []], e1, [[3]], [[3, 0]], [[3]],
                [[]], 9, [(9, True)]),
        fixture("T15_no_targets", f3, [[], [], []], [[], []],
                [[0, 0, 0], [0, 0, 0]], [[], []], [[0], [0]], 0, [(0, True)]),
        fixture("T16_zero_budget_nonzero_target", e1, e2, [[2]], [[0, 2]],
                [[2]], [[0]], 4, [(0, False)]),
        fixture("T18_zero_protection_columns", [[0, 0, 0], [0, 0, 0]], e1,
                [[1]], [[1, 0]], [[1]], [[0, 0, 0]], 1, [(1, True)]),
        fixture("Q01_exact_before_quantization", [[1], [2]], e1, [[Q(1, 3)]],
                [[Q(1, 3), -Q(1, 6)]], [[Q(5, 12)]], [[-Q(1, 12)]],
                Q(5, 36), [(1, True)]),
        fixture("Q02_exact_before_quantization", f3, [[0], [1], [2]], [[1]],
                [[0, Q(1, 5), Q(2, 5)]], [[Q(1, 5)]], [[0]], Q(1, 5),
                [(Q(11, 50), True), (1, True)]),
    ]
    return items


def verify_fixture(item):
    shape, expected = item["shape"], item["expected"]
    d, p, n, r = (shape[k] for k in ("d", "p", "n", "r"))
    f, x, y = (matrix(item[key], rows, cols) for key, rows, cols in
               (("F", d, p), ("X", d, n), ("Y", r, n)))
    result = {"id": item["id"], "feasible": expected["feasible"]}
    if not expected["feasible"]:
        v = matrix(expected["relation_v"], n, 1)
        c = matrix(expected["relation_c"], p, 1)
        xv = product(x, v, d, n, 1)
        fc = product(f, c, d, p, 1)
        yv = product(y, v, r, n, 1)
        assert xv == fc, item["id"]
        assert yv != zeros(r, 1), item["id"]
        result.update(exact_conflict_checked=True, Yv=canonical(yv))
        return result

    delta = matrix(expected["delta"], r, d)
    l = matrix(expected["dual_L"], r, n)
    k = matrix(expected["dual_K"], r, p)
    assert product(delta, f, r, d, p) == zeros(r, p), item["id"]
    assert product(delta, x, r, d, n) == y, item["id"]
    lx = product(l, transpose(x, d, n), r, n, d)
    kf = product(k, transpose(f, d, p), r, p, d)
    assert delta == [[lx[i][j] + kf[i][j] for j in range(d)] for i in range(r)], item["id"]
    minimum = norm_squared(delta)
    assert minimum == Q(expected["minimum_norm_squared"]), item["id"]
    for budget in expected["budgets"]:
        b = Q(budget["squared"])
        assert b >= 0 and bool(minimum <= b) == budget["within"], item["id"]
    result.update(primal_constraints_checked=True, dual_identity_checked=True,
                  minimum_norm_squared=str(minimum), budgets=expected["budgets"])
    return result


def check_candidate(item, candidate):
    """Check a candidate from an external solver against a proved hand fixture."""
    verify_fixture(item)
    if not item["expected"]["feasible"]:
        raise ValueError("This fixture is exactly infeasible; no successful candidate is possible")
    shape = item["shape"]
    d, p, n, r = (shape[k] for k in ("d", "p", "n", "r"))
    delta = matrix(candidate, r, d)
    f, x, y = (matrix(item[key], rows, cols) for key, rows, cols in
               (("F", d, p), ("X", d, n), ("Y", r, n)))
    protected = product(delta, f, r, d, p)
    residual = subtract(product(delta, x, r, d, n), y, r, n)
    norm = norm_squared(delta)
    feasible = protected == zeros(r, p) and residual == zeros(r, n)
    return {"feasible": feasible,
            "minimum": feasible and norm == Q(item["expected"]["minimum_norm_squared"]),
            "norm_squared": str(norm), "protection_residual": canonical(protected),
            "target_residual": canonical(residual)}


def quantize_grid(values, step):
    step = Q(step)
    if step <= 0:
        raise ValueError("grid step must be positive")
    return [[Q(round(Q(x) / step)) * step for x in row] for row in values]


def verify_quantization(items):
    by_id = {item["id"]: item for item in items}
    reports = []
    q1 = by_id["Q01_exact_before_quantization"]
    rounded = quantize_grid(q1["expected"]["delta"], Q(1, 4))
    report = check_candidate(q1, rounded)
    assert not report["feasible"]
    assert report["protection_residual"] == [["-1/4"]]
    assert report["target_residual"] == [["-1/12"]]
    reports.append({"id": "Q01", "rounded": canonical(rounded), **report})

    q2 = by_id["Q02_exact_before_quantization"]
    rounded = quantize_grid(q2["expected"]["delta"], Q(1, 4))
    report = check_candidate(q2, rounded)
    alternate = [[0, Q(1, 2), Q(1, 4)]]
    alternate_report = check_candidate(q2, alternate)
    assert not report["feasible"] and alternate_report["feasible"]
    assert alternate_report["norm_squared"] == "5/16"
    reports.append({"id": "Q02", "rounded": canonical(rounded), "rounded_check": report,
                    "alternative": canonical(alternate), "alternative_check": alternate_report})

    rounded = quantize_grid(q2["expected"]["delta"], Q(1, 2))
    report = check_candidate(q2, rounded)
    assert report["feasible"] and Q(report["norm_squared"]) > Q(11, 50)
    reports.append({"id": "Q03", "rounded": canonical(rounded), "budget_squared": "11/50",
                    "budget_passed": False, **report})

    old = 2**24
    stored = struct.unpack("f", struct.pack("f", old + 1))[0]
    effective = Q.from_float(stored) - old
    assert effective == 0 and effective != 1
    reports.append({"id": "Q04", "format": "binary32", "old_weight": old,
                    "requested_delta": "1", "effective_delta": str(effective),
                    "target_passed": False})

    overflow_rejected = False
    try:
        large = struct.unpack("f", struct.pack("f", 2.0**128))[0]
        overflow_rejected = not math.isfinite(large)
    except OverflowError:
        overflow_rejected = True
    requested_small = Q(1, 2**150)
    small = struct.unpack("f", struct.pack("f", float(requested_small)))[0]
    assert overflow_rejected and Q.from_float(small) == 0 and requested_small != 0
    reports.append({"id": "Q05", "overflow_rejected": overflow_rejected,
                    "underflow_requested": str(requested_small), "underflow_effective": "0"})

    ties = quantize_grid([[Q(1, 8), Q(3, 8), -Q(1, 8), -Q(3, 8)]], Q(1, 4))
    assert ties == [[0, Q(1, 2), 0, -Q(1, 2)]]
    reports.append({"id": "Q06", "mode": "nearest_even", "tie_results": canonical(ties)})
    return reports


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--fixtures-out", type=Path)
    parser.add_argument("--report-out", type=Path)
    args = parser.parse_args()
    items = build_fixtures()
    exact = [verify_fixture(item) for item in items]
    quantized = verify_quantization(items)
    report = {
        "scope": "Independent hand fixtures with Fraction primal/dual checks; not a main solver or model-quality benchmark",
        "solver_algorithms_used": [],
        "exact_fixtures_checked": len(exact), "quantization_cases_checked": len(quantized),
        "exact_cases": exact, "quantization_cases": quantized,
        "not_covered": ["Production solver input-validation API", "Production runtime arithmetic order",
                        "Quantized-domain global optimization", "Recurrent feature-set completeness"]}
    if args.fixtures_out:
        args.fixtures_out.write_text(json.dumps({"fixtures": items}, ensure_ascii=False, indent=2) + "\n")
    if args.report_out:
        args.report_out.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n")
    print(json.dumps({"exact_fixtures_checked": len(exact), "quantization_cases_checked": len(quantized),
                      "all_checks_passed": True}, ensure_ascii=False))


if __name__ == "__main__":
    main()
