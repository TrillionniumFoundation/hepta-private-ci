"""Bounded F64 Gram proposals; exact dyadic residuals decide interpolation."""
import math
from english_pair_math import Q24, f64words, need

PIVOT_RELATIVE = 2.0 ** -40
RESIDUAL_DENOMINATOR = 64


def finite(value):
    need(math.isfinite(value), "finite F64 Gram arithmetic")
    return value


def dyadic(values):
    ratios = [float(v).as_integer_ratio() for v in values]
    denominator = max(d for _, d in ratios)
    need(denominator.bit_length() <= 4096
         and all(denominator % d == 0 for _, d in ratios), "bounded dyadic common grid")
    numerators = [n * (denominator // d) for n, d in ratios]
    need(all(abs(n).bit_length() <= 4096 for n in numerators), "bounded dyadic words")
    return numerators, denominator


def fit_one(name, x, targets, tick, record):
    n, width = len(x), len(x[0])
    need((n, width) in ((48, 384), (5, 33))
         and len(targets) == n and all(len(r) == width for r in x)
         and all(len(r) == 4 for r in targets), "fixed Gram dimensions")
    record.update(name=name, complete=False, n=n, width=width,
                  exact_gram_multiplications=0, factor_pivots=[],
                  proposal_weight_multiplications=0, residual_multiplications=0,
                  factor_divisions=0, factor_updates=0, triangular_multiplications=0,
                  solve_divisions=0)
    exact = [[0] * n for _ in range(n)]
    for i in range(n):
        tick()
        for j in range(i, n):
            value = sum(x[i][k] * x[j][k] for k in range(width))
            record["exact_gram_multiplications"] += width
            exact[i][j] = exact[j][i] = value
    record["gram_numerators_decimal"] = [[str(v) for v in row] for row in exact]
    record["gram_denominator"] = str(Q24 * Q24)
    gram = [[finite(v / (Q24 * Q24)) for v in row] for row in exact]
    record["gram_f64_le"] = [f64words(row) for row in gram]
    lu = [row[:] for row in gram]
    permutation = list(range(n))
    record["partial_lu_rows_f64"] = lu
    record["partial_permutation"] = permutation
    threshold = PIVOT_RELATIVE * max(1.0, max(abs(v) for row in gram for v in row))
    record["absolute_pivot_threshold_f64_le"] = f64words([threshold])[0]
    for k in range(n):
        tick()
        pivot = min(range(k, n), key=lambda i: (-abs(lu[i][k]), i))
        pvalue = lu[pivot][k]
        record["factor_pivots"].append({"column": k, "row": pivot,
                                        "value_f64_le": f64words([pvalue])[0]})
        need(abs(pvalue) > threshold,
             "Gram numerical rank/conditioning rejected; no ridge and no infeasibility claim")
        if pivot != k:
            lu[k], lu[pivot] = lu[pivot], lu[k]
            permutation[k], permutation[pivot] = permutation[pivot], permutation[k]
        for i in range(k + 1, n):
            lu[i][k] = finite(lu[i][k] / lu[k][k])
            record["factor_divisions"] += 1
            for j in range(k + 1, n):
                lu[i][j] = finite(lu[i][j] - lu[i][k] * lu[k][j])
                record["factor_updates"] += 1
    record["permutation"] = permutation
    record["lu_f64_le"] = [f64words(row) for row in lu]
    dual = [[0.0] * 4 for _ in range(n)]
    record["partial_dual_rows_f64"] = dual
    for action in range(4):
        tick()
        y = [0.0] * n
        for i in range(n):
            y[i] = finite(float(targets[permutation[i]][action])
                          - math.fsum(lu[i][j] * y[j] for j in range(i)))
            record["triangular_multiplications"] += i
        for i in range(n - 1, -1, -1):
            dual[i][action] = finite((y[i] - math.fsum(
                lu[i][j] * dual[j][action] for j in range(i + 1, n))) / lu[i][i])
            record["triangular_multiplications"] += n - i - 1
            record["solve_divisions"] += 1
    record["dual_f64_le"] = [f64words(row) for row in dual]
    columns = []
    for action in range(4):
        tick()
        column = [finite(math.fsum((x[i][j] / Q24) * dual[i][action]
                                  for i in range(n))) for j in range(width)]
        record["proposal_weight_multiplications"] += n * width
        columns.append([0.0 if v == 0.0 else v for v in column])
    record["weight_columns_f64_le"] = [f64words(c) for c in columns]
    residuals, passed = [], True
    for action, column in enumerate(columns):
        p, d = dyadic(column)
        row_residuals = []
        for i in range(n):
            tick()
            numerator = sum(p[j] * x[i][j] for j in range(width))
            record["residual_multiplications"] += width
            error = numerator - targets[i][action] * d * Q24
            ok = RESIDUAL_DENOMINATOR * abs(error) <= d * Q24
            passed = passed and ok
            row_residuals.append({"numerator": str(error), "denominator": str(d * Q24),
                                  "within_1_over_64": ok})
        residuals.append(row_residuals)
    record["exact_residuals"] = residuals
    record["residual_gate_passed"] = passed
    record["complete"] = True
    need(passed, "F64 interpolation residual exceeds fixed 1/64 gate")
    return columns


def solve(matrices, potentials, tick, records):
    columns = []
    for name, x, target in zip(("left", "right", "control"), matrices, potentials):
        record = {}
        records[name] = record
        columns.append(fit_one(name, x, target, tick, record))
    # Every final predictor has exactly 800 public coordinates and one bias.
    return [columns[0][a] + columns[1][a] + columns[2][a] for a in range(4)]
