"""Exact fixed-feature CE restricted to an affine parameter ray.

This numerical reference performs no model loading, networking, installation,
or holdout selection. Results are floating-point diagnostics, not rigorous
rounding enclosures. The immutable-vocabulary logsumexp reduction already
existed in Cell CE; the new operation projects a fixed ray once and evaluates
each owner through scalar sums, with global normalization and ridge added once.
"""

from dataclasses import dataclass
import math

import numpy as np


NUMERICAL_SEMANTICS = "floating-point diagnostic, not a rigorous rounding enclosure"


def _real(value, ndim, name):
    original = np.asarray(value)
    if np.iscomplexobj(original):
        raise ValueError(f"{name} must be real")
    result = np.array(original, dtype=np.float64, copy=True)
    if result.ndim != ndim or not np.isfinite(result).all():
        raise ValueError(f"{name} must be finite and {ndim}-dimensional")
    result.setflags(write=False)
    return result


def _integer_vector(value, name):
    original = np.asarray(value)
    if original.ndim != 1 or original.dtype.kind not in "iu":
        raise ValueError(f"{name} must be an integer vector")
    if original.dtype.kind == "u" and np.any(original > np.iinfo(np.int64).max):
        raise ValueError(f"{name} exceeds the supported integer range")
    result = np.array(original, dtype=np.int64, copy=True)
    result.setflags(write=False)
    return result


def _scalar(value, name):
    if np.iscomplexobj(value):
        raise ValueError(f"{name} must be real")
    result = float(value)
    if not math.isfinite(result):
        raise ValueError(f"{name} must be finite")
    return result


def _checked(value, name):
    if not np.isfinite(value).all():
        raise FloatingPointError(f"nonfinite {name}")
    return value


class Ray:
    """Common coordinates Delta(alpha) = base + alpha * direction."""

    def __init__(self, direction, classes, base=None):
        self.direction = _real(direction, 2, "direction")
        self.d, self.c = self.direction.shape
        if self.d < 1 or self.c < 1:
            raise ValueError("positive feature and writable-class dimensions required")
        self.classes = _integer_vector(classes, "classes")
        if len(self.classes) != self.c or len(np.unique(self.classes)) != self.c:
            raise ValueError("classes must be distinct and match direction columns")
        if np.any(self.classes < 0):
            raise ValueError("classes must be nonnegative")
        if base is None:
            base = np.zeros_like(self.direction)
        self.base = _real(base, 2, "base")
        if self.base.shape != self.direction.shape:
            raise ValueError("base and direction shapes differ")
        self.is_constant = bool(np.all(self.direction == 0.0))
        self.zero_base = bool(np.all(self.base == 0.0))
        with np.errstate(over="raise", invalid="raise"):
            self.direction_squared = float(np.sum(self.direction * self.direction))
        if not self.is_constant and self.direction_squared == 0.0:
            raise FloatingPointError("nonzero direction squared norm underflowed")

    def agrees_with(self, other):
        return (isinstance(other, Ray)
                and np.array_equal(self.classes, other.classes)
                and np.array_equal(self.base, other.base)
                and np.array_equal(self.direction, other.direction))


@dataclass(frozen=True)
class RayCellSums:
    training_rows: int
    protection_rows: int
    ce_value_sum: float
    ce_derivative_sum: float
    ce_curvature_sum: float
    protection_half_squared_sum: float
    protection_derivative_sum: float
    protection_curvature_sum: float


