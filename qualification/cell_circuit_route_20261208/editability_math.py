"""Exact rank/lower-bound certificates beside floating edit solvers."""

from fractions import Fraction
import hashlib
import json
import time
import warnings

import numpy as np
from scipy.optimize import linprog
from scipy import sparse

Q = 1 << 24
PRIME = 2**31 - 1


def determinant_mod_python(rows):
    a = [[int(v) % PRIME for v in row] for row in rows]
    value = 1
    for col in range(len(a)):
        pivot = next((i for i in range(col, len(a)) if a[i][col]), None)
        if pivot is None:
            return 0
        if pivot != col:
            a[col], a[pivot] = a[pivot], a[col]
            value = -value
        entry = a[col][col]
        value = value * entry % PRIME
        inverse = pow(entry, PRIME - 2, PRIME)
        for i in range(col + 1, len(a)):
            factor = a[i][col] * inverse % PRIME
            a[i][col:] = [(x - factor * y) % PRIME for x, y in zip(a[i][col:], a[col][col:])]
    return value % PRIME


def rank_certificate(q):
    started = time.perf_counter_ns()
    a = np.asarray(q, dtype=np.int64) % PRIME
    original_rows, pivots, rank = list(range(len(a))), [], 0
    # Products of two residues are < 2^62; signed i64 arithmetic is exact here.
    for col in range(a.shape[1]):
        candidates = np.flatnonzero(a[rank:, col])
        if not len(candidates):
            continue
        pivot = rank + int(candidates[0])
        a[[rank, pivot]] = a[[pivot, rank]]
        original_rows[rank], original_rows[pivot] = original_rows[pivot], original_rows[rank]
        a[rank] = a[rank] * pow(int(a[rank, col]), PRIME - 2, PRIME) % PRIME
        if rank + 1 < len(a):
            a[rank + 1:] = (a[rank + 1:] - a[rank + 1:, col, None] * a[rank]) % PRIME
        pivots.append(col)
        rank += 1
        if rank == len(a):
            break
    rows = original_rows[:rank]
    minor = np.asarray(q)[np.ix_(rows, pivots)]
    determinant = determinant_mod_python(minor.tolist())
    if rank and determinant == 0:
        raise ArithmeticError("independent exact minor verification failed")
    return {"prime": PRIME, "rational_rank_lower_bound": rank, "row_count": len(q),
            "full_row_rank_proved": rank == len(q), "pivot_rows": rows, "pivot_columns": pivots,
            "minor_determinant_mod_prime": determinant,
            "matrix_integer_sha256": hashlib.sha256(json.dumps(np.asarray(q).tolist(), separators=(",", ":")).encode()).hexdigest(),
            "wall_ns": time.perf_counter_ns() - started}


def exact_dual_lower_bound(q, b_scaled, dual):
    if not np.isfinite(dual).all():
        raise ValueError("nonfinite numerical dual")
    z = [int(round(float(v) * 2**40)) for v in dual]
    numerator = sum(a * int(b) for a, b in zip(z, b_scaled))
    if numerator < 0:
        z, numerator = [-v for v in z], -numerator
    transformed = [sum(int(q[i, j]) * z[i] for i in range(len(q))) for j in range(q.shape[1])]
    norm_numerator = sum(abs(v) for v in transformed)
    if norm_numerator == 0:
        return {"zero_transformed_dual": True, "inconsistent_equalities_proved": numerator != 0, "dual_integer": z}
    bound = Fraction(numerator, Q * norm_numerator)
    return {"dual_integer": z, "numerator": str(bound.numerator), "denominator": str(bound.denominator),
            "lower_bound_float_for_display": float(bound), "native_parameter_box_infeasible_proved": bound > 8,
            "verification": "arbitrary-precision integers; normalized equality dual; no optimality assumption"}


def projected_ridge(z, r, parent, target, regularization=.01):
    started = time.perf_counter_ns()
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always")
        _, singular, vh = np.linalg.svd(r, full_matrices=False)
        tolerance = np.finfo(float).eps * max(r.shape) * singular[0]
        rank = int(np.sum(singular > tolerance))
        basis = vh[:rank].T
        projected = z - (z @ basis) @ basis.T
        residual_target = target - z @ parent
        alpha = np.linalg.solve(projected @ projected.T + regularization * np.eye(len(z)), residual_target)
        delta = projected.T @ alpha
        coefficients = parent + delta
    retention_residual = float(np.max(np.abs(r @ delta)))
    error = z @ coefficients - target
    normal = projected.T @ error + regularization * delta
    return coefficients, {"method": "nullspace_projected_ridge", "lambda": regularization,
            "retention_singular_values": singular.tolist(), "numerical_rank": rank, "rank_tolerance": tolerance,
            "retention_residual_max_abs": retention_residual, "normal_residual_max_abs": float(np.max(np.abs(normal))),
            "training_squared_error": float(error @ error), "delta_squared_norm": float(delta @ delta),
            "coefficient_max_abs": float(np.max(np.abs(coefficients))), "wall_ns": time.perf_counter_ns() - started,
            "warnings": [str(w.message) for w in caught]}


def minimum_infinity_interpolant(q, b_scaled):
    started = time.perf_counter_ns()
    x = q.astype(np.float64) / Q
    target = np.asarray([int(v) / Q**2 for v in b_scaled], dtype=np.float64)
    dimension = q.shape[1]
    inequality = sparse.hstack([sparse.vstack([sparse.eye(dimension), -sparse.eye(dimension)]),
                                -np.ones((2 * dimension, 1))], format="csc")
    equality = sparse.hstack([sparse.csc_matrix(x), np.zeros((len(x), 1))], format="csc")
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always")
        result = linprog([0.] * dimension + [1.], A_ub=inequality, b_ub=np.zeros(2 * dimension),
                         A_eq=equality, b_eq=target, bounds=[(None, None)] * dimension + [(0, None)],
                         method="highs", options={"primal_feasibility_tolerance": 1e-9, "dual_feasibility_tolerance": 1e-9})
    receipt = {"method": "minimum_complete_coefficient_infinity_norm_interpolation", "success": bool(result.success),
               "status": int(result.status), "message": result.message, "iterations": int(result.nit),
               "solver_wall_ns": time.perf_counter_ns() - started, "warnings": [str(w.message) for w in caught]}
    if not result.success:
        return None, receipt
    coefficients = result.x[:-1]
    receipt.update(t=float(result.x[-1]), coefficient_max_abs=float(np.max(np.abs(coefficients))),
                   equality_residual_max_abs=float(np.max(np.abs(x @ coefficients - target))),
                   exact_dual_bound=exact_dual_lower_bound(q, b_scaled, result.eqlin.marginals))
    receipt["total_wall_ns_including_certificate"] = time.perf_counter_ns() - started
    return coefficients, receipt
