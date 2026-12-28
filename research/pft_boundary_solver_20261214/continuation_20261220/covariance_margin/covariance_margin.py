"""Full covariance metric for the fixed full-vocabulary greedy margin problem."""
from pathlib import Path
import sys
import time

import numpy as np
from scipy.linalg import solve_triangular

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "output_margin"))
from margin_qp import make_problem, solve_margin


def solve_covariance_margin(hidden, logits, targets, writable, protection,
                            reference_hidden, penalty, *, margin=1.0):
    started = time.monotonic()
    values = [np.asarray(a) for a in (hidden, logits, protection, reference_hidden)]
    if any(a.dtype.kind not in "fiu" or a.ndim != 2 or not np.isfinite(a).all()
           for a in values):
        raise ValueError("finite real matrices required")
    h, z, p, r = [np.asarray(a, dtype=np.float64) for a in values]
    if (h.ndim != 2 or r.ndim != 2 or not len(r) or r.shape[1] != h.shape[1]
            or not np.isfinite(r).all() or not np.isfinite(penalty) or penalty < 0):
        raise ValueError("finite reference features and nonnegative penalty required")
    metric = np.eye(h.shape[1]) + penalty * (r.T @ r) / len(r)
    if not np.isfinite(metric).all():
        raise ValueError("metric overflow")
    lower = np.linalg.cholesky(metric)
    whitened_h = solve_triangular(lower, h.T, lower=True).T
    whitened_p = solve_triangular(lower, p.T, lower=True).T
    problem = make_problem(whitened_h, z, targets, writable, whitened_p, margin=margin)
    metric_seconds = time.monotonic() - started
    white_update, solver = solve_margin(problem)
    diagnostics = {"schema": "pft.covariance-margin.v1", "accepted": False,
                   "penalty": float(penalty), "reference_rows": len(r),
                   "reference_kl_bound_scope": "ideal_fixed_head_proposal_without_F32_installation_or_forward_rounding",
                   "metric_condition": float(np.linalg.cond(metric)),
                   "metric_and_problem_seconds": metric_seconds, "solver": solver}
    if white_update is None or not solver["accepted"]:
        diagnostics["wall_seconds"] = time.monotonic() - started
        return None, diagnostics
    update = solve_triangular(lower.T, white_update, lower=False)
    actual = z.copy()
    actual[:, writable] += h @ update
    margins = []
    for row, target in zip(actual, targets):
        rivals = np.delete(row, int(target))
        margins.append(float(row[int(target)] - rivals.max()))
    preservation = float(np.max(np.abs(p @ update), initial=0.0))
    euclidean = float(0.5 * np.sum(update * update))
    reference_mse = float(np.sum((r @ update) ** 2) / len(r))
    energy = float(0.5 * np.sum(update * (metric @ update)))
    identity_error = abs(energy - euclidean - 0.5 * penalty * reference_mse)
    whitened_error = abs(energy - solver["energy"])
    finite = all(np.isfinite(v) for v in [preservation, euclidean, reference_mse,
                                         energy, identity_error, whitened_error, *margins])
    accepted = (finite and min(margins) >= margin - 1e-7 and preservation <= 1e-8
                and identity_error <= 1e-9 * max(1.0, energy)
                and whitened_error <= 1e-8 * max(1.0, energy))
    diagnostics.update(accepted=bool(accepted), energy=energy, euclidean_energy=euclidean,
                       reference_logit_mse=reference_mse,
                       reference_forward_kl_upper_bound=reference_mse / 4.0,
                       objective_identity_error=identity_error,
                       whitened_energy_error=whitened_error,
                       original_minimum_margin=min(margins), original_margins=margins,
                       original_protection_max=preservation,
                       wall_seconds=time.monotonic() - started)
    return (update if accepted else None), diagnostics
