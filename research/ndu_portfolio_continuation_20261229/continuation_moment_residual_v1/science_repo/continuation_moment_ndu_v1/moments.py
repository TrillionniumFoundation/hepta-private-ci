"""Exact moment-set feasibility and directed extrema, with no statistical inference."""
from dataclasses import dataclass
from fractions import Fraction
from finite_census_interval_v2 import interval_fixed as f, elementary as e
from .types import (MomentBox, DeterministicFee, UnknownInput, EmptyMomentSet,
                    bounded_fraction, ratio_record)
from .work import invoke


@dataclass(frozen=True)
class PreparedMoments:
    a: Fraction
    b: Fraction
    c2: Fraction
    d2: Fraction
    B: Fraction
    rational_lower: bool

    def record(self):
        return {"a": ratio_record(self.a), "b": ratio_record(self.b),
            "c2": ratio_record(self.c2), "d2": ratio_record(self.d2),
            "B": ratio_record(self.B),
            "A": {"kind": "rational", "value": ratio_record(self.a)}
                if self.rational_lower else
                {"kind": "negative_square_root", "radicand": ratio_record(self.d2)}}


@dataclass(frozen=True)
class Backup:
    value: f.Interval
    phi_min: f.Interval
    phi_max: f.Interval
    rhs: f.Interval
    moments: PreparedMoments
    fee: tuple

    def record(self):
        return {"value": self.value.record(), "phi_min": self.phi_min.record(),
            "phi_max": self.phi_max.record(), "rhs": self.rhs.record(),
            "moment_set": self.moments.record(),
            "deterministic_fee": [ratio_record(x) for x in self.fee]}


def prepare_moments(box, attempt):
    attempt.tick("moment_boxes")
    if box is None:
        raise UnknownInput("unknown continuation moments")
    if type(box) is not MomentBox:
        raise TypeError("nominal MomentBox required")
    raw = tuple(bounded_fraction(x, attempt, "moment endpoint") for x in
        (box.mean_lower, box.mean_upper, box.second_lower, box.second_upper))
    if raw[0] > raw[1] or raw[2] > raw[3]:
        raise ValueError("ordered raw moment intervals required")
    a, b = max(Fraction(-4), raw[0]), min(Fraction(0), raw[1])
    c2, d2 = max(Fraction(0), raw[2]), min(Fraction(16), raw[3])
    attempt.tick("feasibility_checks")
    if a > b or c2 > d2:
        raise EmptyMomentSet("moment rectangle misses the basic support box")
    B = min(b, -c2 / 4)
    if a > B or B * B > d2:
        raise EmptyMomentSet("moment rectangle misses the feasible moment set")
    return PreparedMoments(a, b, c2, d2, B, a * a <= d2)


def prepare_fee(fee, attempt):
    if fee is None:
        raise UnknownInput("unknown deterministic fee")
    if type(fee) is not DeterministicFee:
        raise TypeError("nominal deterministic fee interval required")
    lo = bounded_fraction(fee.lower, attempt, "fee lower")
    hi = bounded_fraction(fee.upper, attempt, "fee upper")
    if lo > hi:
        raise ValueError("ordered raw fee interval required")
    lo, hi = max(Fraction(0), lo), min(Fraction(1, 32), hi)
    if lo > hi:
        raise ValueError("deterministic fee interval misses [0,1/32]")
    return lo, hi


def _fixed(value):
    return f.rational(value.numerator, value.denominator)


def _sqrt(value, attempt):
    attempt.tick("square_root_entries")
    result = f.sqrt_bounds(_fixed(value))
    attempt.checkpoint()
    return result


def _phi(mean, second, attempt):
    variance = second - mean * mean
    if variance < 0:
        raise ArithmeticError("exact feasible variance became negative")
    return f.sub(_fixed(mean), f.mul(f.BETA, f.sub(_sqrt(1 + variance, attempt), f.ONE)))


def enclose_prepared(domain, fee, attempt):
    """Private: callers validate the whole input before entering arithmetic."""
    attempt.checkpoint("outward_backup")
    support = f.Interval(-4 * f.SCALE, 0)
    attempt.tick("risk_values")
    if domain.rational_lower:
        lower = _phi(domain.a, min(domain.d2, -4 * domain.a), attempt)
    else:
        lower = f.neg(_sqrt(domain.d2, attempt))
    lower = f.intersect(lower, support)
    attempt.tick("risk_values")
    upper = _phi(domain.B, max(domain.c2, domain.B * domain.B), attempt)
    upper = f.intersect(upper, support)
    fee_lo, fee_hi = _fixed(fee[0]), _fixed(fee[1])
    rhs = f.Interval(lower.lo - fee_hi.hi, upper.hi - fee_lo.lo)
    attempt.tick("inverse_entries")
    value = f.intersect(e.inverse(rhs), support)
    attempt.checkpoint()
    attempt.tick("completed_actions")
    return Backup(value, lower, upper, rhs, domain, fee)


def backup(box, fee, attempt):
    def body(active):
        domain = prepare_moments(box, active)
        charge = prepare_fee(fee, active)
        result = enclose_prepared(domain, charge, active)
        return {"schema": "hepta.continuation-moment-backup.v1", "backup": result.record(),
            "profile_words": dict(f.PROFILE_WORDS), "natural_population_coverage": None,
            "actual_host_fee": None, "authority": "DENY_ALL"}
    return invoke("moment_backup", attempt, body)
