"""Exact rational reference for a predeclared sequential RSI comparison gate.

This computes a conservative statistical inequality from supplied intervals.
It does not authenticate observations, authorize adoption, or execute HIA.
"""
from dataclasses import dataclass
from fractions import Fraction


@dataclass(frozen=True)
class FrozenGate:
    round_index: int
    comparisons: int
    sample_size: int
    alpha: Fraction
    minimum_gain: Fraction

    def validate(self):
        for name in ("round_index", "comparisons", "sample_size"):
            if type(getattr(self, name)) is not int:
                raise ValueError("integer gate identity required")
        if not 1 <= self.round_index <= 65535:
            raise ValueError("round outside this reference interface")
        if not 1 <= self.comparisons <= 64 or not 1 <= self.sample_size <= 1000000:
            raise ValueError("comparison/sample bound")
        if not isinstance(self.alpha, Fraction) or not 0 < self.alpha < 1:
            raise ValueError("exact alpha in (0, 1) required")
        if self.alpha.denominator > 1000000:
            raise ValueError("alpha representation bound")
        if not isinstance(self.minimum_gain, Fraction) or not -1 <= self.minimum_gain <= 1:
            raise ValueError("exact normalized gain in [-1, 1] required")


@dataclass(frozen=True)
class PairedInterval:
    unit_id: str
    lower: Fraction
    upper: Fraction

    def validate(self):
        if (not isinstance(self.unit_id, str) or not self.unit_id
                or len(self.unit_id.encode("utf-8")) > 256):
            raise ValueError("bounded original evaluation-unit identity required")
        if not isinstance(self.lower, Fraction) or not isinstance(self.upper, Fraction):
            raise ValueError("exact interval required")
        if not -1 <= self.lower <= self.upper <= 1:
            raise ValueError("interval outside normalized paired-difference range")


def _atanh_log_interval(z, terms):
    # log((1+z)/(1-z)) = 2 sum z^(2j+1)/(2j+1).
    # Every omitted denominator is at least 2m+1.
    if not 0 <= z <= Fraction(1, 3):
        raise ValueError("series reduction outside its proved interval")
    power = z
    lower = Fraction(0)
    square = z * z
    for j in range(terms):
        lower += 2 * power / (2 * j + 1)
        power *= square
    remainder = 2 * power / ((2 * terms + 1) * (1 - square))
    return lower, lower + remainder


def logarithm_interval(value, terms=24):
    """Rational enclosure, with no floating-point acceptance calculation."""
    if not isinstance(value, Fraction) or value < 1:
        raise ValueError("exact logarithm argument >= 1 required")
    if type(terms) is not int or not 1 <= terms <= 24:
        raise ValueError("series term bound")
    if max(value.numerator.bit_length(), value.denominator.bit_length()) > 64:
        raise ValueError("logarithm input representation bound")
    k = value.numerator.bit_length() - value.denominator.bit_length()
    if value < 2 ** k:
        k -= 1
    y = value / (2 ** k)
    if not 1 <= y < 2 or k < 0:
        raise ValueError("invalid logarithm reduction")
    two_lo, two_hi = _atanh_log_interval(Fraction(1, 3), terms)
    y_lo, y_hi = _atanh_log_interval((y - 1) / (y + 1), terms)
    return k * two_lo + y_lo, k * two_hi + y_hi


def evaluate(gate, intervals):
    """The caller supplies exactly the frozen independent evaluation units.

    Unresolved outcomes may use [-1, 1]; they are never removed or set to zero.
    Unique strings only detect duplicate labels, not hidden dependent episodes.
    """
    gate.validate()
    if len(intervals) != gate.sample_size:
        raise ValueError("the frozen evaluation sample is incomplete")
    seen = set()
    lower_sum = Fraction(0)
    for row in intervals:
        row.validate()
        if row.unit_id in seen:
            raise ValueError("duplicate evaluation unit")
        seen.add(row.unit_id)
        lower_sum += row.lower
    allocation = gate.alpha / (gate.round_index * (gate.round_index + 1) * gate.comparisons)
    log_lower, log_upper = logarithm_interval(1 / allocation)
    mean_lower = lower_sum / gate.sample_size
    gap = mean_lower - gate.minimum_gain
    accepts = gap > 0 and gate.sample_size * gap * gap >= 2 * log_upper
    return {
        "numerical_inequality_accepts": accepts,
        "mean_lower": mean_lower,
        "allocated_one_sided_error": allocation,
        "log_lower": log_lower,
        "log_upper": log_upper,
        "squared_gap_times_n": gate.sample_size * gap * gap if gap > 0 else None,
        "required_squared_gap_times_n_upper": 2 * log_upper,
        "authorizes_adoption": False,
        "observation_identity_or_independence_verified": False,
        "native_hia_executed": False,
    }
