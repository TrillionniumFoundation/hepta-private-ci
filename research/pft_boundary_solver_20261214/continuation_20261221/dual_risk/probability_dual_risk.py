"""Zero-risk probability feasibility construction, not an energy optimizer.

The existing affine-endpoint solver cannot decide the less restrictive path
probability problem. This module searches ker([P; F]) directly, using a finite
linear sufficient condition for the original complete-path probability floor.
"""
import math
import time
import numpy as np
from scipy.optimize import linprog
from scipy.special import logsumexp


def _matrix(value, name):
    raw = np.asarray(value)
    if raw.ndim != 2 or raw.dtype.kind not in "iuf":
        raise ValueError(name + " must be a real matrix")
    result = raw.astype(np.float64, copy=True)
    if not np.all(np.isfinite(result)):
        raise ValueError(name + " must be finite")
    return result


def compressed_path_loss(hidden, writable_logits, frozen_logmass, targets, update):
    current = writable_logits + hidden @ update
    target = current[np.arange(len(current)), targets]
    relative = np.column_stack((current - target[:, None], frozen_logmass - target))
    per_token = logsumexp(relative, axis=1)
    return float(np.sum(per_token)), per_token


def zero_risk_probability_candidate(hidden, writable_logits, frozen_logmass,
                                    target_columns, protection, risk_factor, *,
                                    rho=.95, design_rho=.951, time_limit=60.0):
    """Return an independently checked feasible update, or an unresolved report.

    Only a finite fixed-feature problem is addressed. Rejection of the stronger
    equal-margin LP does not establish infeasibility of the probability problem.
    """
    started = time.monotonic()
    h = _matrix(hidden, "hidden")
    z = _matrix(writable_logits, "writable_logits")
    p, f = _matrix(protection, "protection"), _matrix(risk_factor, "risk_factor")
    frozen = np.asarray(frozen_logmass)
    targets = np.asarray(target_columns)
    if (frozen.ndim != 1 or frozen.dtype.kind not in "iuf"
            or targets.ndim != 1 or targets.dtype.kind not in "iu"):
        raise ValueError("finite frozen logmass and integer target vectors required")
    frozen, targets = frozen.astype(float), targets.astype(np.int64)
    n, d = h.shape
    if (not n or not d or z.shape[0] != n or not z.shape[1]
            or p.shape[1] != d or f.shape[1] != d or frozen.shape != (n,)
            or targets.shape != (n,) or not np.all(np.isfinite(frozen))
            or np.any(targets < 0) or np.any(targets >= z.shape[1])):
        raise ValueError("incompatible dimensions or target indices")
    if (not np.isfinite(rho) or not np.isfinite(design_rho)
            or not 0 < rho <= design_rho < 1 or not np.isfinite(time_limit) or time_limit <= 0):
        raise ValueError("0 < rho <= design_rho < 1 and positive finite time limit required")
    protected = np.vstack((p, f))
    if len(protected):
        _, singular, right = np.linalg.svd(protected, full_matrices=True)
        scale = singular[0] if len(singular) else 0.0
        zero = 64 * np.finfo(float).eps * max(protected.shape) * scale
        cutoff = max(1e-12 * scale, 4 * zero)
        if np.any((singular > zero) & (singular <= cutoff)):
            raise ValueError("ambiguous protected/risk numerical rank")
        rank = int(np.count_nonzero(singular > cutoff))
        null = right[rank:].T
    else:
        rank, null, singular = 0, np.eye(d), np.empty(0)
    projected, q = h @ null, z.shape[1]
    dimension = null.shape[1] * q
    report = dict(schema="hepta.pft.zero-risk-probability-construction.v1",
                  accepted=False, rho=float(rho), design_rho=float(design_rho),
                  protection_risk_rank=rank, zero_risk_dimension=null.shape[1],
                  target_rows=n, writable_outputs=q, lp_variables=dimension + 1,
                  minimum_protection_risk_singular=float(singular[-1]) if len(singular) else None,
                  probability_global_energy_optimum=False, general_infeasibility_proven=False,
                  ordinary_F64_diagnostics_only=True, new_model_forward=False,
                  network_backprop_calls=0, population_guarantee=False)
    if not dimension:
        report.update(status="zero_risk_space_empty", wall_seconds=time.monotonic()-started)
        return None, report
    margin = math.log(q / math.expm1(-math.log(design_rho) / n))
    rows, rhs = [], []
    for i in range(n):
        y, feature = targets[i], projected[i]
        for competitor in range(q + 1):
            if competitor == y:
                continue
            row = np.zeros((null.shape[1], q))
            row[:, y] -= feature
            baseline = frozen[i] if competitor == q else z[i, competitor]
            if competitor != q:
                row[:, competitor] += feature
            rows.append(np.append(row.ravel(), 0.0))
            rhs.append(z[i, y] - baseline - margin)
    margin_rows = len(rows)
    for j in range(dimension):
        row = np.zeros(dimension + 1)
        row[j], row[-1] = 1., -1.
        rows.append(row)
        rhs.append(0.)
        row = row.copy()
        row[j] = -1.
        rows.append(row)
        rhs.append(0.)
    objective = np.zeros(dimension + 1)
    objective[-1] = 1.
    options = dict(time_limit=float(time_limit), primal_feasibility_tolerance=1e-9,
                   dual_feasibility_tolerance=1e-9, ipm_optimality_tolerance=1e-10)
    result = linprog(objective, A_ub=np.asarray(rows), b_ub=np.asarray(rhs),
                     bounds=[(None, None)] * dimension + [(0., None)],
                     method="highs", options=options)
    report.update(lp_status=int(result.status), lp_success=bool(result.success),
                  lp_message=str(result.message), lp_iterations=int(result.nit),
                  margin=float(margin), margin_constraints=margin_rows,
                  lp_constraints=len(rows), solver_options=options)
    if not result.success or result.x is None:
        report.update(status="sufficient_margin_lp_unresolved", wall_seconds=time.monotonic()-started)
        return None, report
    coordinates = result.x[:-1].reshape(null.shape[1], q)
    update = null @ coordinates
    loss, per_token = compressed_path_loss(h, z, frozen, targets, update)
    protection_max = float(np.max(np.abs(p @ update), initial=0.))
    risk = .5 * float(np.sum((f @ update) ** 2))
    full_null_residual = float(np.linalg.norm(protected @ update))
    margin_slack = np.asarray(rhs[:margin_rows]) - np.asarray(rows[:margin_rows]) @ result.x
    accepted = (np.all(np.isfinite(update)) and np.isfinite(loss) and loss <= -math.log(rho)
                and protection_max <= 1e-8 and risk <= 1e-16
                and np.min(margin_slack) >= -1e-7)
    report.update(accepted=bool(accepted), status="feasible_construction" if accepted else "original_checks_rejected",
                  path_loss=loss, path_probability=float(math.exp(-loss)),
                  conditional_probabilities=np.exp(-per_token).tolist(),
                  protection_max=protection_max, risk=risk,
                  full_null_residual=full_null_residual, minimum_margin_slack=float(np.min(margin_slack)),
                  energy=.5*float(np.sum(update**2)), coordinate_linf=float(result.x[-1]),
                  wall_seconds=time.monotonic()-started)
    return (update if accepted else None), report
