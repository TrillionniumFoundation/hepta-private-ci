"""Compact-support output parameter field and a scalar boundary solve.

The base model stays frozen. Coefficients parameterize 33 separate rank-one
cells. The cost is their coefficient norm, not the norm of one shared head.
"""
from fractions import Fraction
import math
import numpy as np
from scipy.special import expit, logsumexp


def _scaled_f32_rows(values):
    scale = 1 << 149
    return [[n * (scale // d) for n, d in
             (float(x).as_integer_ratio() for x in row)] for row in values]


def _distance2(left, right):
    return sum((a-b)*(a-b) for a, b in zip(left, right))


def _down_float(value):
    result = float(value)
    while Fraction.from_float(result) > value:
        result = math.nextafter(result, -math.inf)
    if not math.isfinite(result) or result <= 0:
        raise ValueError("strictly positive finite representable radius required")
    return result


def geometry(centers, protected):
    centers, protected = np.asarray(centers), np.asarray(protected)
    if (centers.dtype != np.float32 or protected.dtype != np.float32
            or centers.ndim != 2 or protected.ndim != 2 or len(centers) < 2
            or len(protected) < 1 or centers.shape[1] != protected.shape[1]
            or not np.isfinite(centers).all() or not np.isfinite(protected).all()):
        raise ValueError("finite F32 center and protection matrices required")
    exact_c, exact_p = _scaled_f32_rows(centers), _scaled_f32_rows(protected)
    denom = 1 << 298
    teacher_d2, protection_d2, radii2 = [], [], []
    for i, center in enumerate(exact_c):
        td = min(_distance2(center, other) for j, other in enumerate(exact_c) if i != j)
        pd = min(_distance2(center, other) for other in exact_p)
        if td == 0 or pd == 0:
            raise ValueError("prototype collision or protected prototype")
        teacher_d2.append(_down_float(Fraction(td, denom)))
        protection_d2.append(_down_float(Fraction(pd, denom)))
        radii2.append(_down_float(min(Fraction(td, 9*denom), Fraction(pd, 4*denom))))
    c64 = centers.astype(np.float64)
    norms2 = np.sum(c64*c64, axis=1, dtype=np.float64)
    if not np.all(norms2 > 0):
        raise ValueError("nonzero prototype required")
    return norms2, np.array(radii2), np.array(teacher_d2), np.array(protection_d2)


def local_minimizers(margins, norms2, multiplier, inner_steps=80):
    """Solve a/q=lambda*sigmoid(s-a) in [0,lambda*q], for every cell."""
    lo = np.zeros_like(margins)
    hi = multiplier*norms2
    for _ in range(inner_steps):
        mid = (lo+hi)/2
        derivative = mid/norms2-multiplier*expit(margins-mid)
        lo = np.where(derivative < 0, mid, lo)
        hi = np.where(derivative < 0, hi, mid)
    return (lo+hi)/2


def solve_boundary(margins, norms2, alpha, outer_steps=80, inner_steps=80):
    margins, norms2 = np.asarray(margins, float), np.asarray(norms2, float)
    if (margins.ndim != 1 or margins.shape != norms2.shape
            or not np.isfinite(margins).all() or not np.isfinite(norms2).all()
            or not np.all(norms2 > 0) or not math.isfinite(alpha) or alpha <= 0):
        raise ValueError("finite positive scalar boundary contract required")
    if float(np.logaddexp(0., margins).sum()) <= alpha:
        return np.zeros_like(margins), 0., {"bracket_evaluations": 0, "dual_evaluations": 0,
                                          "local_scalar_bisection_steps": 0}
    lower, upper, brackets = 0., 1., 0
    for _ in range(64):
        candidate = local_minimizers(margins, norms2, upper, inner_steps)
        brackets += 1
        if float(np.logaddexp(0., margins-candidate).sum()) <= alpha:
            break
        upper *= 2
    else:
        raise ArithmeticError("failed to bracket a feasible common multiplier")
    for _ in range(outer_steps):
        mid = (lower+upper)/2
        candidate = local_minimizers(margins, norms2, mid, inner_steps)
        if float(np.logaddexp(0., margins-candidate).sum()) > alpha:
            lower = mid
        else:
            upper = mid
    candidate = local_minimizers(margins, norms2, upper, inner_steps)
    return candidate, upper, {"bracket_evaluations": brackets,
        "dual_evaluations": outer_steps+1,
        "local_scalar_bisection_steps": (brackets+outer_steps+1)*inner_steps*len(margins)}


def full_rival_margins(selected_logits, frozen_logmass, writable, labels):
    selected = np.asarray(selected_logits, np.float64)
    writable, labels = np.asarray(writable), np.asarray(labels)
    if not np.all(writable[1:] > writable[:-1]):
        raise ValueError("sorted unique writable token ids required")
    positions = np.searchsorted(writable, labels)
    if np.any(positions >= len(writable)) or not np.array_equal(writable[positions], labels):
        raise ValueError("every teacher label must be writable")
    row = np.arange(len(labels))
    old_targets = selected[row, positions].copy()
    rivals = selected.copy()
    rivals[row, positions] = -np.inf
    rival_mass = logsumexp(np.c_[rivals, np.asarray(frozen_logmass)], axis=1)
    return rival_mass-old_targets, old_targets, positions


class LocalParameterField:
    def __init__(self, centers, radii2, labels, amplitudes):
        self.centers = np.asarray(centers, np.float64)
        self.radii2 = np.asarray(radii2, np.float64)
        self.labels = np.asarray(labels, np.int64)
        self.amplitudes = np.asarray(amplitudes, np.float64)
        n = len(self.centers)
        if (self.centers.ndim != 2 or self.radii2.shape != (n,)
                or self.labels.shape != (n,) or self.amplitudes.shape != (n,)
                or not np.isfinite(self.centers).all() or not np.isfinite(self.radii2).all()
                or not np.isfinite(self.amplitudes).all()
                or not np.all(self.radii2 > 0) or not np.all(self.amplitudes >= 0)):
            raise ValueError("invalid finite local field")
        self.norms2 = np.sum(self.centers*self.centers, axis=1, dtype=np.float64)
        if not np.all(self.norms2 > 0):
            raise ValueError("nonzero center required")

    def coordinates(self, hidden):
        h = np.asarray(hidden, np.float64)
        if h.ndim == 1:
            h = h[None, :]
        if h.ndim != 2 or h.shape[1] != self.centers.shape[1] or not np.isfinite(h).all():
            raise ValueError("finite hidden matrix required")
        difference = h[:, None, :]-self.centers[None, :, :]
        distances2 = np.sum(difference*difference, axis=2, dtype=np.float64)
        active = distances2 < self.radii2[None, :]
        if np.any(active.sum(axis=1) > 1):
            raise ArithmeticError("overlapping active supports violate frozen geometry")
        gates = np.where(active, (1-distances2/self.radii2[None, :])**2, 0.)
        ratios = np.sum(h[:, None, :]*self.centers[None, :, :], axis=2,
                        dtype=np.float64)/self.norms2[None, :]
        correction = gates*self.amplitudes[None, :]*ratios
        if not np.isfinite(correction).all():
            raise FloatingPointError("nonfinite local correction")
        return active, gates, correction, distances2

    def apply(self, hidden, parent_logits):
        """Preserve the full-batch base GEMM; zero rows retain every F32 word."""
        logits = np.asarray(parent_logits)
        if (logits.dtype != np.float32 or logits.ndim != 2
                or not np.isfinite(logits).all()
                or np.any(self.labels < 0) or np.any(self.labels >= logits.shape[1])):
            raise ValueError("finite F32 base logits and in-range labels required")
        active, gates, correction, distances2 = self.coordinates(hidden)
        if logits.shape[0] != len(active):
            raise ValueError("hidden/logit batch mismatch")
        info = {"active": active, "gates": gates, "correction": correction,
                "distances2": distances2}
        if not active.any():
            return logits, info
        output = logits.copy()
        rows, cells = np.nonzero(active)
        cols = self.labels[cells]
        output[rows, cols] = (logits[rows, cols].astype(np.float64)+correction[rows, cells]).astype(np.float32)
        zero = ~active.any(axis=1)
        if not np.array_equal(output[zero].view(np.uint32), logits[zero].view(np.uint32)):
            raise AssertionError("zero-gate logits changed")
        return output, info
