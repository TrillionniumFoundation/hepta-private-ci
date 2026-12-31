"""FP64 protected reduction with retained-basis reprojection and thin QR.

Original SVD rank selection and physical-L2 objective are unchanged.
This implementation reports numerical residuals and does not accept edits.
Reconstructed after executor reset; no earlier unexecuted file is claimed
byte-identical. The actual fixed-feature execution is a new bounded run.
"""
import math
import numpy as np
from protected_reduction import ReducedProblem, fp64, array_identity, problem_descriptor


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
    # PH subtraction can leave protection components in tiny retained SVD
    # directions. Remove those components without changing the retained q.
    raw_k_overlap = float(np.max(np.abs(k.T @ u), initial=0.0))
    raw_qk_overlap = float(np.max(np.abs(qk.T @ u), initial=0.0))
    pass_records = []
    for pass_index in range(2):
        u = u - qk @ (qk.T @ u)
        pass_records.append({
            "pass": pass_index + 1,
            "K_overlap_max_abs": float(np.max(np.abs(k.T @ u), initial=0.0)),
            "QK_overlap_max_abs": float(np.max(np.abs(qk.T @ u), initial=0.0))})
    if width:
        u, qr_r = np.linalg.qr(u, mode="reduced")
        qr_singular = np.linalg.svd(qr_r, compute_uv=False)
        qr_threshold = rank_atol + rank_rtol * float(qr_singular[0])
        if (u.shape != (d, width) or not np.isfinite(u).all()
                or not np.isfinite(qr_singular).all()
                or float(qr_singular[-1]) <= qr_threshold):
            raise ValueError("Reprojection loses a retained direction; q is not reduced or reselected")
        qr_smallest, qr_largest = float(qr_singular[-1]), float(qr_singular[0])
    else:
        qr_smallest, qr_largest, qr_threshold = 0.0, 0.0, rank_atol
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
        "implementation": "two-complement-reprojections-then-thin-QR.v2",
        "reprojection_passes": 2,
        "original_protection_rank_and_reduced_width_preserved": True,
        "raw_retained_basis_K_overlap_max_abs": raw_k_overlap,
        "raw_retained_basis_QK_overlap_max_abs": raw_qk_overlap,
        "reprojection_pass_records": pass_records,
        "QR_R_smallest_singular": qr_smallest,
        "QR_R_largest_singular": qr_largest,
        "QR_R_rank_guard_threshold": qr_threshold,
        "orthonormal_basis_QK_overlap_max_abs": float(np.max(np.abs(qk.T @ u), initial=0.0)),
        "orthonormal_basis_orthogonality_max_abs": float(np.max(np.abs(u.T @ u - np.eye(width)), initial=0.0)),
        "basis_QK_overlap_max_abs": float(np.max(np.abs(qk.T @ b), initial=0.0)),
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
