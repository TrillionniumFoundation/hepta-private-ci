"""Numerical SPD and primal/metric-dual certificates in declared fit coordinates.

For exact full-rank A theta = y, the accepted point uniquely minimizes
0.5 theta^T M theta for any SPD M. We check M theta = A^T W lambda
with measured FP64 errors; this is a certificate for the target equations,
not a task-loss gradient or an optimizer over a residual tolerance tube.
"""
import hashlib
import math
import numpy as np


class MetricRejected(ValueError):
    pass


def certificate(design, target, coefficients, policy, *, metric_diagonal=None,
                residual_diagonal=None, supplied_dual=None):
    a = np.asarray(design, dtype=np.float64)
    y = np.asarray(target, dtype=np.float64)
    theta = np.asarray(coefficients, dtype=np.float64)
    n, p = a.shape
    md = np.ones(p) if metric_diagonal is None else np.asarray(metric_diagonal, dtype=np.float64)
    rd = np.ones(n) if residual_diagonal is None else np.asarray(residual_diagonal, dtype=np.float64)
    if md.shape != (p,) or rd.shape != (n,) or not np.isfinite(md).all() or not np.isfinite(rd).all() or np.any(md <= 0) or np.any(rd <= 0):
        raise MetricRejected('metric_not_spd')
    # A positive diagonal is a complete SPD witness, with an exact represented
    # Cholesky factor. We still compute and verify the actual factor below.
    chol = np.diag(np.sqrt(md))
    spd_error = float(abs(chol @ chol.T - np.diag(md)).max())
    if spd_error > 1e-14 * max(1., float(abs(md).max())):
        raise MetricRejected('metric_cholesky')
    b = np.sqrt(rd)[:, None] * a
    u, singular, vh = np.linalg.svd(b, full_matrices=False)
    rank = int(np.sum(singular > singular[0] * policy['rank_relative']))
    if rank != p:
        raise MetricRejected('dual_rank')
    vector = theta.ndim == 1
    state = theta[:, None] if vector else theta
    weighted_state = md[:, None] * state
    # eta = sqrt(W) lambda; A^T W lambda = B^T eta = M theta.
    eta = u @ ((vh @ weighted_state) / singular[:, None])
    dual = eta / np.sqrt(rd)[:, None]
    if supplied_dual is not None:
        dual = np.asarray(supplied_dual, dtype=np.float64)
        if vector and dual.ndim == 1:
            dual = dual[:, None]
        if dual.shape != eta.shape or not np.isfinite(dual).all():
            raise MetricRejected('dual_shape_or_finite')
    stationarity = weighted_state - a.T @ (rd[:, None] * dual)
    dual_residual = float(abs(stationarity).max())
    tolerance = policy['dual_absolute'] + policy['dual_relative'] * float(abs(weighted_state).max())
    if not math.isfinite(dual_residual) or dual_residual > tolerance:
        raise MetricRejected('metric_dual_stationarity')
    primal = a @ theta - y
    primal_max = float(abs(primal).max())
    primal_tolerance = policy['linear_absolute'] + policy['linear_relative'] * float(abs(y).max())
    if not math.isfinite(primal_max) or primal_max > primal_tolerance:
        raise MetricRejected('metric_primal_residual')
    return {
        'objective': 'minimum fit-coordinate norm at equality constraints; reference zero',
        'equations': 'A theta=y; M theta=A^T W lambda',
        'rows': n, 'columns': p, 'outputs': state.shape[1],
        'metric_diagonal': md.tolist(), 'residual_diagonal': {'count': n, 'all_one': bool(np.array_equal(rd, np.ones(n))), 'values': None if np.array_equal(rd, np.ones(n)) else rd.tolist()},
        'minimum_spd_diagonal': float(min(md.min(), rd.min())),
        'cholesky_reconstruction_error': spd_error,
        'rank': rank, 'condition_number': float(singular[0]/singular[-1]),
        'primal_max': primal_max, 'primal_tolerance': primal_tolerance,
        'metric_dual_max': dual_residual, 'metric_dual_tolerance': tolerance,
        'dual_l2': float(np.linalg.norm(dual)),
        'dual': (dual[:, 0] if vector else dual).tolist(),
        'design_sha256_f64le': hashlib.sha256(a.astype('<f8').tobytes()).hexdigest(),
        'target_sha256_f64le': hashlib.sha256(y.astype('<f8').tobytes()).hexdigest(),
        'fit_coefficients_sha256_f64le': hashlib.sha256(theta.astype('<f8').tobytes()).hexdigest(),
    }
