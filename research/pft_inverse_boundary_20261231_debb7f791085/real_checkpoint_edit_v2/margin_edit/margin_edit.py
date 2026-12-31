"""Protected minimum-norm edits for a frozen shared scalar choice scorer.

Consumes real per-choice hidden vectors and observed labels. This numerical
candidate generator does not load an encoder or authorize deployment.
"""

from dataclasses import dataclass
import math

import numpy as np
from scipy.optimize import linprog, minimize, nnls


@dataclass(frozen=True)
class NumericalPolicy:
    rank_relative: float = 1e-12
    protection_absolute: float = 1e-7
    constraint_absolute: float = 1e-7
    stationarity_absolute: float = 1e-7
    gap_absolute: float = 1e-7
    optimizer_ftol: float = 1e-12
    maximum_iterations: int = 2000


def _finite_array(value, ndim, name):
    value = np.asarray(value, dtype=np.float64)
    if value.ndim != ndim or not np.isfinite(value).all():
        raise ValueError(name + " must have the required dimension and finite values")
    return value


def choice_constraints(features, labels, parent_weight, margin):
    """Build D,b such that D @ delta >= b guarantees positive label margins.

    Features have shape (samples, choices, width). Frozen shared bias cancels.
    All choices must be legal under this contract.
    """
    h = _finite_array(features, 3, "features")
    w = _finite_array(parent_weight, 1, "parent_weight")
    y = np.asarray(labels)
    n, classes, width = h.shape
    if n == 0 or classes < 2 or width != w.size:
        raise ValueError("empty or incompatible choice features")
    if y.shape != (n,) or y.dtype.kind not in "iu" or np.any(y < 0) or np.any(y >= classes):
        raise ValueError("labels must be in-range integer class indices")
    if not np.isfinite(margin) or margin <= 0:
        raise ValueError("a positive finite decision margin is required")
    rows, pairs = [], []
    for i in range(n):
        for j in range(classes):
            if j != y[i]:
                rows.append(h[i, y[i]] - h[i, j])
                pairs.append((i, int(y[i]), j))
    d = np.asarray(rows)
    return d, np.full(len(rows), float(margin)) - d @ w, pairs


def verify_candidate(delta, differences, residual_bounds, protection, norm_cap, policy):
    """Check original arrays independently of the projected solve residual."""
    delta = _finite_array(delta, 1, "delta")
    d = _finite_array(differences, 2, "differences")
    b = _finite_array(residual_bounds, 1, "residual_bounds")
    k = _finite_array(protection, 2, "protection")
    if d.shape != (b.size, delta.size) or k.shape[0] != delta.size:
        raise ValueError("verification dimensions do not agree")
    if not np.isfinite(norm_cap) or norm_cap < 0:
        raise ValueError("finite nonnegative norm_cap is required")
    with np.errstate(over="ignore", invalid="ignore", under="ignore"):
        slack, leak = d @ delta - b, delta @ k
    norm = math.hypot(*delta)
    finite = np.isfinite(slack).all() and np.isfinite(leak).all() and math.isfinite(norm)
    if not finite:
        return {"constraint_violation": None, "protection_residual_max_abs": None,
                "minimum_margin_slack": None, "delta_l2": norm if math.isfinite(norm) else None,
                "norm_cap": float(norm_cap), "within_norm_cap": False,
                "arithmetic_finite": False, "accepted_numeric_constraints": False}
    violation = float(max(0, -np.min(slack))) if slack.size else 0.0
    leak_max = float(np.max(np.abs(leak))) if leak.size else 0.0
    return {
        "constraint_violation": violation,
        "protection_residual_max_abs": leak_max,
        "minimum_margin_slack": float(np.min(slack)) if slack.size else None,
        "delta_l2": norm, "norm_cap": float(norm_cap),
        "within_norm_cap": norm <= norm_cap,
        "arithmetic_finite": True,
        "accepted_numeric_constraints": bool(
            violation <= policy.constraint_absolute
            and leak_max <= policy.protection_absolute and norm <= norm_cap),
    }


