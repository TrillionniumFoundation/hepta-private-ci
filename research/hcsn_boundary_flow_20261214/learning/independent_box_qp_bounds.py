"""Exact-rational tangent lower bound for a proposed three-dimensional QP step.

This check does not enumerate active faces and does not call the candidate
solver. Binary64 inputs and the returned point are treated as exact rationals.
It gives a lower/upper objective bound after an exact Sylvester SPD check.
"""
from fractions import Fraction as F

import numpy as np


def encode(value):
    return {"numerator": str(value.numerator), "denominator": str(value.denominator),
            "display_only": float(value)}


def tangent_bounds(matrix, gradient, point, lower, upper):
    def vector(values):
        return [F.from_float(float(v)) for v in values]
    a = [vector(row) for row in matrix]
    g, x, lo, hi = [vector(v) for v in (gradient, point, lower, upper)]
    assert len(a) == len(g) == len(x) == len(lo) == len(hi) == 3
    assert all(a[i][j] == a[j][i] for i in range(3) for j in range(3))
    leading = [a[0][0], a[0][0]*a[1][1] - a[0][1]**2,
               a[0][0]*(a[1][1]*a[2][2] - a[1][2]**2)
               - a[0][1]*(a[0][1]*a[2][2] - a[1][2]*a[0][2])
               + a[0][2]*(a[0][1]*a[1][2] - a[1][1]*a[0][2])]
    assert all(v > 0 for v in leading)
    assert all(lo[i] <= x[i] <= hi[i] for i in range(3))
    ax = [sum(a[i][j] * x[j] for j in range(3)) for i in range(3)]
    value = sum(g[i]*x[i] + x[i]*ax[i]/2 for i in range(3))
    derivative = [g[i] + ax[i] for i in range(3)]
    linear_minimum = sum(derivative[i] * ((lo[i] if derivative[i] >= 0 else hi[i]) - x[i])
                         for i in range(3))
    lower_value = value + linear_minimum
    gap = value - lower_value
    assert gap >= 0
    return {"strictly_positive_leading_principal_minors": [encode(v) for v in leading],
            "feasible_point_objective_upper": encode(value),
            "convex_tangent_objective_lower": encode(lower_value),
            "global_objective_gap_upper": encode(gap),
            "scope": "Exact real SPD quadratic and exact binary-rational bounds/point. This does not bound the nonlinear training loss beyond its separate model acceptance test."}


def fixed_random_checks():
    from box_qp import solve_box_qp
    rng = np.random.default_rng(2026121421)
    rows = []
    for case in range(12):
        design = rng.normal(size=(3, 3))
        matrix = design.T @ design + (.1 + case / 20) * np.eye(3)
        gradient = rng.normal(size=3)
        lower, upper = -rng.uniform(.01, 1, 3), rng.uniform(.01, 1, 3)
        if case % 4 == 0:
            lower[case % 3] = upper[case % 3] = 0.
        point, metadata = solve_box_qp(matrix, gradient, lower, upper)
        bound = tangent_bounds(matrix, gradient, point, lower, upper)
        assert bound["global_objective_gap_upper"]["display_only"] < 1e-12
        rows.append({"case": case, "gap_upper": bound["global_objective_gap_upper"],
                     "projected_kkt_max_abs": metadata["projected_kkt_max_abs"]})
    return {"cases": rows, "all_exact_objective_gap_upper_below_1e12_inverse": True}
