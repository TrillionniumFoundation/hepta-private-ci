"""Fixed-feature scorer-row editing. No model loading or production writes.

All candidate acceptance is provisional until independent_checks verifies the
serialized factors and the actual admitted model supplies full-forward evidence.
"""

from dataclasses import dataclass
import hashlib
import json
import math

import numpy as np


@dataclass(frozen=True)
class Policy:
    rank_atol: float
    rank_rtol: float
    protection_atol: float
    write_atol: float
    update_norm_max: float

    def __post_init__(self):
        if any(not np.isfinite(v) or v < 0 for v in vars(self).values()):
            raise ValueError("Policy values must be finite and nonnegative")


def matrix(value, name):
    if np.iscomplexobj(value):
        raise ValueError(f"{name} must be real")
    result = np.asarray(value, dtype=np.float64)
    if result.ndim != 2 or not np.isfinite(result).all():
        raise ValueError(f"{name} must be a finite matrix")
    return result


def maximum_absolute(value):
    return float(np.max(np.abs(value), initial=0.0))


def array_id(value):
    a = np.asarray(value, dtype="<f8", order="C")
    header = json.dumps(list(a.shape), separators=(",", ":")).encode()
    return hashlib.sha256(header + b"\n" + a.tobytes()).hexdigest()


def protection_basis(protection, policy):
    """Numerical orthogonal complement; original K must still be checked."""
    k = matrix(protection, "protection")
    if k.shape[0] == 0:
        raise ValueError("The editable dimension must be positive")
    u, singular_values, _ = np.linalg.svd(k, full_matrices=True)
    threshold = max(policy.rank_atol, policy.rank_rtol * (singular_values[0] if singular_values.size else 0))
    rank = int(np.count_nonzero(singular_values > threshold))
    q = u[:, rank:]
    return q, {"rank_k": rank, "nullity_k": k.shape[0]-rank,
               "threshold_k": float(threshold), "singular_values_k": singular_values.tolist(),
               "discarded_k_spectral": float(singular_values[rank]) if rank < singular_values.size else 0.0,
               "original_basis_protection_max_abs": maximum_absolute(q.T @ k)}


def protected_solve(protection, features, residual, policy):
    """Truncated-SVD proposal with original-matrix checks, never inferred success."""
    k, h, r = matrix(protection, "protection"), matrix(features, "features"), matrix(residual, "residual")
    d, n = h.shape
    if d == 0 or k.shape[0] != d or r.shape != (1, n):
        raise ValueError("Expected K[d,p], H[d,n], R[1,n], d>0")
    q, report = protection_basis(k, policy)
    c = q.T @ h
    u, s, v = np.linalg.svd(c, full_matrices=False)
    threshold = max(policy.rank_atol, policy.rank_rtol * (s[0] if s.size else 0))
    rank = int(np.count_nonzero(s > threshold))
    z = ((r @ v[:rank].T) / s[:rank]) @ u[:, :rank].T if rank else np.zeros((1, q.shape[1]))
    delta = z @ q.T
    pe, we, norm = maximum_absolute(delta @ k), maximum_absolute(delta @ h-r), math.hypot(*delta.flat)
    tests = {"finite": bool(np.isfinite(delta).all()), "original_protection": pe <= policy.protection_atol,
             "original_write": we <= policy.write_atol, "update_norm": norm <= policy.update_norm_max}
    report.update({
        "accepted_float64_proposal": all(tests.values()), "checks": tests,
        "rank_projected_features": rank, "threshold_projected_features": float(threshold),
        "singular_values_projected_features": s.tolist(),
        "discarded_feature_spectral": float(s[rank]) if rank < s.size else 0.0,
        "retained_feature_condition": float(s[0]/s[rank-1]) if rank else None,
        "protection_max_abs": pe, "write_max_abs": we, "delta_frobenius": norm,
        "policy": vars(policy), "input_ids": {"K": array_id(k), "H": array_id(h), "R": array_id(r)},
        "scope": "fixed_features_float64_candidate_only",
    })
    return delta, report


def row_candidate(base, parent_a, parent_b, bias, protection, features, targets, policy):
    """Replace both factors with the complete parent adapter plus the increment."""
    base, pa, pb = matrix(base, "base"), matrix(parent_a, "parent_a"), matrix(parent_b, "parent_b")
    h, y = matrix(features, "features"), matrix(targets, "targets")
    bias = np.asarray(bias, dtype=np.float64)
    if base.shape != (1, h.shape[0]) or pa.shape != base.shape or pb.shape != (1, 1):
        raise ValueError("Only a single output row with rank-one A/B is supported")
    if bias.shape != (1,) or not np.isfinite(bias).all() or y.shape != (1, h.shape[1]):
        raise ValueError("Expected finite bias[1] and targets[1,n]")
    parent_adapter = pb @ pa
    parent_effective = base + parent_adapter
    residual = y - (parent_effective @ h + bias[:, None])
    delta, report = protected_solve(protection, h, residual, policy)
    with np.errstate(over="ignore", invalid="ignore"):
        new_a = (parent_adapter + delta).astype(np.float32)
    report.update({"factors_finite": bool(np.isfinite(new_a).all()),
                   "adapter_representation": "B_new=1; A_new=cast_f32(B_parent A_parent + delta)",
                   "parent_effective_row_frobenius": math.hypot(*parent_effective.flat),
                   "declared_update_norm_max": policy.update_norm_max, "deployment_accepted": False})
    return {"delta_f64": delta, "A_f32": new_a, "B_f32": np.ones((1, 1), dtype=np.float32), "report": report}


