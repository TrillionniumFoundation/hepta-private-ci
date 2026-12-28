"""Reference field-space SPD control solve; not a native HIA implementation.

Minimize a*||u||^2/2 + q.T@D@u + (D@u).T@P@(D@u)/2.
Each owner holds columns D_i. Only r-by-r Grams are summed. A final check
uses the original, untruncated action equation for every right-hand side.
Floating-point residual bounds are diagnostics, not interval enclosures.
"""

import math

import numpy as np


class NumericalRejection(ValueError):
    def __init__(self, message, diagnostics=None):
        super().__init__(message)
        self.diagnostics = diagnostics or {}


def _array(value, name, ndim):
    out = np.asarray(value, dtype=np.float64)
    if out.ndim != ndim or not np.isfinite(out).all():
        raise NumericalRejection(f"{name}: expected finite {ndim}-D array")
    return out


def _symmetric(value, name):
    out = _array(value, name, 2)
    if out.shape[0] == 0 or out.shape[0] != out.shape[1]:
        raise NumericalRejection(f"{name}: expected nonempty square matrix")
    err = float(np.linalg.norm(out - out.T, ord=2))
    tol = 64 * len(out) * np.finfo(float).eps * max(1.0, np.linalg.norm(out, 2))
    if not math.isfinite(err) or not math.isfinite(tol) or err > tol:
        raise NumericalRejection(f"{name}: asymmetric matrix")
    return (out + out.T) * 0.5, err, float(tol)


def _column_norm(value):
    scale = np.max(np.abs(value), axis=0)
    scaled = np.divide(value, scale, out=np.zeros_like(value), where=scale > 0)
    return scale * np.linalg.norm(scaled, axis=0)


def field_actions(blocks, curvature, rhs, effort, relative_tolerance=1e-9,
                  rank_relative_tolerance=None, relative_action_tolerance=1e-7):
    """Return local actions and diagnostics for all columns of rhs.

    The exact formula uses every nonzero singular direction of D. Gram
    truncation is accepted only when the original action residual passes.
    An owner/transport protocol is deliberately outside this numeric API.
    """
    p, symmetry_error, psd_tol = _symmetric(curvature, "curvature")
    q = _array(rhs, "rhs", 2)
    r = len(p)
    ds = [_array(d, "block", 2) for d in blocks]
    a = float(effort)
    if not ds or q.shape[0] != r or q.shape[1] == 0:
        raise NumericalRejection("empty blocks or incompatible rhs")
    if any(d.shape[0] != r or d.shape[1] == 0 for d in ds):
        raise NumericalRejection("incompatible or empty owner block")
    if not math.isfinite(a) or a <= 0:
        raise NumericalRejection("effort must be positive and finite")
    if not math.isfinite(relative_tolerance) or not 0 < relative_tolerance < 1:
        raise NumericalRejection("relative_tolerance must be in (0, 1)")
    if not math.isfinite(relative_action_tolerance) or not 0 < relative_action_tolerance < 1:
        raise NumericalRejection("relative_action_tolerance must be in (0, 1)")
    rcond = 64 * r * np.finfo(float).eps if rank_relative_tolerance is None else float(rank_relative_tolerance)
    if not math.isfinite(rcond) or not 0 <= rcond < 1:
        raise NumericalRejection("rank_relative_tolerance must be in [0, 1)")
    pmin = float(np.linalg.eigvalsh(p)[0])
    if pmin < -psd_tol:
        raise NumericalRejection("curvature is not positive semidefinite")
    grams = [d @ d.T for d in ds]
    gram = np.array([[math.fsum(g[i, j] for g in grams)
                      for j in range(r)] for i in range(r)])
    if not np.isfinite(gram).all():
        raise NumericalRejection("nonfinite Gram")
    eigen, basis = np.linalg.eigh((gram + gram.T) * 0.5)
    spectral_max = float(max(0.0, eigen[-1]))
    if eigen[0] < -64 * r * np.finfo(float).eps * max(1.0, spectral_max):
        raise NumericalRejection("Gram is numerically indefinite")
    keep = eigen > rcond * spectral_max
    rank = int(np.count_nonzero(keep))
    if rank:
        root = basis[:, keep] * np.sqrt(eigen[keep])
        inverse_root = basis[:, keep] / np.sqrt(eigen[keep])
        small = a * np.eye(rank) + root.T @ p @ root
        small = (small + small.T) * 0.5
        try:
            lower = np.linalg.cholesky(small)
            solution = np.linalg.solve(lower.T, np.linalg.solve(lower, root.T @ q))
        except np.linalg.LinAlgError as exc:
            raise NumericalRejection("reduced SPD factorization failed") from exc
        dual = inverse_root @ solution
        condition = float(np.linalg.cond(small))
    else:
        dual = np.zeros_like(q)
        condition = 1.0
    actions = [-d.T @ dual for d in ds]
    shift = sum((d @ u for d, u in zip(ds, actions)), np.zeros_like(q))
    residuals = [a * u + d.T @ (q + p @ shift) for d, u in zip(ds, actions)]
    initial = np.vstack([d.T @ q for d in ds])
    residual = np.vstack(residuals)
    initial_norm = _column_norm(initial)
    residual_norm = _column_norm(residual)
    relative = np.divide(residual_norm, initial_norm,
                         out=np.full_like(residual_norm, np.inf), where=initial_norm > 0)
    relative[(initial_norm == 0) & (residual_norm == 0)] = 0
    curvature_floor = a + min(0.0, pmin) * spectral_max
    action_norm = _column_norm(np.vstack(actions))
    error_bound = residual_norm / curvature_floor if curvature_floor > 0 else np.full_like(residual_norm, np.inf)
    relative_error = np.divide(error_bound, action_norm, out=np.full_like(error_bound, np.inf), where=action_norm > 0)
    relative_error[(error_bound == 0) & (action_norm == 0)] = 0
    finite = all(np.isfinite(x).all() for x in actions + [residual, initial, initial_norm, residual_norm, action_norm])
    accepted = bool(finite and curvature_floor > 0 and np.all(relative <= relative_tolerance)
                    and np.all(relative_error <= relative_action_tolerance))
    safe_list = lambda values: [float(x) if np.isfinite(x) else None for x in values]
    info = {
        "field_dimension": r, "action_dimension": sum(d.shape[1] for d in ds),
        "owners": len(ds), "retained_rank": rank, "gram_eigenvalues": eigen.tolist(),
        "rank_relative_tolerance": rcond, "curvature_min_eigenvalue": pmin,
        "curvature_symmetry_adjustment_norm": symmetry_error,
        "reduced_condition_number": condition,
        "initial_gradient_norm_per_rhs": safe_list(initial_norm),
        "gradient_norm_per_rhs": safe_list(residual_norm),
        "relative_gradient_per_rhs": safe_list(relative),
        "relative_tolerance": relative_tolerance,
        "numerical_curvature_floor": float(curvature_floor),
        "action_error_bound_per_rhs": safe_list(error_bound),
        "relative_action_error_bound_per_rhs": safe_list(relative_error),
        "relative_action_tolerance": relative_action_tolerance,
        "objective_gap_bound_per_rhs": safe_list(residual_norm ** 2 / (2 * curvature_floor)) if curvature_floor > 0 else None,
        "floating_point_diagnostic_only": True, "native_hia": False,
        "accepted": accepted,
    }
    if not accepted:
        raise NumericalRejection("original action residual rejected candidate", info)
    return actions, info


