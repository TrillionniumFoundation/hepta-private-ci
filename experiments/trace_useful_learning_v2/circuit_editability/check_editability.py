#!/usr/bin/env python3
"""Exact rational readout-editability diagnostics; no numerical package required."""
if not __debug__:
    raise SystemExit("Python optimization disables required checks; rerun without -O.")

import argparse
from fractions import Fraction as F
import hashlib
import json
from pathlib import Path


def matrix(rows):
    return [[F(x) for x in row] for row in rows]


def zeros(rows, columns):
    return [[F(0) for _ in range(columns)] for _ in range(rows)]


def identity(n):
    return [[F(i == j) for j in range(n)] for i in range(n)]


def transpose(a):
    return [list(column) for column in zip(*a, strict=True)]


def mul(a, b):
    assert a and b and len(a[0]) == len(b)
    columns = transpose(b)
    return [[sum((x * y for x, y in zip(row, col, strict=True)), F(0))
             for col in columns] for row in a]


def add(a, b, sign=1):
    assert len(a) == len(b)
    return [[x + sign * y for x, y in zip(ar, br, strict=True)]
            for ar, br in zip(a, b, strict=True)]


def inverse(a):
    n = len(a)
    assert n and all(len(row) == n for row in a)
    augmented = [row[:] + unit for row, unit in zip(a, identity(n), strict=True)]
    for column in range(n):
        pivot = next((r for r in range(column, n) if augmented[r][column]), None)
        assert pivot is not None, "singular matrix"
        augmented[column], augmented[pivot] = augmented[pivot], augmented[column]
        factor = augmented[column][column]
        augmented[column] = [v / factor for v in augmented[column]]
        for r in range(n):
            if r != column:
                factor = augmented[r][column]
                augmented[r] = [v - factor * w for v, w in
                                zip(augmented[r], augmented[column], strict=True)]
    assert [row[:n] for row in augmented] == identity(n)
    return [row[n:] for row in augmented]


def pivot_columns(a):
    reduced = [row[:] for row in a]
    row = 0
    columns = []
    for column in range(len(a[0])):
        pivot = next((r for r in range(row, len(a)) if reduced[r][column]), None)
        if pivot is None:
            continue
        reduced[row], reduced[pivot] = reduced[pivot], reduced[row]
        factor = reduced[row][column]
        reduced[row] = [v / factor for v in reduced[row]]
        for r in range(row + 1, len(a)):
            factor = reduced[r][column]
            reduced[r] = [v - factor * w for v, w in
                          zip(reduced[r], reduced[row], strict=True)]
        columns.append(column)
        row += 1
        if row == len(a):
            break
    return columns


def pseudoinverse(a):
    """A=C R, with C full column rank and R full row rank; A^+=R^+ C^+."""
    pivots = pivot_columns(a)
    if not pivots:
        return zeros(len(a[0]), len(a))
    c = [[row[j] for j in pivots] for row in a]
    ct = transpose(c)
    c_plus = mul(inverse(mul(ct, c)), ct)
    r = mul(c_plus, a)
    rt = transpose(r)
    r_plus = mul(rt, inverse(mul(r, rt)))
    result = mul(r_plus, c_plus)
    assert mul(c, r) == a
    assert mul(mul(a, result), a) == a
    assert mul(mul(result, a), result) == result
    assert mul(a, result) == transpose(mul(a, result))
    assert mul(result, a) == transpose(mul(result, a))
    return result


def norm_sq(a):
    return sum((value * value for row in a for value in row), F(0))


def encode(a):
    return [[str(value) for value in row] for row in a]


def case(name, k, x, w0, y, expected):
    return {"name": name, "K": matrix(k), "X": matrix(x),
            "W0": matrix(w0), "Y": matrix(y),
            "expected": None if expected is None else matrix(expected)}


def fixtures():
    return [
        case("nonorthogonal_protection", [[1], [1]], [[1], [0]],
             [[1, 2]], [[4]], [[3, -3]]),
        case("orthogonal_spare_coordinate", [[1], [0]], [[0], [1]],
             [[3, 4]], [[7]], [[0, 3]]),
        case("saturated_incompatible", [[1, 0], [0, 1]], [[1], [1]],
             [[1, 2]], [[4]], None),
        case("collinear_consistent_targets", [[1], [0], [0]],
             [[0, 0], [1, 2], [0, 0]], [[1, 2, 3]], [[5, 10]],
             [[0, 3, 0]]),
        case("collinear_inconsistent_targets", [[1], [0], [0]],
             [[0, 0], [1, 2], [0, 0]], [[1, 2, 3]], [[5, 11]], None),
        case("multiple_outputs", [[1], [0], [0]], [[0, 0], [1, 0], [0, 1]],
             [[1, 2, 3], [4, 5, 6]], [[7, 8], [9, 10]],
             [[0, 5, 5], [0, 4, 4]]),
        case("zero_protected_span", [[0], [0]], [[1, 0], [0, 1]],
             [[1, 2]], [[3, 4]], [[2, 2]]),
        case("saturated_already_satisfied", [[1, 0], [0, 1]], [[1], [1]],
             [[1, 2]], [[3]], [[0, 0]]),
        case("q24_protection_rounding", [[1], [2]], [[3], [0]],
             [[0, 0]], [[1]], [[F(1, 3), F(-1, 6)]]),
        case("dependent_protected_columns", [[1, 2], [1, 2]], [[1], [0]],
             [[1, 2]], [[4]], [[3, -3]]),
    ]


