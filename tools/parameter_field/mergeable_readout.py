"""Mergeable square-root summaries for a fixed-feature centered readout.

This implements a quadratic least-squares objective, not the R17 CVaR oracle.
A summary retains both its compressed right-hand side and orthogonal residual.
"""
from dataclasses import dataclass
import math
import numpy as np

_MAX_ROW_ID = int(np.iinfo(np.int64).max)


@dataclass(frozen=True)
class Summary:
    r: np.ndarray
    rhs: np.ndarray
    residual_squared: float
    row_ids: tuple
    coordinate_id: str


def _matrix(value, name):
    a = np.asarray(value)
    if a.ndim != 2 or not np.issubdtype(a.dtype, np.number) or np.iscomplexobj(a):
        raise ValueError(name + " must be a real matrix")
    a = np.asarray(a, dtype=np.float64)
    if not np.isfinite(a).all():
        raise ValueError(name + " must be finite")
    return a


def _norm2(a):
    """Scaled squared norm: exact zero or positive normal F64 energy only."""
    if a.size == 0:
        return 0.0
    scale = float(np.max(np.abs(a)))
    if scale == 0:
        return 0.0
    if not math.isfinite(scale):
        raise ValueError("squared norm input is not finite")
    scaled = a / scale
    sum_squared = float(np.dot(scaled.ravel(), scaled.ravel()))
    mantissa, exponent = math.frexp(scale)
    try:
        value = math.ldexp((mantissa * mantissa) * sum_squared, 2 * exponent)
    except OverflowError as exc:
        raise ValueError("squared norm is outside the resolved floating-point domain") from exc
    if not math.isfinite(value) or value < np.finfo(np.float64).tiny:
        raise ValueError("positive squared norm is outside the resolved floating-point domain")
    return value


def _ids(values):
    values = tuple(values)
    if not values:
        raise ValueError("empty observation identity set")
    canonical = []
    for x in values:
        if type(x) is int:
            value = x
        elif isinstance(x, (int, np.integer)) and not isinstance(x, (bool, np.bool_)):
            value = int(x)
        else:
            raise ValueError("row identities must be nonnegative int64 values")
        if not 0 <= value <= _MAX_ROW_ID:
            raise ValueError("row identities must be nonnegative int64 values")
        canonical.append(value)
    values = tuple(canonical)
    if len(set(values)) != len(values):
        raise ValueError("duplicate observation identity")
    return values


def _freeze(a):
    out = np.array(a, dtype=np.float64, copy=True, order="C")
    out.flags.writeable = False
    return out


def _compress(h, d):
    q, r = np.linalg.qr(h, mode="reduced")
    signs = np.where(np.diag(r) < 0.0, -1.0, 1.0)
    q = q * signs
    r = r * signs[:, None]
    rhs = q.T @ d
    residual = d - q @ rhs
    if not np.isfinite(r).all() or not np.isfinite(rhs).all():
        raise ValueError("nonfinite QR summary")
    return r, rhs, _norm2(residual)


def _validate(summary):
    if not isinstance(summary, Summary):
        raise ValueError("expected Summary")
    r = _matrix(summary.r, "R")
    rhs = _matrix(summary.rhs, "right-hand side")
    ids = _ids(summary.row_ids)
    if r.shape[1] < 1 or r.shape[0] != min(len(ids), r.shape[1]):
        raise ValueError("summary feature or compressed row dimension")
    if rhs.shape[0] != r.shape[0] or rhs.shape[1] < 2:
        raise ValueError("summary right-hand side dimension")
    if not isinstance(summary.coordinate_id, str) or not summary.coordinate_id:
        raise ValueError("missing coordinate identity")
    if isinstance(summary.residual_squared, (bool, np.bool_)):
        raise ValueError("invalid orthogonal residual")
    try:
        residual = float(summary.residual_squared)
    except (TypeError, ValueError, OverflowError) as exc:
        raise ValueError("invalid orthogonal residual") from exc
    if not math.isfinite(residual) or residual < 0.0:
        raise ValueError("invalid orthogonal residual")
    return r, rhs, ids, residual