class RayCell:
    """Preproject one disjoint row shard, retaining no full parent logits.

    Targets may lie outside the writable classes. Hidden features and parent
    logits must describe the same frozen model and samples. Identity and row
    ownership are caller premises. Either local row count may be zero.
    """

    def __init__(self, ray, hidden, parent_logits, labels, protected_hidden):
        if not isinstance(ray, Ray):
            raise TypeError("ray must be a Ray")
        hidden = _real(hidden, 2, "hidden")
        logits = _real(parent_logits, 2, "parent_logits")
        labels = _integer_vector(labels, "labels")
        protected = _real(protected_hidden, 2, "protected_hidden")
        self.ray = ray
        self.n = hidden.shape[0]
        self.m = protected.shape[0]
        self.vocabulary = logits.shape[1]
        if self.vocabulary < 1 or np.any(ray.classes >= self.vocabulary):
            raise ValueError("writable class outside the complete vocabulary")
        if (hidden.shape[1] != ray.d or protected.shape[1] != ray.d
                or logits.shape[0] != self.n or labels.shape != (self.n,)):
            raise ValueError("row counts or feature coordinates differ")
        if np.any(labels < 0) or np.any(labels >= self.vocabulary):
            raise ValueError("label outside the complete vocabulary")
        outside = np.ones(self.vocabulary, dtype=bool)
        outside[ray.classes] = False
        self.has_outside = bool(outside.any())
        target_mask = (labels[:, None] == ray.classes[None, :]).astype(np.float64)
        with np.errstate(over="raise", invalid="raise", divide="raise"):
            shifts = logits.max(axis=1) if self.n else np.empty(0)
            centered = logits - shifts[:, None]
            base_change = hidden @ ray.base
            self._selected_base = centered[:, ray.classes] + base_change
            self._projected_direction = hidden @ ray.direction
            self._target_base = (centered[np.arange(self.n), labels]
                                 + (base_change * target_mask).sum(axis=1))
            self._target_direction = (self._projected_direction * target_mask).sum(axis=1)
            if self.has_outside and self.n:
                tail = centered[:, outside]
                tail_peak = tail.max(axis=1)
                self._outside_logmass = (tail_peak
                    + np.log(np.exp(tail - tail_peak[:, None]).sum(axis=1)))
            else:
                self._outside_logmass = np.full(self.n, -np.inf)
            self._protected_base = protected @ ray.base
            self._protected_direction = protected @ ray.direction
            self.protection_direction_squared = float(np.sum(
                self._protected_direction * self._protected_direction))
            if self.n:
                low = self._projected_direction.min(axis=1)
                high = self._projected_direction.max(axis=1)
                if self.has_outside:
                    low = np.minimum(low, 0.0)
                    high = np.maximum(high, 0.0)
                ranges = high - low
                self.ce_curvature_upper_sum = float(np.sum(ranges * ranges) / 4.0)
            else:
                self.ce_curvature_upper_sum = 0.0
        for name in ("_selected_base", "_projected_direction", "_target_base",
                     "_target_direction", "_protected_base", "_protected_direction"):
            _checked(getattr(self, name), name).setflags(write=False)
        if self.has_outside:
            _checked(self._outside_logmass, "outside log mass")
        self._outside_logmass.setflags(write=False)
        _checked(np.array([self.protection_direction_squared,
                           self.ce_curvature_upper_sum]), "ray curvature totals")

    @classmethod
    def from_compressed(cls, ray, hidden, selected_parent_logits,
                        outside_logsumexp, parent_target_logits, labels,
                        protected_hidden, vocabulary):
        """Use an existing exact-tail cache without reconstructing full logits.

        The cache writer must bind selected logits, complete-vocabulary tail
        mass and target logits to the same frozen rows. This method cannot
        reconstruct or verify the omitted immutable logits from their sum.
        ``labels`` always contains complete-vocabulary IDs.
        """
        if not isinstance(ray, Ray):
            raise TypeError("ray must be a Ray")
        if isinstance(vocabulary, bool) or not isinstance(vocabulary, (int, np.integer)):
            raise ValueError("vocabulary must be a positive integer")
        hidden = _real(hidden, 2, "hidden")
        selected = _real(selected_parent_logits, 2, "selected_parent_logits")
        targets = _real(parent_target_logits, 1, "parent_target_logits")
        labels = _integer_vector(labels, "labels")
        protected = _real(protected_hidden, 2, "protected_hidden")
        tail_original = np.asarray(outside_logsumexp)
        if np.iscomplexobj(tail_original):
            raise ValueError("outside_logsumexp must be real")
        tail = np.array(tail_original, dtype=np.float64, copy=True)
        obj = cls.__new__(cls)
        obj.ray, obj.n, obj.m, obj.vocabulary = ray, hidden.shape[0], protected.shape[0], int(vocabulary)
        if obj.vocabulary < 1 or np.any(ray.classes >= obj.vocabulary):
            raise ValueError("writable class outside the complete vocabulary")
        if (hidden.shape[1] != ray.d or protected.shape[1] != ray.d
                or selected.shape != (obj.n, ray.c) or labels.shape != (obj.n,)
                or targets.shape != (obj.n,) or tail.shape != (obj.n,)):
            raise ValueError("compressed rows or feature coordinates differ")
        if np.any(labels < 0) or np.any(labels >= obj.vocabulary):
            raise ValueError("label outside the complete vocabulary")
        obj.has_outside = ray.c < obj.vocabulary
        if obj.has_outside and not np.isfinite(tail).all():
            raise ValueError("a nonempty immutable class set requires finite log mass")
        if not obj.has_outside and not np.isneginf(tail).all():
            raise ValueError("an empty immutable class set requires log mass -inf")
        mask = (labels[:, None] == ray.classes[None, :]).astype(np.float64)
        inside = mask.any(axis=1)
        if obj.n and np.any(inside):
            selected_targets = selected[np.flatnonzero(inside), mask[inside].argmax(axis=1)]
            if not np.array_equal(selected_targets, targets[inside]):
                raise ValueError("selected target logits disagree with the parent target cache")
        with np.errstate(over="raise", invalid="raise", divide="raise"):
            shifts = np.maximum(selected.max(axis=1), tail) if obj.n else np.empty(0)
            base_change = hidden @ ray.base
            obj._selected_base = selected - shifts[:, None] + base_change
            obj._outside_logmass = tail - shifts
            obj._projected_direction = hidden @ ray.direction
            obj._target_base = targets - shifts + (base_change * mask).sum(axis=1)
            obj._target_direction = (obj._projected_direction * mask).sum(axis=1)
            obj._protected_base = protected @ ray.base
            obj._protected_direction = protected @ ray.direction
            obj.protection_direction_squared = float(np.sum(
                obj._protected_direction * obj._protected_direction))
            if obj.n:
                low = obj._projected_direction.min(axis=1)
                high = obj._projected_direction.max(axis=1)
                if obj.has_outside:
                    low, high = np.minimum(low, 0.0), np.maximum(high, 0.0)
                ranges = high - low
                obj.ce_curvature_upper_sum = float(np.sum(ranges * ranges) / 4.0)
            else:
                obj.ce_curvature_upper_sum = 0.0
        for name in ("_selected_base", "_projected_direction", "_target_base",
                     "_target_direction", "_protected_base", "_protected_direction"):
            _checked(getattr(obj, name), name).setflags(write=False)
        if obj.has_outside:
            _checked(obj._outside_logmass, "outside log mass")
        obj._outside_logmass.setflags(write=False)
        _checked(np.array([obj.protection_direction_squared,
                           obj.ce_curvature_upper_sum]), "ray curvature totals")
        return obj

    def sums(self, alpha):
        """Return unnormalized local scalar sums for one common alpha."""
        alpha = _scalar(alpha, "alpha")
        with np.errstate(over="raise", invalid="raise", divide="raise"):
            if self.n:
                selected = self._selected_base + alpha * self._projected_direction
                peak = np.maximum(selected.max(axis=1), self._outside_logmass)
                selected_mass = np.exp(selected - peak[:, None])
                tail_mass = np.exp(self._outside_logmass - peak)
                total_mass = selected_mass.sum(axis=1) + tail_mass
                probs = selected_mass / total_mass[:, None]
                tail_prob = tail_mass / total_mass
                target = self._target_base + alpha * self._target_direction
                ce_value = float(((peak - target) + np.log(total_mass)).sum())
                mean = (probs * self._projected_direction).sum(axis=1)
                ce_derivative = float((mean - self._target_direction).sum())
                centered = self._projected_direction - mean[:, None]
                ce_curvature = float(((probs * centered * centered).sum(axis=1)
                                      + tail_prob * mean * mean).sum())
            else:
                ce_value = ce_derivative = ce_curvature = 0.0
            if self.ray.zero_base:
                scaled_norm = alpha * math.sqrt(self.protection_direction_squared)
                protection_half_squared = 0.5 * scaled_norm * scaled_norm
                protection_derivative = alpha * self.protection_direction_squared
            else:
                protected = self._protected_base + alpha * self._protected_direction
                protection_half_squared = 0.5 * float(np.sum(protected * protected))
                protection_derivative = float(np.sum(protected * self._protected_direction))
        values = np.array([ce_value, ce_derivative, ce_curvature,
                           protection_half_squared, protection_derivative,
                           self.protection_direction_squared])
        _checked(values, "cell scalar sums")
        return RayCellSums(self.n, self.m, *map(float, values))