def riccati_design(transitions, blocks_by_step, noise_covariances, step,
                   effort_weight, target, drifts=None):
    """Finite-horizon quadratic field feedback, retaining affine/noise terms.

    Running cost is h*(||y-target||^2 + lambda*||u||^2)/2;
    terminal cost is ||y-target||^2/2. Dynamics: F*y + c + D*u + noise.
    This function never constructs an action_dimension-square Hessian.
    """
    fs = _array(transitions, "transitions", 3)
    qs = _array(noise_covariances, "noise_covariances", 3)
    t = _array(target, "target", 1)
    n, r, r2 = fs.shape
    if n == 0 or r != r2 or t.shape != (r,) or qs.shape != fs.shape or len(blocks_by_step) != n:
        raise NumericalRejection("incompatible Riccati shapes")
    h, lam = float(step), float(effort_weight)
    if not math.isfinite(h) or not math.isfinite(lam) or h <= 0 or lam <= 0:
        raise NumericalRejection("step and effort_weight must be positive and finite")
    cs = np.zeros((n, r)) if drifts is None else _array(drifts, "drifts", 2)
    if cs.shape != (n, r):
        raise NumericalRejection("incompatible drift shape")
    p = np.zeros((n + 1, r, r)); ell = np.zeros((n + 1, r)); constant = np.zeros(n + 1)
    p[n] = np.eye(r); ell[n] = -t; constant[n] = float(t @ t / 2)
    if not math.isfinite(constant[n]):
        raise NumericalRejection("nonfinite terminal value")
    gains, offsets, diagnostics = [None] * n, [None] * n, [None] * n
    for k in reversed(range(n)):
        covariance, _, tolerance = _symmetric(qs[k], "noise covariance")
        if np.linalg.eigvalsh(covariance)[0] < -tolerance:
            raise NumericalRejection("noise covariance is not positive semidefinite")
        f, c, pn, ln = fs[k], cs[k], p[k + 1], ell[k + 1]
        b = pn @ c + ln
        q = np.column_stack((pn @ f, b))
        parts, diagnostics[k] = field_actions(blocks_by_step[k], pn, q, h * lam)
        full = np.vstack(parts)
        gains[k], offsets[k] = -full[:, :r], full[:, r]
        d = np.hstack(blocks_by_step[k])
        closed = f - d @ gains[k]
        intercept = c + d @ offsets[k]
        pk = h * np.eye(r) + closed.T @ pn @ closed + h * lam * gains[k].T @ gains[k]
        p[k] = (pk + pk.T) / 2
        ell[k] = (-h * t + closed.T @ (pn @ intercept + ln)
                  - h * lam * gains[k].T @ offsets[k])
        constant[k] = (constant[k + 1] + h * float(t @ t) / 2
                       + float(intercept @ pn @ intercept) / 2 + float(ln @ intercept)
                       + float(np.trace(pn @ covariance)) / 2
                       + h * lam * float(offsets[k] @ offsets[k]) / 2)
        if not all(np.isfinite(value).all() for value in
                   [p[k], ell[k], constant[k], gains[k], offsets[k]]):
            raise NumericalRejection(f"nonfinite backward value at step {k}")
    return {"P": p, "ell": ell, "constant": constant,
            "K": np.array(gains), "v": np.array(offsets), "diagnostics": diagnostics}
