"""Protected minimum-norm edits using a qualified periodic-response Jacobian."""

import numpy as np


STATE_TARGET_SCALE = .1
ACTUAL_TARGET_INCREMENTS = (.0005, .00025, .000125)
TRUST_RADIUS = .1
PROJECTED_ROW_MINIMUM = 1e-6


class EditRejected(ValueError):
    """The declared local linear edit has not met its domain or rank contract."""


def _inputs(row, target):
    if np.iscomplexobj(row) or np.iscomplexobj(target):
        raise EditRejected("Real target row and increment required")
    row = np.asarray(row, dtype=float)
    target_array = np.asarray(target, dtype=float)
    if row.shape != (14,) or target_array.shape != () or not np.isfinite(row).all():
        raise EditRejected("Expected one finite fourteen-coordinate target row and scalar increment")
    target = float(target_array)
    if not np.isfinite(target):
        raise EditRejected("Finite target increment required")
    return row, target


def protected_minimum_norm(row, target):
    """Solve c dx=d, (I7,0) dx=0 in the declared scaled parameter coordinates."""
    row, target = _inputs(row, target)
    projected = row.copy()
    projected[:7] = 0.
    projected_norm = float(np.linalg.norm(projected))
    if not np.isfinite(projected_norm) or projected_norm <= PROJECTED_ROW_MINIMUM:
        raise EditRejected("Target has unresolved sensitivity in the permitted parameter subspace")
    change = projected * (target / projected_norm) / projected_norm
    change_norm = float(np.linalg.norm(change))
    if not np.isfinite(change).all() or change_norm > TRUST_RADIUS:
        raise EditRejected("Minimum-norm edit exceeds the predeclared trust radius")
    constraints = np.vstack([row, np.c_[np.eye(7), np.zeros((7, 7))]])
    desired = np.r_[target, np.zeros(7)]
    u, singular, vh = np.linalg.svd(constraints, full_matrices=False)
    if not np.isfinite(singular).all() or singular[-1] <= 0:
        raise EditRejected("Independent constraint SVD did not resolve full row rank")
    svd_change = vh.T @ ((u.T @ desired) / singular)
    if not np.isfinite(svd_change).all():
        raise EditRejected("Independent SVD solution is nonfinite")
    linear_residual = float(np.max(abs(constraints @ change - desired)))
    svd_relative = float(np.linalg.norm(change - svd_change) /
                         max(np.linalg.norm(change), np.linalg.norm(svd_change), 1e-14))
    if (not np.isfinite(linear_residual) or not np.isfinite(svd_relative)
            or linear_residual > 1e-12 or svd_relative > 5e-12):
        raise EditRejected("Independent linear residual or minimum-norm check failed")
    if not np.array_equal(change[:7], np.zeros(7)):
        raise EditRejected("Protected parameter changes must be exactly zero")
    return {
        "scaled_change": change, "scaled_change_norm": change_norm,
        "target_row": row, "normalized_target": target,
        "projected_row_norm": projected_norm,
        "constraint_singular_values": singular, "independent_svd_change": svd_change,
        "linear_constraint_max_abs_residual": linear_residual,
        "minimum_norm_svd_relative_error": svd_relative,
    }


def unprotected_minimum_norm(row, target):
    """Negative control: omit the lower-parameter protection, retaining all costs."""
    row, target = _inputs(row, target)
    norm = float(np.linalg.norm(row))
    if not np.isfinite(norm) or norm <= PROJECTED_ROW_MINIMUM:
        raise EditRejected("Unprotected target sensitivity is unresolved")
    change = row * (target / norm) / norm
    change_norm = float(np.linalg.norm(change))
    if not np.isfinite(change).all() or change_norm > TRUST_RADIUS:
        raise EditRejected("Unprotected control exceeds the predeclared trust radius")
    return {
        "scaled_change": change, "scaled_change_norm": change_norm,
        "lower_parameter_change_norm": float(np.linalg.norm(change[:7])),
        "linear_target_residual": float(abs(row @ change - target)),
    }