def analyze(item):
    k, x, w0, y = (item[key] for key in ("K", "X", "W0", "Y"))
    d = len(k)
    p = add(identity(d), mul(k, pseudoinverse(k)), -1)
    assert p == transpose(p) and mul(p, p) == p
    assert mul(p, k) == zeros(d, len(k[0]))
    b = mul(p, x)
    b_plus = pseudoinverse(b)
    e = add(y, mul(w0, x), -1)
    attainable = mul(mul(e, b_plus), b) == e
    assert attainable == (item["expected"] is not None), item["name"]
    exact = None
    if attainable:
        exact = mul(e, b_plus)
        assert exact == item["expected"], (item["name"], encode(exact))
        assert mul(exact, k) == zeros(len(w0), len(k[0]))
        assert mul(add(w0, exact), x) == y
    bt = transpose(b)
    system = add(mul(b, bt), identity(d))  # frozen lambda=1
    rhs = mul(e, bt)
    soft = mul(rhs, inverse(system))
    assert mul(soft, system) == rhs
    assert mul(soft, k) == zeros(len(w0), len(k[0]))
    residual = add(mul(soft, x), e, -1)
    soft_objective = norm_sq(residual) + norm_sq(soft)
    assert soft_objective <= norm_sq(e)
    report = {
        "name": item["name"], "dimension": d,
        "protected_rank": len(pivot_columns(k)),
        "projected_new_rank": len(pivot_columns(b)),
        "exact_target_feasible": attainable,
        "protected_features": encode(k), "new_features": encode(x),
        "parent": encode(w0), "targets": encode(y),
        "residual": encode(e), "projector": encode(p),
        "minimum_norm_exact_edit": None if exact is None else encode(exact),
        "soft_lambda": "1", "soft_edit": encode(soft),
        "soft_target_residual": encode(residual),
        "soft_objective": str(soft_objective),
        "zero_edit_objective": str(norm_sq(e)),
    }
    if item["name"] == "q24_protection_rounding":
        scale = 1 << 24
        integers = [[round(value * scale) for value in row] for row in exact]
        quantized = [[F(value, scale) for value in row] for row in integers]
        drift = mul(quantized, k)
        error = add(quantized, exact, -1)
        assert integers == [[5592405, -2796203]]
        assert drift == [[F(-1, scale)]]
        for row in error:
            assert all(abs(value) <= F(1, 2 * scale) for value in row)
        bound = sum(abs(row[0]) for row in k) / (2 * scale)
        assert abs(drift[0][0]) <= bound
        report["q24"] = {
            "scale": scale, "stored_integer_edit": integers,
            "protected_output_drift": encode(drift),
            "per_output_bound": str(bound),
            "new_target_residual": encode(add(mul(quantized, x), e, -1)),
        }
    return report


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    reports = [analyze(item) for item in fixtures()]
    serial_losses = {(a, b): F((a * b - 2) ** 2) for a, b in ((1, 1), (2, 1), (1, 2), (2, 2))}
    assert list(serial_losses.values()) == [F(1), F(0), F(0), F(4)]
    result = {
        "serial_cell_interference": {str(pair): str(loss) for pair, loss in serial_losses.items()},
        "schema": "hepta.research.constrained-readout-editability.v1",
        "status": "PASS_EXACT_RATIONAL_DIAGNOSTIC",
        "script_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        "cases": reports,
        "case_count": len(reports),
        "feasible_case_count": sum(item["exact_target_feasible"] for item in reports),
        "arithmetic": "Python Fraction, with explicit four pseudoinverse identities",
        "scope": "Frozen small algebraic fixtures; no neural model, native execution or timing comparison.",
    }
    raw = (json.dumps(result, indent=2, sort_keys=True) + "\n").encode()
    with args.output.open("xb") as handle:
        handle.write(raw)
    print(json.dumps({"status": result["status"], "cases": len(reports),
                      "feasible": result["feasible_case_count"],
                      "output_sha256": hashlib.sha256(raw).hexdigest()}))


if __name__ == "__main__":
    main()