def leaf(hidden, centered_log_probability, row_ids, coordinate_id):
    """Compress original observations; row identities refer to original rows."""
    h = _matrix(hidden, "hidden")
    d = _matrix(centered_log_probability, "centered log probability")
    ids = _ids(row_ids)
    if h.shape[0] != len(ids) or h.shape[1] < 1:
        raise ValueError("hidden and row identities disagree")
    if d.shape[0] != h.shape[0] or d.shape[1] < 2:
        raise ValueError("observation dimensions disagree")
    if not isinstance(coordinate_id, str) or not coordinate_id:
        raise ValueError("missing coordinate identity")
    if not np.all(np.abs(d.mean(axis=1)) <= 1e-10):
        raise ValueError("right-hand side must be centered across vocabulary")
    r, rhs, residual = _compress(h, d)
    return Summary(_freeze(r), _freeze(rhs), residual,
                   tuple(sorted(ids)), coordinate_id)


def merge(left, right):
    """Combine disjoint summaries without access to either original matrix."""
    ar, ag, ai, ae = _validate(left)
    br, bg, bi, be = _validate(right)
    if left.coordinate_id != right.coordinate_id:
        raise ValueError("coordinate identity mismatch")
    if ar.shape[1] != br.shape[1] or ag.shape[1] != bg.shape[1]:
        raise ValueError("feature or vocabulary shape mismatch")
    if set(ai).intersection(bi):
        raise ValueError("duplicate observation identity")
    r, rhs, extra = _compress(np.vstack((ar, br)), np.vstack((ag, bg)))
    residual = math.fsum((ae, be, extra))
    if not math.isfinite(residual):
        raise ValueError("nonfinite merged residual")
    return Summary(_freeze(r), _freeze(rhs), residual,
                   tuple(sorted(ai + bi)), left.coordinate_id)


def objective(summary, field):
    """Evaluate the represented squared centered-score objective."""
    r, rhs, _, residual = _validate(summary)
    w = _matrix(field, "field")
    if w.shape != (rhs.shape[1], r.shape[1]):
        raise ValueError("field dimension mismatch")
    centered = w - w.mean(axis=0, keepdims=True)
    value = math.fsum((residual, _norm2(r @ centered.T - rhs)))
    if not math.isfinite(value):
        raise ValueError("nonfinite objective")
    return value


def recover(summary, prior=None, rcond=None):
    """Return the closest-to-prior minimizer in the retained singular subspace."""
    r, rhs, ids, _ = _validate(summary)
    n, feature = len(ids), r.shape[1]
    vocabulary = rhs.shape[1]
    if rcond is None:
        rcond = max(n, feature) * np.finfo(np.float64).eps
    if isinstance(rcond, (bool, np.bool_)):
        raise ValueError("rcond must be a finite real number in [0,1)")
    try:
        rcond = float(rcond)
    except (TypeError, ValueError, OverflowError) as exc:
        raise ValueError("invalid rcond") from exc
    if not math.isfinite(rcond) or not 0.0 <= rcond < 1.0:
        raise ValueError("rcond must be a finite real number in [0,1)")
    if prior is None:
        before = np.zeros((vocabulary, feature), dtype=np.float64)
    else:
        before = _matrix(prior, "prior")
        if before.shape != (vocabulary, feature):
            raise ValueError("prior dimension mismatch")
    u, singular, vh = np.linalg.svd(r, full_matrices=False)
    if not np.isfinite(singular).all():
        raise ValueError("nonfinite singular spectrum")
    threshold = rcond * float(singular[0]) if singular.size else 0.0
    keep = singular > threshold
    rank = int(np.count_nonzero(keep))
    centered_prior = before - before.mean(axis=0, keepdims=True)
    remaining = rhs - r @ centered_prior.T
    if rank:
        update = ((remaining.T @ u[:, keep]) / singular[keep]) @ vh[keep]
        update -= update.mean(axis=0, keepdims=True)
    else:
        update = np.zeros_like(before)
    field = before + update
    if not np.isfinite(field).all():
        raise ValueError("nonfinite recovered field")
    diagnostics = {
        "original_rows": n, "feature_dimension": feature,
        "vocabulary_size": vocabulary, "rank": rank,
        "singular_threshold": threshold,
        "largest_singular_value": float(singular[0]) if singular.size else 0.0,
        "smallest_retained_singular_value": float(singular[keep][-1]) if rank else None,
        "condition_number": float(singular[0] / singular[keep][-1]) if rank else None,
        "observable_dimensions": (vocabulary - 1) * rank,
        "remaining_dimensions": vocabulary * feature - (vocabulary - 1) * rank,
        "squared_objective": objective(summary, field),
        "squared_update_norm": _norm2(update),
        "summary_numeric_bytes": int(r.nbytes + rhs.nbytes + 8),
        "summary_identity_count": n,
        "coordinate_id": summary.coordinate_id,
        "quality_generalization_claimed": False,
        "full_model_weight_recovery_claimed": False,
    }
    return _freeze(field), diagnostics
