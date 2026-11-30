"""One active-row least-squares proposal; exact gates decide feasibility."""
from fractions import Fraction
import hashlib
import time

import numpy as np

RCOND = 1e-12
GUARD = 1e-8
MAX_ROWS = 64
DIMENSION = 147


def sha_words(array):
    return hashlib.sha256(np.ascontiguousarray(array, dtype="<f8").tobytes()).hexdigest()


def pair(value):
    return dict(numerator=str(value.numerator), denominator=str(value.denominator))


def validate(matrix, rhs, direction):
    if (not isinstance(matrix, np.ndarray) or matrix.dtype != np.dtype("<f8")
            or matrix.ndim != 2 or matrix.shape[1] != DIMENSION
            or not 0 < len(matrix) <= MAX_ROWS
            or not isinstance(rhs, np.ndarray) or rhs.dtype != np.dtype("<f8")
            or rhs.shape != (len(matrix),)
            or not isinstance(direction, np.ndarray) or direction.dtype != np.dtype("<f8")
            or direction.shape != rhs.shape
            or not all(np.isfinite(x).all() for x in (matrix, rhs, direction))
            or np.any(direction < 0)):
        raise ValueError("bounded finite recorded system and nonnegative direction required")


def propose(matrix, rhs, direction, work, budget):
    """Positive support of the one retained direction; no row or margin search."""
    validate(matrix, rhs, direction)
    active = np.flatnonzero(direction > 0)
    if not len(active):
        raise ValueError("no positive support in the retained direction")
    budget()
    start, wall = time.process_time(), time.monotonic()
    strengthened = rhs[active] + GUARD * (1.0 + np.abs(rhs[active]))
    if not np.isfinite(strengthened).all():
        raise ArithmeticError("finite proposed active right-hand side")
    work["new_lstsq_calls_attempted"] = 1
    point, residuals, rank, singular = np.linalg.lstsq(matrix[active], strengthened, rcond=RCOND)
    work["new_lstsq_calls_returned"] = 1
    if point.shape != (DIMENSION,) or not np.isfinite(point).all() or not np.isfinite(singular).all():
        raise ArithmeticError("finite least-squares return required")
    budget()
    report = dict(schema="hepta.cutoff-active-primal-proposal.v1",
        active_rows=active.tolist(), active_rows_count=len(active), rank=int(rank),
        rcond=RCOND, guard=GUARD, singular_values_sha256=sha_words(singular),
        point_sha256=sha_words(point), strengthened_rhs_sha256=sha_words(strengthened),
        numerical_residuals=residuals.tolist(), numerical_feasibility_claim=False,
        exact_minimum_norm_claim=False, new_neural_gradients=0, new_neural_forwards=0,
        fixed_numerical_calls=1, body_cpu_seconds=time.process_time()-start,
        body_wall_seconds=time.monotonic()-wall)
    return point, singular, strengthened, report


def certify(matrix, rhs, point, radius_squared, budget=lambda: None):
    """All dyadic coefficients and candidate words are interpreted exactly."""
    validate(matrix, rhs, np.zeros(len(rhs), dtype="<f8"))
    if (not isinstance(point, np.ndarray) or point.dtype != np.dtype("<f8")
            or point.shape != (DIMENSION,) or not np.isfinite(point).all()
            or not isinstance(radius_squared, Fraction) or radius_squared < 0):
        raise ValueError("represented primal point and exact nonnegative radius required")
    x = [Fraction.from_float(float(v)) for v in point]
    slacks = []
    for row, bound in zip(matrix, rhs):
        budget()
        slacks.append(sum((Fraction.from_float(float(a))*b for a, b in zip(row, x)), Fraction(0))
                      - Fraction.from_float(float(bound)))
    squared = sum((v*v for v in x), Fraction(0))
    affine = all(v >= 0 for v in slacks)
    ball = squared <= radius_squared
    return dict(schema="hepta.cutoff-exact-primal-certificate.v1",
        scope="RECORDED_RELAXED_AFFINE_SUBSET_OVER_REAL_DISPLACEMENTS_ONLY",
        rows=len(matrix), columns=DIMENSION,
        input_word_sha256=dict(matrix=sha_words(matrix), rhs=sha_words(rhs), point=sha_words(point)),
        squared_norm=pair(squared), radius_squared=pair(radius_squared),
        ball_slack=pair(radius_squared-squared), row_slacks=[pair(v) for v in slacks],
        minimum_row_slack=pair(min(slacks)),
        all_recorded_rows_satisfied=affine, original_ball_satisfied=ball,
        recorded_relaxed_ball_has_exact_feasible_point=affine and ball,
        failed_gate_is_not_an_infeasibility_certificate=True,
        all_657_policy_rows_verified=False, actual_f64_policy_verified=False,
        source_and_necessity_provenance_admitted_here=False,
        represented_checkpoint_edit_created=False, new_global_NDU_bound=False,
        production_adoption=False)
