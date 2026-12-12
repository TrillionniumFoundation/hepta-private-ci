"""Reference-only closed-form edits for frozen Hepta neuron features.

This module does not claim to implement full ROME/EMMET/AlphaEdit. It implements
the linear-algebra subproblems with explicit feasibility checks. All input
columns are examples. Upstream feature changes invalidate retention claims.
"""
from dataclasses import dataclass
import hashlib
import json
import numpy as np


class InfeasibleEdit(ValueError):
    """An exact edit is inconsistent with its protected feature constraints."""


def _matrix(a, name):
    a = np.asarray(a, dtype=np.float64)
    if a.ndim != 2 or not np.isfinite(a).all():
        raise ValueError(f"{name} must be a finite matrix")
    return a


def _inputs(weight, new_keys, targets, protected_keys):
    w, k, v, k0 = (_matrix(a, n) for a, n in zip(
        (weight, new_keys, targets, protected_keys),
        ("weight", "new_keys", "targets", "protected_keys")))
    m, d = w.shape
    if k.shape[0] != d or k0.shape[0] != d or v.shape != (m, k.shape[1]):
        raise ValueError("inconsistent matrix dimensions")
    if min(w.shape) < 1 or k.shape[1] < 1:
        raise ValueError("weight and new_keys must be nonempty")
    return w, k, v, k0


@dataclass(frozen=True)
class EditResult:
    delta: np.ndarray
    target_residual: float
    protected_residual: float
    available_rank: int
    update_spectral_norm: float


def _result(delta, w, k, v, k0, rank):
    result = EditResult(delta, float(np.linalg.norm((w + delta) @ k - v)),
                        float(np.linalg.norm(delta @ k0)), int(rank),
                        float(np.linalg.norm(delta, ord=2)))
    if not np.isfinite(delta).all() or not all(np.isfinite(a) for a in
            (result.target_residual, result.protected_residual, result.update_spectral_norm)):
        raise InfeasibleEdit("non-finite update or residual")
    return result


def soft_preservation_exact_edit(weight, new_keys, targets, protected_keys,
                                 ridge=1e-6):
    """Minimize ||D K0||_F^2 + ridge ||D||_F^2 subject to D K = V-WK.

    Full column rank of K is required here. This minimizes a protected-data
    disturbance; it does not promise zero disturbance.
    """
    w, k, v, k0 = _inputs(weight, new_keys, targets, protected_keys)
    if not np.isfinite(ridge) or ridge <= 0:
        raise ValueError("ridge must be finite and positive")
    if np.linalg.matrix_rank(k) != k.shape[1]:
        raise InfeasibleEdit("new_keys must have full column rank for this solver")
    covariance = k0 @ k0.T + ridge * np.eye(w.shape[1])
    ck = np.linalg.solve(covariance, k)
    gram = k.T @ ck
    delta = np.linalg.solve(gram, (v - w @ k).T).T @ ck.T
    result = _result(delta, w, k, v, k0, np.linalg.matrix_rank(k))
    if not np.isfinite(delta).all() or result.target_residual > 1e-9 * max(1.0, np.linalg.norm(v)):
        raise InfeasibleEdit("linear solve failed the target residual check")
    return result


def strict_preservation_edit(weight, new_keys, targets, protected_keys,
                             rtol=1e-10, atol=1e-12):
    """Minimum Frobenius update with D K0=0 and (W+D)K=V.

    SVD computes a numerical null space; the actual residuals are then checked.
    An exhausted or incompatible subspace is rejected, never silently relaxed.
    """
    w, k, v, k0 = _inputs(weight, new_keys, targets, protected_keys)
    if not np.isfinite(rtol) or not np.isfinite(atol) or rtol <= 0 or atol < 0:
        raise ValueError("invalid tolerances")
    # Avoid materializing an N-by-N right factor for a large protected bank.
    u, s, _ = np.linalg.svd(k0, full_matrices=k0.shape[1] < k0.shape[0])
    threshold = rtol * s[0] if len(s) else 0.0
    protected_rank = int(np.count_nonzero(s > threshold))
    null_basis = u[:, protected_rank:]
    a = null_basis.T @ k
    residual = v - w @ k
    b = residual @ np.linalg.pinv(a, rcond=rtol)
    delta = b @ null_basis.T
    result = _result(delta, w, k, v, k0, np.linalg.matrix_rank(a) if a.size else 0)
    if result.target_residual > atol + rtol * max(1.0, np.linalg.norm(v)):
        raise InfeasibleEdit("target conflicts with protected subspace or dependent new keys")
    if result.protected_residual > atol + rtol * max(1.0, np.linalg.norm(w @ k0)):
        raise InfeasibleEdit("numerical null-space residual exceeds retention tolerance")
    return result


