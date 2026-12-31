"""Research solver for a protected, full-row-rank joint margin QP.
Numerical convergence, actual stored margins, and protected drift are separate.
No exact floating or consumer qualification is inferred from a residual.
"""
from __future__ import annotations
from dataclasses import dataclass
import math
import time
import numpy as np

class JointMarginDomainError(ValueError):
    pass

@dataclass(frozen=True)
class JointMarginResult:
    weights: np.ndarray
    requested_delta: np.ndarray
    actual_delta: np.ndarray
    beta: np.ndarray
    active_queries: np.ndarray
    active_competitors: np.ndarray
    alpha: np.ndarray
    diagnostics: dict

def _finite_matrix(a, name):
    a = np.array(a, dtype=np.float64, order="C", copy=True)
    if a.ndim != 2 or not np.isfinite(a).all():
        raise JointMarginDomainError(name + " must be a finite matrix")
    return a

def solve_joint_margin_edit(parent, hidden, target_classes, margins=1.0,
                            protected_basis=None, *,
                            dual_tolerance=1e-10,
                            rank_relative_floor=1e-12, protection_tolerance=1e-10,
                            gram_condition_limit=1e14,
                            max_active=512, max_iterations=4096):
    """Minimize .5 ||Delta||_F^2 with all margins and Delta Q=0.

    Mathematical scope: orthonormal Q, full-row-rank H(I-QQ.T).
    Already met targets give NOOP before rank checks. Reported actual margins
    use literal >=, independently of the dual KKT tolerance. The caller may
    freeze a construction guard; no such guard is chosen by this solver.
    """
    start = time.perf_counter()
    W = _finite_matrix(parent, "parent")
    H = _finite_matrix(hidden, "hidden")
    q, d = W.shape
    n = H.shape[0]
    if q < 2 or d == 0 or n == 0 or H.shape[1] != d:
        raise JointMarginDomainError("incompatible nonempty dimensions")
    labels_in = np.asarray(target_classes)
    if labels_in.shape != (n,) or labels_in.dtype.kind not in "iu":
        raise JointMarginDomainError("target_classes must be an integer vector")
    y = labels_in.astype(np.int64)
    if np.any(y < 0) or np.any(y >= q):
        raise JointMarginDomainError("target class out of bounds")
    m = np.broadcast_to(np.asarray(margins, dtype=np.float64), (n,)).copy()
    if not np.isfinite(m).all() or np.any(m <= 0):
        raise JointMarginDomainError("margins must be finite and positive")
    if not (0 < dual_tolerance < 1 and 0 < rank_relative_floor < 1
            and math.isfinite(gram_condition_limit) and gram_condition_limit >= 1):
        raise JointMarginDomainError("invalid numerical domain limits")
    if not isinstance(max_active, int) or max_active < 1:
        raise JointMarginDomainError("max_active must be positive")
    if not isinstance(max_iterations, int) or max_iterations < 1:
        raise JointMarginDomainError("max_iterations must be positive")
    Q = np.zeros((d, 0), dtype=np.float64) if protected_basis is None else _finite_matrix(protected_basis, "Q")
    if Q.shape[0] != d or Q.shape[1] > d:
        raise JointMarginDomainError("Q shape mismatch")
    orth_error = float(np.max(np.abs(Q.T @ Q - np.eye(Q.shape[1])))) if Q.shape[1] else 0.0
    if orth_error > 1e-10:
        raise JointMarginDomainError("Q is not orthonormal within the declared numerical domain")
    if not math.isfinite(protection_tolerance) or protection_tolerance < 0:
        raise JointMarginDomainError("invalid protection tolerance")
    S0 = H @ W.T
    if not np.isfinite(S0).all():
        raise JointMarginDomainError("parent logits overflow")
    target0 = S0[np.arange(n), y]
    competitors0 = S0.copy()
    competitors0[np.arange(n), y] = -np.inf
    old_margin = target0 - np.max(competitors0, axis=1)
    if not np.isfinite(old_margin).all():
        raise JointMarginDomainError("parent margin overflow")
    U = np.linalg.qr(Q, mode="complete")[0][:, Q.shape[1]:] if Q.shape[1] else None
    Z = H @ U if U is not None else H.copy()
    beta = np.zeros((n, q))
    aq = np.empty(0, dtype=np.int64)
    aj = np.empty(0, dtype=np.int64)
    alpha = np.empty(0, dtype=np.float64)
    g = m[:, None] + (S0 - target0[:, None])
    g[np.arange(n), y] = 0.0
    inner_solves = 0
    max_gram_cond = 0.0
    iterations = 0
    rank = 0
    rank_tol = 0.0
    numerical_status = "NOOP" if np.all(old_margin >= m) else "UNSOLVED"
    if numerical_status != "NOOP":
        if Z.shape[1] < n or not np.isfinite(Z).all():
            raise JointMarginDomainError("protected complement fails frozen full-row-rank domain")
        singular = np.linalg.svd(Z, compute_uv=False)
        rank_tol = max(max(Z.shape) * np.finfo(float).eps * float(singular[0]),
                       rank_relative_floor * max(float(np.linalg.norm(H)), np.finfo(float).tiny))
        rank = int(np.sum(singular > rank_tol))
        if rank != n:
            raise JointMarginDomainError("projected query rows fail the frozen full-row-rank resolution gate")
        K = Z @ Z.T
        if not np.isfinite(K).all():
            raise JointMarginDomainError("query Gram overflow")
        active = []
        for outer in range(max_iterations + 1):
            beta.fill(0)
            if len(alpha):
                np.add.at(beta, (aq, y[aq]), alpha)
                np.add.at(beta, (aq, aj), -alpha)
            change = K @ beta
            grad = g - (change[np.arange(n), y, None] - change)
            grad[np.arange(n), y] = -np.inf
            worst_flat = int(np.argmax(grad))
            worst = float(grad.flat[worst_flat])
            if not math.isfinite(worst):
                raise JointMarginDomainError("dual gradient is not finite")
            if worst <= dual_tolerance:
                numerical_status = "CONVERGED"
                iterations = outer
                break
            if outer == max_iterations:
                raise JointMarginDomainError("declared active-set iteration budget exhausted")
            t, j = np.unravel_index(worst_flat, grad.shape)
            t, j = int(t), int(j)
            if (t, j) in active:
                raise JointMarginDomainError("active constraint stationarity exceeds the declared tolerance")
            if len(active) >= max_active:
                raise JointMarginDomainError("declared active-set memory budget exhausted")
            active.append((t, j))
            alpha = np.append(alpha, 0.0)
            while True:
                inner_solves += 1
                if inner_solves > 4 * max_iterations:
                    raise JointMarginDomainError("declared inner-solve budget exhausted")
                aq = np.array([a[0] for a in active], dtype=np.int64)
                aj = np.array([a[1] for a in active], dtype=np.int64)
                ty = y[aq]
                class_gram = ((ty[:, None] == ty).astype(float)
                              - (ty[:, None] == aj).astype(float)
                              - (aj[:, None] == ty).astype(float)
                              + (aj[:, None] == aj).astype(float))
                D = K[aq[:, None], aq] * class_gram
                cond = float(np.linalg.cond(D))
                max_gram_cond = max(max_gram_cond, cond)
                if not math.isfinite(cond) or cond > gram_condition_limit:
                    raise JointMarginDomainError("working Gram exceeds the frozen numerical condition domain")
                gp = g[aq, aj]
                try:
                    L = np.linalg.cholesky(D)
                    z = np.linalg.solve(L.T, np.linalg.solve(L, gp))
                except np.linalg.LinAlgError as ex:
                    raise JointMarginDomainError("working Gram factorization failed") from ex
                residual = float(np.max(np.abs(D @ z - gp)))
                arithmetic_tol = max(dual_tolerance * .1, 64*np.finfo(float).eps*max(
                    1., float(np.linalg.norm(D, np.inf)*np.linalg.norm(z, np.inf)), float(np.linalg.norm(gp, np.inf))))
                if not np.isfinite(z).all() or residual > arithmetic_tol:
                    raise JointMarginDomainError("working solve residual outside declared arithmetic domain")
                if np.all(z > 0):
                    alpha = z
                    break
                bad = z <= 0
                denom = alpha - z
                immediate = bad & (alpha == 0) & (z == 0)
                if np.any(immediate):
                    remove = immediate
                else:
                    eligible = bad & (denom > 0)
                    if not np.any(eligible):
                        raise JointMarginDomainError("nonnegative line search has no valid blocking index")
                    ratios = np.where(eligible, alpha / np.where(denom > 0, denom, 1.0), np.inf)
                    blocking = int(np.argmin(ratios))
                    theta = float(ratios[blocking])
                    if not (0 <= theta <= 1):
                        raise JointMarginDomainError("invalid nonnegative line-search step")
                    alpha = alpha + theta * (z - alpha)
                    alpha[blocking] = 0.0
                    negative = alpha < 0
                    if np.any(alpha[negative] < -64*np.finfo(float).eps*max(1., float(np.max(np.abs(alpha))))):
                        raise JointMarginDomainError("negative multiplier beyond roundoff domain")
                    alpha[negative] = 0.0
                    remove = alpha == 0
                active = [a for idx, a in enumerate(active) if not remove[idx]]
                alpha = alpha[~remove]
                if not active:
                    raise JointMarginDomainError("working set vanished during a strict improving step")
        else:
            raise JointMarginDomainError("iteration loop did not terminate")
    requested = (beta.T @ Z) @ U.T if U is not None else beta.T @ Z
    updated = W + requested
    actual = updated - W
    if not np.isfinite(updated).all() or not np.isfinite(actual).all():
        raise JointMarginDomainError("stored update overflow")
    S1 = H @ updated.T
    if not np.isfinite(S1).all():
        raise JointMarginDomainError("updated logits overflow")
    competition = S1.copy()
    competition[np.arange(n), y] = -np.inf
    actual_margin = S1[np.arange(n), y] - np.max(competition, axis=1)
    if not np.isfinite(actual_margin).all():
        raise JointMarginDomainError("updated margins overflow")
    energy = .5*float(np.sum(actual*actual))
    request_energy = .5*float(np.sum(requested*requested))
    dual = float(np.dot(alpha, g[aq, aj])) - request_energy if len(alpha) else 0.0
    drift = float(np.max(np.abs(actual @ Q))) if Q.shape[1] else 0.0
    reconstructed = H @ actual.T
    actual_violation = g - (reconstructed[np.arange(n), y, None] - reconstructed)
    actual_violation[np.arange(n), y] = -np.inf
    max_violation = float(np.max(actual_violation))
    if not all(math.isfinite(z) for z in [energy, request_energy, dual, drift, max_violation]):
        raise JointMarginDomainError("result diagnostic overflow")
    diagnostics = {
        "numerical_status": numerical_status, "query_rows": n, "classes": q, "features": d,
        "projected_query_rank": rank, "rank_tolerance": rank_tol,
        "active_constraints": len(alpha), "outer_iterations": iterations, "inner_solves": inner_solves,
        "max_working_gram_condition": max_gram_cond, "Q_orthogonality_error": orth_error,
        "dual_tolerance": dual_tolerance, "actual_margins": actual_margin.tolist(),
        "requested_margins": m.tolist(), "actual_requested_margins_pass": bool(np.all(actual_margin >= m)),
        "actual_max_constraint_violation": max_violation, "actual_protected_drift": drift,
        "protection_tolerance": protection_tolerance,
        "protected_complement_dimension": U.shape[1] if U is not None else d,
        "actual_protected_space_pass": drift <= protection_tolerance,
        "actual_storage_gates_pass": bool(np.all(actual_margin >= m) and drift <= protection_tolerance),
        "requested_energy": request_energy, "actual_energy": energy,
        "dual_value_float": dual, "primal_dual_gap_float": energy-dual,
        "stored_delta_difference_norm": float(np.linalg.norm(actual-requested)),
        "actual_delta_norm_squared": 2*energy,
        "wall_seconds": time.perf_counter()-start,
        "strict_floating_error_bound_claimed": False, "model_calls": 0,
        "scope": "Research F64 full-row-rank protected joint-margin QP; consumer and stored F32 evaluation required separately."
    }
    return JointMarginResult(updated, requested, actual, beta, aq, aj, alpha, diagnostics)