def solve_minimum_norm(differences, residual_bounds, protection, norm_cap,
                       policy=NumericalPolicy()):
    """Solve min ||delta||^2/2 subject to D delta >= b and K.T delta=0.

    Rank truncation is recorded, and the final cap/check uses original arrays.
    Rejection is not a proof that the original exact problem is infeasible.
    """
    d = _finite_array(differences, 2, "differences")
    b = _finite_array(residual_bounds, 1, "residual_bounds")
    k = _finite_array(protection, 2, "protection")
    count, width = d.shape
    if count == 0 or width == 0 or b.shape != (count,) or k.shape[0] != width:
        raise ValueError("nonempty compatible D,b,K are required")
    if not np.isfinite(norm_cap) or norm_cap < 0:
        raise ValueError("finite nonnegative norm_cap is required")
    if any(not np.isfinite(v) or v <= 0 for v in (
        policy.rank_relative, policy.protection_absolute, policy.constraint_absolute,
        policy.stationarity_absolute, policy.gap_absolute, policy.optimizer_ftol,
    )) or type(policy.maximum_iterations) is not int or policy.maximum_iterations < 1:
        raise ValueError("invalid numerical policy")
    if k.shape[1]:
        u, singular_k, _ = np.linalg.svd(k, full_matrices=True)
        threshold_k = policy.rank_relative * (singular_k[0] if singular_k.size else 0.0)
        rank_k = int(np.sum(singular_k > threshold_k))
        q = u[:, rank_k:]
    else:
        singular_k, threshold_k, rank_k, q = np.array([]), 0.0, 0, np.eye(width)
    projected = d @ q
    if projected.shape[1]:
        _, singular_d, vh = np.linalg.svd(projected, full_matrices=False)
        threshold_d = policy.rank_relative * (singular_d[0] if singular_d.size else 0.0)
        rank_d = int(np.sum(singular_d > threshold_d))
        basis = q @ vh[:rank_d].T
    else:
        singular_d, threshold_d, rank_d = np.array([]), 0.0, 0
        basis = np.empty((width, 0))
    c = d @ basis
    audit = {
        "schema": "pft.protected-choice-margin-proposal.v1",
        "protection_rank": rank_k, "protection_rank_threshold": float(threshold_k),
        "protection_singular_values": singular_k.tolist(),
        "projected_constraint_rank": rank_d,
        "constraint_rank_threshold": float(threshold_d),
        "constraint_singular_values": singular_d.tolist(),
        "basis_protection_residual_fro": float(np.linalg.norm(basis.T @ k)),
        "constraint_projection_residual_fro": float(np.linalg.norm(projected - c @ (q.T @ basis).T)),
        "basis_orthogonality_residual_fro": float(np.linalg.norm(basis.T @ basis - np.eye(rank_d))),
        "dual_scope": "declared numerical reduced basis; not an exact full-space optimality proof",
        "method": "linear feasibility then SLSQP with analytic quadratic and linear Jacobians",
        "network_backpropagation": False, "floating_point_proof": False,
        "runtime_forward_verified": False,
    }
    zero = np.zeros(width)
    zero_check = verify_candidate(zero, d, b, k, norm_cap, policy)
    if np.all(b <= 0):
        return {**audit, "status": "ALREADY_SATISFIED", "delta": zero,
                "verification": zero_check, "dual_gap": 0.0, "dual": np.zeros(count)}
    if rank_d == 0:
        return {**audit, "status": "NO_DIRECTION_IN_DECLARED_NUMERICAL_SUBSPACE",
                "delta": None, "verification": zero_check}
    phase = linprog(np.zeros(rank_d), A_ub=-c, b_ub=-b,
                    bounds=[(None, None)] * rank_d, method="highs")
    audit["phase_one"] = {"status": int(phase.status), "message": str(phase.message)}
    if not phase.success:
        return {**audit, "status": "NO_NUMERICALLY_FEASIBLE_START", "delta": None}
    result = minimize(lambda z: float(z @ z / 2), phase.x, jac=lambda z: z,
                      method="SLSQP", constraints={"type": "ineq",
                      "fun": lambda z: c @ z - b, "jac": lambda z: c},
                      options={"ftol": policy.optimizer_ftol,
                      "maxiter": policy.maximum_iterations})
    z = np.asarray(result.x)
    delta = basis @ z
    verification = verify_candidate(delta, d, b, k, norm_cap, policy)
    active = np.flatnonzero(c @ z - b <= policy.constraint_absolute)
    dual = np.zeros(count)
    dual_error = None
    if active.size:
        try:
            dual[active], _ = nnls(c[active].T, z, maxiter=policy.maximum_iterations)
        except RuntimeError as error:
            dual_error = str(error)
    stationarity = float(np.linalg.norm(z - c.T @ dual))
    primal = float(z @ z / 2)
    dual_value = float(b @ dual - np.dot(c.T @ dual, c.T @ dual) / 2)
    gap = primal - dual_value
    complementarity = float(np.max(np.abs(dual * (c @ z - b))))
    checked = (result.success and verification["accepted_numeric_constraints"]
               and stationarity <= policy.stationarity_absolute
               and -policy.gap_absolute <= gap <= policy.gap_absolute
               and complementarity <= policy.gap_absolute and dual_error is None)
    return {**audit, "status": "NUMERICALLY_VERIFIED_CANDIDATE" if checked
            else "REJECTED_OR_UNRESOLVED", "delta": delta, "dual": dual,
            "verification": verification, "stationarity_residual": stationarity,
            "primal_objective": primal, "dual_objective": dual_value,
            "dual_gap": float(gap), "complementarity_residual": complementarity,
            "dual_recovery_error": dual_error, "optimizer_success": bool(result.success),
            "optimizer_message": str(result.message), "iterations": int(result.nit)}