@dataclass
class FrozenFeatureRLS:
    """Ridge readout fitting with fixed feature identity and no forgetting."""
    weight: np.ndarray
    inverse_gram: np.ndarray
    feature_identity: str
    observations: int = 0

    @classmethod
    def initialize(cls, in_features, out_features, ridge, feature_identity):
        if min(in_features, out_features) < 1 or not np.isfinite(ridge) or ridge <= 0:
            raise ValueError("invalid dimensions or ridge")
        if not feature_identity:
            raise ValueError("feature_identity must bind the frozen feature builder")
        return cls(np.zeros((out_features, in_features)),
                   np.eye(in_features) / ridge, feature_identity)

    def update(self, features, targets, feature_identity):
        if feature_identity != self.feature_identity:
            raise ValueError("feature builder changed: rebuild sufficient statistics")
        x, y = _matrix(features, "features"), _matrix(targets, "targets")
        if x.shape[0] != self.weight.shape[1] or y.shape != (self.weight.shape[0], x.shape[1]):
            raise ValueError("inconsistent batch dimensions")
        try:
            with np.errstate(over="raise", invalid="raise", divide="raise"):
                px = self.inverse_gram @ x
                gain = np.linalg.solve(np.eye(x.shape[1]) + x.T @ px, px.T).T
                candidate_weight = self.weight + (y - self.weight @ x) @ gain.T
                candidate_inverse = self.inverse_gram - gain @ px.T
                candidate_inverse = (candidate_inverse + candidate_inverse.T) / 2
        except (FloatingPointError, np.linalg.LinAlgError) as error:
            raise InfeasibleEdit("RLS update failed; sufficient statistics unchanged") from error
        if not np.isfinite(candidate_weight).all() or not np.isfinite(candidate_inverse).all():
            raise InfeasibleEdit("non-finite RLS candidate; sufficient statistics unchanged")
        self.weight = candidate_weight
        self.inverse_gram = candidate_inverse
        self.observations += x.shape[1]


def discount_hit_rate(mu, sigma, discount):
    """Positive root for E[e^{-r tau};tau<inf]=exp(-kappa*x), x>0.

    Stable algebra avoids cancellation when drift is negative. r>0 guarantees
    a positive root. This describes fixed coefficients and a fixed boundary.
    """
    mu, sigma, discount = np.broadcast_arrays(
        np.asarray(mu, dtype=np.float64), np.asarray(sigma, dtype=np.float64),
        np.asarray(discount, dtype=np.float64))
    if not all(np.isfinite(z).all() for z in (mu, sigma, discount)) or np.any(sigma <= 0) or np.any(discount <= 0):
        raise ValueError("finite drift and positive sigma, discount required")
    root = np.sqrt(mu * mu + 2 * discount * sigma * sigma)
    result = np.empty_like(root)
    positive = mu >= 0
    result[positive] = (mu[positive] + root[positive]) / sigma[positive] ** 2
    result[~positive] = 2 * discount[~positive] / (root[~positive] - mu[~positive])
    return result


