"""Search new nonnegative dual directions; certify only with exact arithmetic.

This module does not evaluate or edit a neural network.  The numerical search
uses derivatives of a finite convex quadratic in dual variables, not neural
training gradients.  Original A, b and row provenance must be admitted by the
caller before a result can be associated with a scientific checkpoint.
"""
from fractions import Fraction
import hashlib
import math
import time

import numpy as np


def words(value, ndim):
    array = np.asarray(value)
    if array.dtype != np.dtype("<f8") or array.ndim != ndim:
        raise ValueError("exact little-endian F64 array required")
    if not np.isfinite(array).all():
        raise ValueError("nonfinite input")
    return np.ascontiguousarray(array)


def sha_words(value):
    return hashlib.sha256(value.tobytes(order="C")).hexdigest()


def rational(value):
    return {"numerator": str(value.numerator), "denominator": str(value.denominator)}


def fraction(value):
    return Fraction.from_float(float(value))


def certify(matrix, rhs, direction, radius_squared):
    """Weak duality/Cauchy certificate for A x >= b, ||x||^2 <= R^2.

    Floats are interpreted as their exact binary rational values.  No matrix
    multiplication, norm reduction or approximate tolerance enters the proof.
    An unsuccessful optimizer may still propose a valid certificate; numerical
    optimizer success by itself never establishes infeasibility.
    """
    matrix, rhs, direction = words(matrix, 2), words(rhs, 1), words(direction, 1)
    rows, columns = matrix.shape
    if rows == 0 or columns == 0 or rhs.shape != (rows,) or direction.shape != (rows,):
        raise ValueError("nonempty aligned rows required")
    if not isinstance(radius_squared, Fraction) or radius_squared < 0:
        raise ValueError("nonnegative exact radius squared required")
    if np.any(direction < 0):
        raise ValueError("negative multiplier")
    alpha = Fraction(0)
    image = [Fraction(0) for _ in range(columns)]
    active = np.flatnonzero(direction > 0).tolist()
    products = 0
    for row in active:
        lam = fraction(direction[row])
        alpha += lam * fraction(rhs[row])
        products += 1
        for col in np.flatnonzero(matrix[row]).tolist():
            image[col] += lam * fraction(matrix[row, col])
            products += 1
    beta = sum((x * x for x in image), Fraction(0))
    margin = alpha * alpha - radius_squared * beta
    excluded = alpha > 0 and margin > 0
    unbounded = alpha > 0 and beta == 0
    scale = alpha / beta if alpha > 0 and beta > 0 else None
    best_dual = alpha * alpha / (2 * beta) if scale is not None else None
    return {
        "schema": "hepta.new-dual-direction.exact-certificate.v1",
        "rows": rows, "columns": columns, "positive_multiplier_rows": len(active),
        "input_word_sha256": {
            "matrix": sha_words(matrix), "rhs": sha_words(rhs),
            "direction": sha_words(direction)},
        "alpha": rational(alpha), "beta": rational(beta),
        "radius_squared": rational(radius_squared),
        "squared_cauchy_margin": rational(margin),
        "original_unscaled_dual": rational(alpha - beta / 2),
        "optimal_nonnegative_ray_scale": None if scale is None else rational(scale),
        "maximum_finite_ray_dual": None if best_dual is None else rational(best_dual),
        "ray_unbounded_above": unbounded,
        "recorded_constraint_ball_excluded": excluded,
        "fraction_products": products + columns,
        "scope": "RECORDED_AFFINE_SYSTEM_AND_EXACT_RADIUS_ONLY",
        "source_and_necessary_row_provenance_admitted_here": False,
        "ordered_f64_evaluator_bound": False,
        "neural_forwards": 0, "parameter_writes": 0,
    }


def propose(matrix, rhs, *, max_iterations=2000, max_evaluations=10000):
    """One fixed L-BFGS-B solve on a diagonally scaled concave dual.

    max_iterations and max_evaluations bound only the numerical solver.  A
    supervising process must own the complete wall/CPU budget and termination.
    Candidate generation remains useful when SciPy reports an iteration limit:
    the returned finite nonnegative direction is checked separately.
    """
    from scipy.optimize import minimize

    matrix, rhs = words(matrix, 2), words(rhs, 1)
    if matrix.shape[0] != len(rhs) or not len(rhs) or matrix.shape[1] == 0:
        raise ValueError("nonempty aligned rows required")
    if not (1 <= max_iterations <= 2000 and 1 <= max_evaluations <= 10000):
        raise ValueError("fixed finite search bounds required")
    started, wall = time.process_time(), time.monotonic()
    # Scaling changes only the search coordinates.  All proof inputs remain the
    # original, unscaled F64 words supplied to certify().
    norms = np.linalg.norm(matrix, axis=1)
    scale = np.where(norms > 0, norms, 1.0)
    scaled = matrix / scale[:, None]
    linear = rhs / scale
    calls = 0

    def objective(variables):
        nonlocal calls
        if calls >= max_evaluations:
            raise TimeoutError("declared dual evaluation budget exhausted")
        calls += 1
        image = scaled.T @ variables
        value = float(0.5 * np.dot(image, image) - np.dot(linear, variables))
        gradient = scaled @ image - linear
        if not math.isfinite(value) or not np.isfinite(gradient).all():
            raise FloatingPointError("nonfinite convex search state")
        return value, gradient

    result = minimize(objective, np.zeros(len(rhs), dtype="<f8"), jac=True,
        method="L-BFGS-B", bounds=[(0.0, None)] * len(rhs),
        options={"maxiter": max_iterations, "maxfun": max_evaluations,
                 "maxls": 40, "ftol": 1e-15, "gtol": 1e-10, "maxcor": 30})
    direction = np.ascontiguousarray(result.x / scale, dtype="<f8")
    if not np.isfinite(direction).all() or np.any(direction < 0):
        raise FloatingPointError("invalid returned direction")
    record = {
        "schema": "hepta.new-dual-direction.numerical-proposal.v1",
        "solver": "scipy.optimize.minimize/L-BFGS-B",
        "initialization": "all-zero; original multiplier not required or reconstructed",
        "new_numerical_solves": 1,
        "derivative_scope": "analytic convex dual quadratic; no neural training gradient",
        "success": bool(result.success), "status": int(result.status),
        "message": str(result.message), "iterations": int(result.nit),
        "objective_and_gradient_calls": calls,
        "max_iterations": max_iterations, "max_evaluations": max_evaluations,
        "returned_direction_sha256": sha_words(direction),
        "body_cpu_seconds": time.process_time() - started,
        "body_wall_seconds": time.monotonic() - wall,
        "body_cost_excludes_imports_and_outer_admission": True,
        "quality_or_feasibility_claim_from_optimizer_status": False,
        "neural_forwards": 0, "neural_gradients": 0, "parameter_writes": 0,
    }
    return direction, record
