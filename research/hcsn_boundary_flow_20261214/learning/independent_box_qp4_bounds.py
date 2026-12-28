"""Independent exact-rational objective bounds for a four-dimensional QP.

This does not enumerate faces. Exact LDL pivots establish positive
definiteness; a feasible point gives an upper value and the minimum of its
supporting affine function over the box gives a global lower value.
"""
from fractions import Fraction as F

import numpy as np


def encode(value):
    return {"numerator": str(value.numerator), "denominator": str(value.denominator),
            "display_only": float(value)}


def tangent_bounds(matrix, gradient, point, lower, upper):
    def vector(values):
        return [F.from_float(float(value)) for value in values]
    a = [vector(row) for row in matrix]
    g, x, lo, hi = [vector(values) for values in (gradient, point, lower, upper)]
    if len(a) != 4 or any(len(values) != 4 for values in (g, x, lo, hi, *a)):
        raise ValueError("four-dimensional rational QP required")
    if any(a[i][j] != a[j][i] for i in range(4) for j in range(4)):
        raise ValueError("exact symmetric binary-rational matrix required")
    factor, pivots = [[F(0) for _ in range(4)] for _ in range(4)], []
    for index in range(4):
        factor[index][index] = F(1)
        pivot = a[index][index] - sum(factor[index][k]**2 * pivots[k] for k in range(index))
        if pivot <= 0:
            raise ValueError("exact rational LDL positive definiteness failed")
        pivots.append(pivot)
        for row in range(index + 1, 4):
            factor[row][index] = (a[row][index] - sum(
                factor[row][k] * pivots[k] * factor[index][k] for k in range(index))) / pivot
    if any(not lo[i] <= x[i] <= hi[i] for i in range(4)):
        raise ValueError("exact binary-rational candidate infeasible")
    ax = [sum(a[i][j] * x[j] for j in range(4)) for i in range(4)]
    value = sum(g[i] * x[i] + x[i] * ax[i] / 2 for i in range(4))
    derivative = [g[i] + ax[i] for i in range(4)]
    linear_minimum = sum(derivative[i] * ((lo[i] if derivative[i] >= 0 else hi[i]) - x[i]) for i in range(4))
    lower_value = value + linear_minimum
    gap = value - lower_value
    if gap < 0:
        raise ValueError("negative global objective-gap bound")
    return {"strictly_positive_exact_ldl_pivots": [encode(value) for value in pivots],
            "feasible_point_objective_upper": encode(value),
            "convex_tangent_objective_lower": encode(lower_value),
            "global_objective_gap_upper": encode(gap),
            "scope": "Exact real SPD quadratic on these binary-rational inputs. This does not bound the nonlinear training-loss decrease."}


def fixed_random_checks():
    from box_qp4 import solve_box_qp
    rng = np.random.default_rng(2026121461)
    rows = []
    for case in range(12):
        design = rng.normal(size=(4, 4))
        matrix = design.T @ design + (.1 + case / 20) * np.eye(4)
        gradient = rng.normal(size=4)
        lower, upper = -rng.uniform(.01, 1, 4), rng.uniform(.01, 1, 4)
        if case % 3 == 0:
            lower[case % 4] = upper[case % 4] = 0.
        point, metadata = solve_box_qp(matrix, gradient, lower, upper)
        bound = tangent_bounds(matrix, gradient, point, lower, upper)
        if bound["global_objective_gap_upper"]["display_only"] >= 1e-12:
            raise ValueError("four-parameter independent global QP gap")
        rows.append({"case": case, "gap_upper": bound["global_objective_gap_upper"],
                     "projected_kkt_max_abs": metadata["projected_kkt_max_abs"]})
    return {"cases": rows, "all_exact_objective_gap_upper_below_1e12_inverse": True, "pass": True}
