"""Sharp extrema on the validated finite child moment hull, for the fixed M4 profile."""
from dataclasses import dataclass
from fractions import Fraction
from finite_census_interval_v2 import interval_fixed as f, elementary as e
from .types import ratio_record
from .moments import PreparedMoments, _fixed, _phi
from .finite_child_support import require_child_moment_compatibility


@dataclass(frozen=True)
class PreparedFiniteMoments:
    rectangle: PreparedMoments
    child_critics: tuple
    minimum_mean: Fraction
    maximum_mean: Fraction
    second_at_phi_min: Fraction
    second_at_phi_max: Fraction

    def record(self):
        return {"schema": "hepta.finite-child-moment-extrema.v1",
            "supplied_continuous_rectangle": self.rectangle.record(),
            "ordered_child_critics": [ratio_record(x) for x in self.child_critics],
            "minimum_mean": ratio_record(self.minimum_mean),
            "maximum_mean": ratio_record(self.maximum_mean),
            "second_at_phi_min": ratio_record(self.second_at_phi_min),
            "second_at_phi_max": ratio_record(self.second_at_phi_max),
            "unknown_probabilities_identified": False}


def prepare_finite(domain, child_critics, attempt):
    """Private: inputs come from original prepare_moments and skeleton validation."""
    if type(domain) is not PreparedMoments:
        raise TypeError("original prepared moment rectangle required")
    upper_mean, upper_second = require_child_moment_compatibility(domain, child_critics, attempt)
    points = sorted(set(child_critics))
    if len(points) == 1:
        lower_mean, lower_second = upper_mean, upper_second
    else:
        lower_mean = None
        for left, right in zip(points, points[1:]):
            attempt.tick("finite_extrema_segments")
            slope = left + right
            if slope >= 0:
                raise ArithmeticError("distinct validated nonpositive children required")
            candidate = max(domain.a, left, (domain.d2 + left * right) / slope)
            if candidate <= min(upper_mean, right):
                lower_mean = candidate
                break
        if lower_mean is None:
            raise ArithmeticError("compatible finite moment hull has no first feasible segment")
        lower_second = min(domain.d2,
            (points[0] + points[-1]) * lower_mean - points[0] * points[-1])
    if (lower_mean > upper_mean or lower_second < lower_mean * lower_mean
            or upper_second < upper_mean * upper_mean):
        raise ArithmeticError("finite extrema are not ordered feasible moments")
    attempt.checkpoint()
    return PreparedFiniteMoments(domain, child_critics, lower_mean, upper_mean,
                                 lower_second, upper_second)


@dataclass(frozen=True)
class FiniteBackup:
    value: f.Interval
    phi_min: f.Interval
    phi_max: f.Interval
    rhs: f.Interval
    moments: PreparedFiniteMoments
    fee: tuple

    def record(self):
        return {"schema": "hepta.finite-child-backup-value.v1",
            "value": self.value.record(), "phi_min": self.phi_min.record(),
            "phi_max": self.phi_max.record(), "rhs": self.rhs.record(),
            "finite_moment_set": self.moments.record(),
            "deterministic_fee": [ratio_record(x) for x in self.fee]}


def enclose_finite(domain, fee, attempt):
    """Private: exact finite geometry followed by the original directed arithmetic."""
    if type(domain) is not PreparedFiniteMoments:
        raise TypeError("validated finite moment extrema required")
    if not 0 <= f.BETA.lo <= f.BETA.hi or 4 * f.BETA.hi >= f.SCALE:
        raise ArithmeticError("finite monotonicity requires the original nonnegative beta M4 profile")
    attempt.checkpoint("outward_backup")
    support = f.Interval(-4 * f.SCALE, 0)
    attempt.tick("risk_values")
    lower = f.intersect(_phi(domain.minimum_mean, domain.second_at_phi_min, attempt), support)
    attempt.tick("risk_values")
    upper = f.intersect(_phi(domain.maximum_mean, domain.second_at_phi_max, attempt), support)
    fee_lo, fee_hi = _fixed(fee[0]), _fixed(fee[1])
    rhs = f.Interval(lower.lo - fee_hi.hi, upper.hi - fee_lo.lo)
    attempt.tick("inverse_entries")
    value = f.intersect(e.inverse(rhs), support)
    attempt.checkpoint()
    attempt.tick("completed_actions")
    return FiniteBackup(value, lower, upper, rhs, domain, fee)