@dataclass(frozen=True)
class RayEvaluation:
    value: float
    derivative: float
    curvature: float
    local: tuple


class RayObjective:
    """Globally normalized fixed-representation objective on one shared ray."""

    def __init__(self, cells, beta, ridge):
        self.cells = tuple(cells)
        if not self.cells or not all(isinstance(cell, RayCell) for cell in self.cells):
            raise ValueError("at least one RayCell required")
        self.beta = _scalar(beta, "beta")
        self.ridge = _scalar(ridge, "ridge")
        if self.beta < 0.0 or self.ridge <= 0.0:
            raise ValueError("beta >= 0 and ridge > 0 required")
        self.ray = self.cells[0].ray
        vocabulary = self.cells[0].vocabulary
        if any(not self.ray.agrees_with(cell.ray) or cell.vocabulary != vocabulary
               for cell in self.cells):
            raise ValueError("owners must share the same ray and complete vocabulary")
        self.N = sum(cell.n for cell in self.cells)
        self.M = sum(cell.m for cell in self.cells)
        if self.N <= 0 or (self.beta > 0.0 and self.M <= 0):
            raise ValueError("positive global training count and, when beta > 0, protection count required")
        protection_curvature = (self.beta * math.fsum(
            cell.protection_direction_squared for cell in self.cells) / self.M
            if self.beta > 0.0 else 0.0)
        self.curvature_lower = (self.ridge * self.ray.direction_squared
                                + protection_curvature)
        self.curvature_upper = (self.curvature_lower
            + math.fsum(cell.ce_curvature_upper_sum for cell in self.cells) / self.N)
        _checked(np.array([self.curvature_lower, self.curvature_upper]), "global curvature bounds")
        if not self.ray.is_constant and self.curvature_lower <= 0.0:
            raise FloatingPointError("positive ray curvature underflowed")

    def evaluate(self, alpha):
        alpha = _scalar(alpha, "alpha")
        local = tuple(cell.sums(alpha) for cell in self.cells)
        with np.errstate(over="raise", invalid="raise", divide="raise"):
            if self.ray.is_constant:
                ridge_value = 0.5 * self.ridge * float(np.sum(self.ray.base * self.ray.base))
                ridge_derivative = 0.0
            elif self.ray.zero_base:
                ridge_value = 0.5 * self.ridge * alpha * alpha * self.ray.direction_squared
                ridge_derivative = self.ridge * alpha * self.ray.direction_squared
            else:
                delta = self.ray.base + alpha * self.ray.direction
                ridge_value = 0.5 * self.ridge * float(np.sum(delta * delta))
                ridge_derivative = self.ridge * float(np.sum(delta * self.ray.direction))
            protection_value = protection_derivative = protection_curvature = 0.0
            if self.beta > 0.0:
                protection_value = self.beta * math.fsum(
                    item.protection_half_squared_sum for item in local) / self.M
                protection_derivative = self.beta * math.fsum(
                    item.protection_derivative_sum for item in local) / self.M
                protection_curvature = self.beta * math.fsum(
                    item.protection_curvature_sum for item in local) / self.M
            value = math.fsum(item.ce_value_sum for item in local) / self.N + protection_value + ridge_value
            derivative = (math.fsum(item.ce_derivative_sum for item in local) / self.N
                          + protection_derivative + ridge_derivative)
            curvature = (math.fsum(item.ce_curvature_sum for item in local) / self.N
                         + protection_curvature + self.ridge * self.ray.direction_squared)
        _checked(np.array([value, derivative, curvature]), "global scalar evaluation")
        return RayEvaluation(float(value), float(derivative), float(curvature), local)


