"""Exact rational enclosures for paired, clipped NDU value differences.

This module computes conditional mathematical bounds. It authenticates no
environment, dataset, policy, cost, model, permission, or useful-work claim.
"""
from dataclasses import dataclass
from fractions import Fraction

F = Fraction


def rational(value):
    if type(value) is not F:
        raise TypeError("an exact Fraction is required")
    return value


@dataclass(frozen=True)
class Interval:
    lo: F
    hi: F

    def __post_init__(self):
        rational(self.lo)
        rational(self.hi)
        if self.lo > self.hi:
            raise ValueError("empty interval")

    def intersect(self, other):
        return Interval(max(self.lo, other.lo), min(self.hi, other.hi))

    def subtract(self, other):
        return Interval(self.lo - other.hi, self.hi - other.lo)


@dataclass(frozen=True)
class ClipProfile:
    magnitude: F
    threshold: Interval
    inverse_slope_lower: F
    inverse_slope_upper: F

    def __post_init__(self):
        for value in (self.magnitude, self.inverse_slope_lower,
                      self.inverse_slope_upper):
            rational(value)
        if (self.magnitude <= 0 or self.threshold.hi >= 0
                or not 0 < self.inverse_slope_lower <= self.inverse_slope_upper):
            raise ValueError("invalid clipped monotone profile")
        if (self.inverse_slope_lower * -self.threshold.hi > self.magnitude
                or self.inverse_slope_upper * -self.threshold.lo < self.magnitude):
            raise ValueError("profile excludes every full-range inverse")

    @classmethod
    def ndu(cls, *, magnitude, rho, lam, threshold):
        """The caller must supply a valid outward interval for h(-M)."""
        for value in (magnitude, rho, lam):
            rational(value)
        if lam < 0 or rho <= lam:
            raise ValueError("rho > lambda >= 0 is required")
        return cls(magnitude, threshold, 1 / (1 + rho),
                   1 / (1 + rho - lam))


def _overlap_extrema(starts, length, threshold):
    """Extrema of interval overlap, evaluated only at piecewise-linear knots."""
    knots = {starts.lo, starts.hi}
    for point in (threshold - length, threshold, -length, F(0)):
        if starts.lo <= point <= starts.hi:
            knots.add(point)
    values = [max(F(0), min(x + length, F(0)) - max(x, threshold))
              for x in knots]
    return min(values), max(values)


def _endpoint_bound(old_argument, delta, profile, *, lower):
    if delta == 0:
        return F(0)
    c, C = profile.inverse_slope_lower, profile.inverse_slope_upper
    if delta > 0:
        threshold = profile.threshold.hi if lower else profile.threshold.lo
        minimum, maximum = _overlap_extrema(old_argument, delta, threshold)
        return c * minimum if lower else C * maximum
    threshold = profile.threshold.lo if lower else profile.threshold.hi
    shifted = Interval(old_argument.lo + delta, old_argument.hi + delta)
    minimum, maximum = _overlap_extrema(shifted, -delta, threshold)
    return -C * maximum if lower else -c * minimum


def paired_backup_gain(old_argument, input_difference, profile):
    """Enclose f(x + d) - f(x), retaining the common unknown x.

    Bounds assume the actual clipped inverse obeys the supplied profile and
    both input intervals contain the actual quantities. No inverse is solved.
    """
    lower = _endpoint_bound(old_argument, input_difference.lo, profile, lower=True)
    upper = _endpoint_bound(old_argument, input_difference.hi, profile, lower=False)
    return Interval(max(-profile.magnitude, lower), min(profile.magnitude, upper))


def ndu_input_difference(child_differences, fee_difference, *,
                         magnitude, beta, kernel_tv):
    """Bound Phi_p1(v1)-c1 - (Phi_p0(v0)-c0).

    All children must cover a common complete outcome space, both child values
    must lie in [-M,0], and TV must bound the actual joint kernels. In particular,
    kernel_tv=0 requires actual common-law evidence; matching labels do not do it.
    """
    for value in (magnitude, beta, kernel_tv):
        rational(value)
    if (magnitude <= 0 or beta < 0 or beta * magnitude > 1
            or not 0 <= kernel_tv <= 1):
        raise ValueError("monotonicity/domain/TV premises are not satisfied")
    if type(child_differences) is not tuple or not 1 <= len(child_differences) <= 4096:
        raise ValueError("a bounded nonempty tuple of child intervals is required")
    domain = Interval(-magnitude, magnitude)
    children = tuple(value.intersect(domain) for value in child_differences)
    transfer = (magnitude + beta * magnitude * magnitude / 2) * kernel_tv
    return Interval(min(value.lo for value in children) - transfer - fee_difference.hi,
                    max(value.hi for value in children) + transfer - fee_difference.lo)


def net_gain(gain, additional_root_cost_difference):
    """Subtract a separately justified additive root cost exactly once.

    State-dependent time, feasibility, risk, or branch costs belong inside the
    joint tree instead. This helper cannot turn those costs into a mean fee.
    """
    return gain.subtract(additional_root_cost_difference)
