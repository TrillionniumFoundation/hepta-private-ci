"""Frozen-feature probability regression and materialized simplex readouts."""
import math

import numpy as np


def simplex_projection(scores):
    if np.iscomplexobj(scores):
        raise ValueError("real scores required")
    values = np.asarray(scores, dtype=np.float64)
    if values.ndim != 2 or values.shape[1] < 2 or not len(values) or not np.isfinite(values).all():
        raise ValueError("finite nonempty score matrix with at least two outcomes required")
    shifted = values-values.max(axis=1, keepdims=True)
    if np.min(shifted) < -1e6:
        raise ValueError("score spread exceeds the qualified F64 profile")
    ordered = np.sort(shifted, axis=1)[:, ::-1]
    cumulative = np.cumsum(ordered, axis=1)-1
    index = np.arange(1, values.shape[1]+1, dtype=np.float64)
    active = np.sum(ordered > cumulative/index, axis=1)
    if np.any(active < 1):
        raise ArithmeticError("simplex support unresolved")
    threshold = cumulative[np.arange(len(values)), active-1]/active
    projected = np.maximum(shifted-threshold[:, None], 0.)
    if not np.isfinite(projected).all() or np.max(np.abs(projected.sum(1)-1)) > 2e-10:
        raise ArithmeticError("simplex mass unresolved")
    return projected


def probabilities(scores, alpha):
    if isinstance(alpha, bool) or not math.isfinite(alpha) or not 1e-4 <= alpha <= .1:
        raise ValueError("alpha outside the frozen strictly-positive profile")
    projected = simplex_projection(scores)
    result = (1-alpha)*projected+alpha/projected.shape[1]
    result /= result.sum(axis=1, keepdims=True)
    if not np.isfinite(result).all() or np.any(result <= 0) or np.max(np.abs(result.sum(1)-1)) > 1e-12:
        raise ArithmeticError("materialized probability candidate invalid")
    return result


class ProbabilityRidge:
    """One centered-design SVD shared by the predeclared ridge candidates."""
    def __init__(self, hidden, labels, *, classes=256, rcond=1e-6):
        if np.iscomplexobj(hidden) or type(classes) is not int or classes < 2:
            raise ValueError("real features and at least two classes required")
        h = np.asarray(hidden, dtype=np.float64)
        y = np.asarray(labels)
        if h.ndim != 2 or min(h.shape) < 2 or not np.isfinite(h).all():
            raise ValueError("finite hidden matrix required")
        if y.shape != (len(h),) or y.dtype.kind not in "iu" or np.any(y < 0) or np.any(y >= classes):
            raise ValueError("matching integer class labels required")
        if not np.array_equal(h[:, -1], np.ones(len(h))) or not 0 < rcond < 1:
            raise ValueError("last hidden column must be one; valid fixed rank threshold required")
        self.n, self.classes, self.rcond = len(h), classes, rcond
        self.xmean = h[:, :-1].mean(0)
        x = h[:, :-1]-self.xmean
        targets = np.eye(classes, dtype=np.float64)[y]
        self.prior = targets.mean(0)
        targets -= self.prior
        u, self.singular, self.vt = np.linalg.svd(x, full_matrices=False)
        self.uty = u.T@targets

    def field(self, ridge):
        if isinstance(ridge, bool) or not math.isfinite(ridge) or ridge < 0:
            raise ValueError("finite nonnegative ridge required")
        if ridge:
            factors = self.singular/(self.singular**2+self.n*ridge)
            rank = int(np.count_nonzero(self.singular))
        else:
            retained = self.singular > self.rcond*self.singular[0]
            factors = np.zeros_like(self.singular)
            factors[retained] = 1/self.singular[retained]
            rank = int(retained.sum())
        coefficients = self.vt.T@(factors[:, None]*self.uty)
        intercept = self.prior-self.xmean@coefficients
        field = np.concatenate((coefficients, intercept[None, :]), axis=0).T
        if not np.isfinite(field).all():
            raise ArithmeticError("nonfinite probability field")
        return field, dict(ridge=ridge, centered_rank=rank, rcond=self.rcond,
            singular_values=self.singular.tolist(), coefficient_norm=float(np.linalg.norm(coefficients)),
            objective="mean summed raw probability squared loss + ridge*nonbias norm squared")


def amplitude_edit(legacy_field, *, smoothing=.1):
    if np.iscomplexobj(legacy_field):
        raise ValueError("real legacy field required")
    field = np.asarray(legacy_field, dtype=np.float64)
    if field.ndim != 2 or min(field.shape) < 2 or not np.isfinite(field).all():
        raise ValueError("finite legacy field matrix required")
    classes = field.shape[0]
    if not math.isfinite(smoothing) or not 0 < smoothing < 1:
        raise ValueError("valid original label smoothing required")
    contrast = math.log((1-smoothing+smoothing/classes)/(smoothing/classes))
    updated = (field-field.mean(0, keepdims=True))/contrast
    updated[:, -1] += 1/classes
    return updated


def select_validation(candidates, criterion):
    if criterion not in ("multiclass_brier", "nll_nats_per_byte") or not candidates:
        raise ValueError("declared validation criterion and nonempty candidates required")
    if not all(math.isfinite(row["validation"][criterion]) for row in candidates):
        raise ValueError("nonfinite validation candidate")
    return min(range(len(candidates)), key=lambda i: candidates[i]["validation"][criterion])
