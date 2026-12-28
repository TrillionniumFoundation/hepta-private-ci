"""Three-dimensional positive-definite box QP by exhaustive face enumeration.

With exact real arithmetic and A positive definite, the minimizer on each face
solves its free principal system. The full optimum lies on one of 27 faces.
This implementation checks finite arithmetic, feasibility and projected KKT.
"""
from itertools import product

import numpy as np


def solve_box_qp(matrix, gradient, lower, upper, feasibility_tolerance=1e-12,
                 projected_kkt_tolerance=1e-9):
    matrix, gradient = np.asarray(matrix, dtype=float), np.asarray(gradient, dtype=float)
    lower, upper = np.asarray(lower, dtype=float), np.asarray(upper, dtype=float)
    if matrix.shape != (3, 3) or any(v.shape != (3,) for v in (gradient, lower, upper)):
        raise ValueError("three dimensional QP required")
    if not all(np.isfinite(v).all() for v in (matrix, gradient, lower, upper)):
        raise ValueError("finite QP data required")
    if not np.all(lower <= upper) or not np.allclose(matrix, matrix.T, rtol=0, atol=1e-14):
        raise ValueError("ordered bounds and symmetric matrix required")
    np.linalg.cholesky(matrix)
    candidates = []
    for mode in product((-1, 0, 1), repeat=3):
        mode = np.asarray(mode)
        active, free = np.flatnonzero(mode != 0), np.flatnonzero(mode == 0)
        point = np.zeros(3)
        point[mode == -1] = lower[mode == -1]
        point[mode == 1] = upper[mode == 1]
        if len(free):
            right = -gradient[free] - matrix[np.ix_(free, active)] @ point[active]
            point[free] = np.linalg.solve(matrix[np.ix_(free, free)], right)
        if np.any(point < lower - feasibility_tolerance) or np.any(point > upper + feasibility_tolerance):
            continue
        point = np.clip(point, lower, upper)
        value = float(gradient @ point + .5 * point @ matrix @ point)
        if not np.isfinite(point).all() or not np.isfinite(value):
            raise ValueError("nonfinite box-QP candidate")
        candidates.append((value, point.copy(), mode.tolist()))
    if not candidates:
        raise ValueError("no feasible box-QP face")
    value, point, mode = min(candidates, key=lambda row: row[0])
    local_gradient = gradient + matrix @ point
    if not np.isfinite(local_gradient).all():
        raise ValueError("nonfinite box-QP local gradient")
    projected = point - np.clip(point - local_gradient, lower, upper)
    kkt = float(np.max(np.abs(projected)))
    if not np.isfinite(value) or not np.isfinite(kkt) or kkt > projected_kkt_tolerance:
        raise ValueError("box-QP projected KKT residual exceeded fixed budget")
    return point, {"objective": value, "selected_face": mode,
                   "faces_enumerated": 27, "feasible_face_candidates": len(candidates),
                   "projected_kkt_max_abs": kkt,
                   "step_lower": lower.tolist(), "step_upper": upper.tolist(),
                   "positive_definite_cholesky_passed": True}


def fixed_self_check():
    first, result = solve_box_qp(np.eye(3), np.array([-2., .5, 3.]),
                                 np.array([-1., -1., -1.]), np.array([1., 1., 1.]))
    if not np.array_equal(first, [1., -.5, -1.]):
        raise ValueError("known diagonal box QP")
    # First coordinate is fixed; its gradient need not have either bound sign.
    second, fixed = solve_box_qp(np.eye(3), np.array([10., .5, 3.]),
                                 np.array([.2, -1., -1.]), np.array([.2, 1., 1.]))
    if not np.array_equal(second, [.2, -.5, -1.]):
        raise ValueError("fixed-coordinate box QP")
    return {"known_diagonal_case": result, "fixed_coordinate_case": fixed, "pass": True}