def local_statistics(basis, features, residual, weights, sample_ids, context, owner):
    """Unregularized globally weighted sample-shard statistics, diagonal weights."""
    b, h, r = matrix(basis, "basis"), matrix(features, "features"), matrix(residual, "residual")
    weights = np.asarray(weights, dtype=np.float64)
    n = h.shape[1]
    required = {"parent", "features", "targets", "protection", "basis"}
    if set(context) != required or not all(isinstance(v, str) and v for v in context.values()):
        raise ValueError("Context must bind exactly parent/features/targets/protection/basis")
    if context["basis"] != array_id(b) or not isinstance(owner, str) or not owner:
        raise ValueError("Basis identity or owner is invalid")
    if b.shape[0] != h.shape[0] or r.shape != (1, n) or weights.shape != (n,):
        raise ValueError("Mismatched observation dimensions")
    if not np.isfinite(weights).all() or (weights < 0).any():
        raise ValueError("Only finite nonnegative diagonal sample weights are supported")
    if len(sample_ids) != n or len(set(sample_ids)) != n or not all(isinstance(x, str) and x for x in sample_ids):
        raise ValueError("Sample identities must be nonempty and unique")
    a = h.T @ b
    s, g = a.T @ (weights[:, None] * a), a.T @ (weights * r[0])
    residual_square = float(np.dot(weights, r[0]**2))
    if not np.isfinite(s).all() or not np.isfinite(g).all() or not math.isfinite(residual_square):
        raise ValueError("Nonfinite local-statistics intermediate")
    with np.errstate(over="ignore", invalid="ignore"):
        weight_sum = float(weights.sum())
    if not math.isfinite(weight_sum):
        raise ValueError("Nonfinite global weight sum")
    return {"context": dict(context), "owner": owner, "sample_ids": list(sample_ids),
            "S": s, "g": g, "residual_square": residual_square,
            "weight_sum": weight_sum, "sample_count": n}


def merge_statistics(shards, basis, prior, regularization, rank_atol, rank_rtol):
    """Deterministic merge, prior once, effective-weight metric B.T @ B.

    The normal-equation solution is only a proposal. Original observations must
    be replayed independently before accepting any write or protection claim.
    """
    b = matrix(basis, "basis")
    prior = np.asarray(prior, dtype=np.float64)
    q = b.shape[1]
    if not shards or prior.shape != (q,) or not np.isfinite(prior).all():
        raise ValueError("Shards and a finite compatible prior are required")
    if any(not np.isfinite(x) or x < 0 for x in (regularization, rank_atol, rank_rtol)):
        raise ValueError("Regularization and rank thresholds must be finite and nonnegative")
    owners, samples = set(), set()
    context = shards[0]["context"]
    if context["basis"] != array_id(b):
        raise ValueError("Basis identity differs from the shared context")
    s, g = np.zeros((q, q)), np.zeros(q)
    correction_s, correction_g = s.copy(), g.copy()
    for shard in sorted(shards, key=lambda x: x["owner"]):
        if shard["context"] != context or shard["owner"] in owners:
            raise ValueError("Duplicate owner or inconsistent shared context")
        ids = shard["sample_ids"]
        if len(ids) != len(set(ids)) or len(ids) != shard["sample_count"] or samples.intersection(ids):
            raise ValueError("Duplicate or inconsistent sample identities")
        ss, gg = matrix(shard["S"], "S"), np.asarray(shard["g"], dtype=np.float64)
        if ss.shape != (q, q) or gg.shape != (q,) or not np.isfinite(gg).all():
            raise ValueError("Invalid statistics dimensions or finite values")
        if maximum_absolute(ss-ss.T) > 32*np.finfo(float).eps*max(1, q)*max(1.0, maximum_absolute(ss)):
            raise ValueError("Non-symmetric statistics")
        owners.add(shard["owner"])
        samples.update(ids)
        ys, yg = ss-correction_s, gg-correction_g
        ts, tg = s+ys, g+yg
        correction_s, correction_g = (ts-s)-ys, (tg-g)-yg
        s, g = ts, tg
    metric = b.T @ b
    s += regularization*metric
    g += regularization*(metric @ prior)
    s = (s+s.T)/2
    if not np.isfinite(s).all() or not np.isfinite(g).all():
        raise ValueError("Nonfinite merged-statistics intermediate")
    eigenvalues, eigenvectors = np.linalg.eigh(s)
    threshold = max(rank_atol, rank_rtol * maximum_absolute(eigenvalues))
    if eigenvalues.size and eigenvalues[0] < -threshold:
        raise ValueError("Statistics are not positive semidefinite at the declared threshold")
    keep = eigenvalues > threshold
    z = eigenvectors[:, keep] @ ((eigenvectors[:, keep].T @ g)/eigenvalues[keep])
    return z, {"normal_residual_max_abs": maximum_absolute(s @ z-g),
               "eigenvalues": eigenvalues.tolist(), "numerical_rank": int(keep.sum()),
               "threshold": float(threshold), "prior_count": 1, "metric": "basis.T @ basis",
               "owners": sorted(owners), "sample_count": len(samples), "context": dict(context),
               "original_observations_checked": False, "deployment_accepted": False}