def drift_for_discounted_hit(target, margin, sigma, discount):
    """Exact parameter calibration for a supplied discounted hit target.

    Target is a discounted transform, not finite-horizon event probability.
    Other neuron channels and task performance must be revalidated after edit.
    """
    p, x, s, r = np.broadcast_arrays(*[np.asarray(a, dtype=np.float64) for a in
                                     (target, margin, sigma, discount)])
    if not all(np.isfinite(z).all() for z in (p, x, s, r)) or np.any((p <= 0) | (p >= 1)) or np.any(x <= 0) or np.any(s <= 0) or np.any(r <= 0):
        raise ValueError("target in (0,1), margin/sigma/discount positive required")
    kappa = -np.log(p) / x
    return 0.5 * s * s * kappa - r / kappa


def weight_digest(weight):
    """Fingerprint exact tensor shape, dtype and stored values."""
    a = np.asarray(weight)
    header = json.dumps({"shape": a.shape, "dtype": a.dtype.str},
                        sort_keys=True, separators=(",", ":")).encode()
    return hashlib.sha256(header + b"\n" + a.tobytes(order="C")).hexdigest()


@dataclass(frozen=True)
class StagedEdit:
    """Byte-preserving proposal; materialize and rollback check identity."""
    source_digest: str
    candidate_digest: str
    feature_identity: str
    shape: tuple
    dtype: str
    source_bytes: bytes
    candidate_bytes: bytes
    target_residual: float
    protected_residual: float

    def materialize(self, live_source, feature_identity):
        if feature_identity != self.feature_identity:
            raise ValueError("feature identity changed before adoption")
        if weight_digest(live_source) != self.source_digest:
            raise ValueError("source changed before adoption")
        candidate = np.frombuffer(self.candidate_bytes, dtype=np.dtype(self.dtype)).reshape(self.shape).copy()
        if weight_digest(candidate) != self.candidate_digest:
            raise ValueError("candidate bytes failed identity check")
        return candidate

    def rollback(self, live_candidate):
        if weight_digest(live_candidate) != self.candidate_digest:
            raise ValueError("candidate changed: refuse to overwrite intervening edits")
        restored = np.frombuffer(self.source_bytes, dtype=np.dtype(self.dtype)).reshape(self.shape).copy()
        if weight_digest(restored) != self.source_digest:
            raise ValueError("rollback bytes failed source identity check")
        return restored


def stage_edit(source, delta, new_keys, targets, protected_keys, *,
               feature_identity, target_tolerance=1e-8,
               protected_tolerance=1e-8, expected_source_digest=None):
    """Validate rounded stored bytes, not only an ideal FP64 update.

    Protected tolerance is an explicit acceptance budget. Exact mathematical
    preservation may fail after FP16/FP32 rounding; such candidates are rejected.
    Caller must also run actual task/retention evaluation before publishing.
    """
    source = np.asarray(source)
    if source.dtype not in (np.dtype("float16"), np.dtype("float32"), np.dtype("float64")):
        raise ValueError("source must have a supported real floating dtype")
    w, k, v, k0 = _inputs(source, new_keys, targets, protected_keys)
    delta = _matrix(delta, "delta")
    if delta.shape != source.shape or not feature_identity:
        raise ValueError("invalid delta shape or missing feature identity")
    if not np.isfinite(target_tolerance) or not np.isfinite(protected_tolerance) or min(target_tolerance, protected_tolerance) < 0:
        raise ValueError("invalid tolerance")
    source_sha = weight_digest(source)
    if expected_source_digest is not None and source_sha != expected_source_digest:
        raise ValueError("stale source digest")
    candidate = (w + delta).astype(source.dtype)
    if not np.isfinite(candidate).all():
        raise InfeasibleEdit("stored candidate is non-finite")
    actual_delta = candidate.astype(np.float64) - w
    target_error = float(np.linalg.norm(candidate.astype(np.float64) @ k - v))
    retained_error = float(np.linalg.norm(actual_delta @ k0))
    if not np.isfinite(target_error) or not np.isfinite(retained_error) or target_error > target_tolerance or retained_error > protected_tolerance:
        raise InfeasibleEdit("stored-byte candidate fails target or preservation tolerance")
    return StagedEdit(source_sha, weight_digest(candidate), feature_identity,
                      source.shape, source.dtype.str, source.tobytes(order="C"),
                      candidate.tobytes(order="C"), target_error, retained_error)