def interval_gap_bound(alpha, derivative, lower, upper, curvature_lower):
    """Strong-convexity gap, including constrained nonzero-gradient optima.

    Exact formula: max over s in [lower-alpha, upper-alpha] of
    -derivative*s - curvature_lower*s*s/2. Returned arithmetic is diagnostic.
    """
    alpha = _scalar(alpha, "alpha")
    derivative = _scalar(derivative, "derivative")
    lower = _scalar(lower, "lower")
    upper = _scalar(upper, "upper")
    curvature_lower = _scalar(curvature_lower, "curvature_lower")
    if lower > upper or not lower <= alpha <= upper or curvature_lower <= 0.0:
        raise ValueError("a feasible alpha and positive curvature are required")
    if derivative == 0.0:
        return 0.0
    distance = alpha - lower if derivative > 0.0 else upper - alpha
    if not math.isfinite(distance):
        raise ValueError("interval displacement exceeds finite arithmetic")
    if distance == 0.0:
        return 0.0
    magnitude = np.longdouble(abs(derivative))
    curvature = np.longdouble(curvature_lower)
    step = min(np.longdouble(distance), magnitude / curvature)
    value = magnitude * step - np.longdouble(0.5) * curvature * step * step
    result = float(value)
    if not math.isfinite(result) or result < 0.0:
        raise FloatingPointError("invalid interval gap diagnostic")
    return result


