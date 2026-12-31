"""Affine representer reduction for a protected, physical-L2 soft equality loss.

The theorem is exact over real arithmetic. This implementation is FP64 and
reports numerical rank/projection residuals; it does not accept model edits.
"""
from dataclasses import dataclass
import hashlib
import json
import math
import numpy as np


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"),
                      ensure_ascii=True, allow_nan=False).encode("ascii")


def digest_object(value):
    return hashlib.sha256(canonical(value)).hexdigest()


def fp64(value, name, ndim):
    if type(value) is not np.ndarray or value.dtype != np.dtype("float64") or value.ndim != ndim:
        raise ValueError(name + ": explicit stored FP64 array required")
    if value.size > 768 * 768 or not np.isfinite(value).all():
        raise ValueError(name + ": nonfinite or oversized array")
    return value


def array_identity(value):
    fp64(value, "identity", value.ndim)
    raw = np.asarray(value, dtype="<f8", order="C")
    return hashlib.sha256(canonical({"shape": list(raw.shape), "dtype": "<f8"})
                          + b"\n" + raw.tobytes()).hexdigest()


@dataclass(frozen=True)
class ReducedProblem:
    basis: np.ndarray
    offset: np.ndarray
    prior_point: np.ndarray
    metric: np.ndarray
    observation: np.ndarray
    target: np.ndarray
    global_weights: np.ndarray
    regularizer: float
    provenance: dict


def problem_descriptor(problem):
    if type(problem) is not ReducedProblem:
        raise ValueError("Exact ReducedProblem type required")
    arrays = {name: getattr(problem, name) for name in
              ("basis", "offset", "prior_point", "metric", "observation", "target", "global_weights")}
    return {"schema": "pft.protected-physical-l2-reduced-f64.v1",
            "arrays": {name: array_identity(value) for name, value in arrays.items()},
            "regularizer": problem.regularizer, "provenance": problem.provenance}


def reduce_protected_l2(features, protection, target, global_weights, physical_prior,
                        regularizer, *, rank_atol, rank_rtol, coordinate_map=None):
    """Return delta = offset + B z, with full M=B.T B and a nonzero prior z0.

    No full 768-dimensional null basis is formed. A rank-zero problem returns
    empty coordinates and the projected prior as its direct physical solution.
    All rank decisions are numerical and remain subject to original checks.
    """
    h, k = fp64(features, "H", 2), fp64(protection, "K", 2)
    r, w = fp64(target, "target", 1), fp64(global_weights, "weights", 1)
    p = fp64(physical_prior, "physical prior", 1)
    d, n = h.shape
    if not (1 <= d <= 768 and 1 <= n <= 224 and k.shape[0] == d and k.shape[1] <= 112):
        raise ValueError("Outside the declared physical dimension profile")
    if r.shape != (n,) or w.shape != (n,) or p.shape != (d,) or np.any(w < 0):
        raise ValueError("Target, prior or global measure mismatch")
    if type(regularizer) is not float or not math.isfinite(regularizer) or regularizer <= 0:
        raise ValueError("A finite positive physical-L2 regularizer is required")
    if any(not math.isfinite(x) or x < 0 for x in (rank_atol, rank_rtol)):
        raise ValueError("Explicit finite nonnegative rank thresholds required")
    with np.errstate(over="ignore", invalid="ignore"):
        weight_sum = float(w.sum())
    if not math.isfinite(weight_sum):
        raise ValueError("Nonfinite global weight sum")
    if k.shape[1]:
        uk, sk, _ = np.linalg.svd(k, full_matrices=False)
        ktol = rank_atol + rank_rtol * float(sk[0])
        rk = int(np.count_nonzero(sk > ktol))
        qk = uk[:, :rk]
    else:
        sk, rk, ktol, qk = np.empty(0), 0, rank_atol, np.empty((d, 0))
    projected = h - qk @ (qk.T @ h)
    anchor = p - qk @ (qk.T @ p)
    u, singular, _ = np.linalg.svd(projected, full_matrices=False)
    htol = rank_atol + rank_rtol * float(singular[0])
    width = int(np.count_nonzero(singular > htol))
    u = u[:, :width]
    if coordinate_map is None:
        transform = np.eye(width, dtype=np.float64)
    else:
        transform = fp64(coordinate_map, "coordinate map", 2)
        if transform.shape != (width, width):
            raise ValueError("Coordinate map must cover every retained direction")
        ts = np.linalg.svd(transform, compute_uv=False)
        if width and ts[-1] <= rank_atol + rank_rtol * ts[0]:
            raise ValueError("Numerically singular coordinate map")
    b = u @ transform
    z0 = np.linalg.solve(transform, u.T @ anchor) if width else np.empty(0)
    offset = anchor - b @ z0
    metric = b.T @ b
    observation = h.T @ b
    shifted = r - h.T @ offset
    diagnostics = {
        "exact_real_arithmetic_claim": False,
        "original_shape": {"H": list(h.shape), "K": list(k.shape)},
        "numerical_protection_rank": rk, "numerical_reduced_width": width,
        "protection_rank_threshold": ktol, "feature_rank_threshold": htol,
        "largest_discarded_protection_singular": float(sk[rk]) if rk < len(sk) else 0.0,
        "largest_discarded_feature_singular": float(singular[width]) if width < len(singular) else 0.0,
        "projection_feature_residual_frobenius": float(np.linalg.norm(projected - u @ (u.T @ projected))),
        "basis_protection_max_abs": float(np.max(np.abs(k.T @ b), initial=0.0)),
        "offset_protection_max_abs": float(np.max(np.abs(k.T @ offset), initial=0.0)),
        "prior_outside_retained_feature_span_norm": float(np.linalg.norm(offset)),
        "orthogonal_projected_prior_error": float(np.linalg.norm(offset + b @ z0 - anchor)),
        "global_weight_sum": weight_sum, "direct_zero_rank_solution": width == 0,
        "physical_model_calls": 0, "deployment_accepted": False}
    provenance = {
        "source_arrays": {name: array_identity(value) for name, value in
                          {"features": h, "protection": k, "target": r,
                           "global_weights": w, "physical_prior": p}.items()},
        "rank_atol": rank_atol, "rank_rtol": rank_rtol,
        "coordinate_map": array_identity(transform),
        "objective": "half_weighted_equality_residual_plus_positive_physical_L2_prior",
        "numerical_rank": width, "numerical_protection_rank": rk}
    result = ReducedProblem(b, offset, z0, metric, observation, shifted, w.copy(),
                            regularizer, provenance)
    problem_descriptor(result)
    if not all(math.isfinite(v) for v in diagnostics.values() if type(v) is float):
        raise ValueError("Nonfinite reduction diagnostic")
    return result, diagnostics