def interval_gap_with_derivative_uncertainty(alpha, derivative_lower, derivative_upper,
                                            lower, upper, curvature_lower):
    """Envelope conditional on an externally justified derivative interval."""
    derivative_lower = _scalar(derivative_lower, "derivative_lower")
    derivative_upper = _scalar(derivative_upper, "derivative_upper")
    if derivative_lower > derivative_upper:
        raise ValueError("reversed derivative interval")
    return max(interval_gap_bound(alpha, derivative_lower, lower, upper, curvature_lower),
               interval_gap_bound(alpha, derivative_upper, lower, upper, curvature_lower))


@dataclass(frozen=True)
class RayMinimum:
    alpha: float
    value: float
    derivative: float
    gap_upper_diagnostic: float
    bracket_lower: float
    bracket_upper: float
    evaluations: int
    iterations: int
    termination: str
    numerical_converged: bool
    numerical_semantics: str = NUMERICAL_SEMANTICS


def minimize_ray(objective, lower=0.0, upper=1.0, x_tolerance=1e-12,
                 gap_tolerance=1e-12, max_iterations=100):
    """Monotone-derivative bisection on a supplied preservation interval.

    The interval must already refer to this exact ray and constraint set.
    Endpoint signs and stopping quantities remain floating-point diagnostics.
    """
    if not isinstance(objective, RayObjective):
        raise TypeError("objective must be a RayObjective")
    lower = _scalar(lower, "lower")
    upper = _scalar(upper, "upper")
    x_tolerance = _scalar(x_tolerance, "x_tolerance")
    gap_tolerance = _scalar(gap_tolerance, "gap_tolerance")
    if lower > upper or not math.isfinite(upper - lower):
        raise ValueError("a nonempty interval with finite width is required")
    if x_tolerance < 0.0 or gap_tolerance < 0.0:
        raise ValueError("tolerances must be nonnegative")
    if isinstance(max_iterations, bool) or not isinstance(max_iterations, (int, np.integer)) or max_iterations < 1:
        raise ValueError("max_iterations must be a positive integer")
    count = 0

    def evaluate(alpha):
        nonlocal count
        count += 1
        return objective.evaluate(alpha)

    def result(alpha, ev, lo, hi, iterations, termination, converged, gap=None):
        if gap is None:
            gap = interval_gap_bound(alpha, ev.derivative, lower, upper,
                                     objective.curvature_lower)
        return RayMinimum(float(alpha), ev.value, ev.derivative, float(gap),
                          float(lo), float(hi), count, iterations, termination, converged)

    if objective.ray.is_constant:
        alpha = min(max(0.0, lower), upper)
        return result(alpha, evaluate(alpha), lower, upper, 0, "constant_ray", True, 0.0)
    low_eval = evaluate(lower)
    if lower == upper:
        return result(lower, low_eval, lower, upper, 0, "singleton_interval", True, 0.0)
    if low_eval.derivative >= 0.0:
        return result(lower, low_eval, lower, lower, 0, "lower_endpoint_kkt", True, 0.0)
    high_eval = evaluate(upper)
    if high_eval.derivative <= 0.0:
        return result(upper, high_eval, upper, upper, 0, "upper_endpoint_kkt", True, 0.0)
    lo, hi = lower, upper
    alpha, ev = lower, low_eval
    for iteration in range(1, max_iterations + 1):
        midpoint = 0.5 * lo + 0.5 * hi
        if midpoint == lo or midpoint == hi:
            alpha, ev = min([(lo, low_eval), (hi, high_eval)], key=lambda item: item[1].value)
            return result(alpha, ev, lo, hi, iteration - 1, "floating_point_stagnation", False)
        alpha, ev = midpoint, evaluate(midpoint)
        gap = interval_gap_bound(alpha, ev.derivative, lower, upper,
                                 objective.curvature_lower)
        if gap <= gap_tolerance:
            return result(alpha, ev, lo, hi, iteration, "gap_tolerance", True, gap)
        if hi - lo <= x_tolerance:
            return result(alpha, ev, lo, hi, iteration, "interval_tolerance", True, gap)
        if ev.derivative < 0.0:
            lo, low_eval = alpha, ev
        else:
            hi, high_eval = alpha, ev
    return result(alpha, ev, lo, hi, max_iterations, "iteration_limit", False)
