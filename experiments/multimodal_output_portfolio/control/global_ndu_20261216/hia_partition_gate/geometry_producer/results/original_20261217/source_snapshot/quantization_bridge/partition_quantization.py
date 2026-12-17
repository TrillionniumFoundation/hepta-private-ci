"""Exact outward conversion for the existing six-u64 HIA partition gate.

The caller establishes sound bounds for one complete continuation class.
This module establishes their representation direction, not their validity.
"""
from dataclasses import dataclass
from fractions import Fraction
import math


U64_MAX = (1 << 64) - 1
MAX_RATIO_BITS = 4096


def _fraction(value, name):
    if type(value) is float:
        if not math.isfinite(value):
            raise ValueError(name + " must be finite")
        result = Fraction.from_float(value)
    elif type(value) in (int, Fraction):
        result = Fraction(value)
    else:
        raise TypeError(name + " must be an exact int, Fraction, or finite float")
    if max(abs(result.numerator).bit_length(), result.denominator.bit_length()) > MAX_RATIO_BITS:
        raise ValueError(name + " exceeds the bounded rational representation")
    return result


def _u64(value, name):
    if type(value) is not int:
        raise TypeError(name + " must be an exact Python int")
    if not 0 <= value <= U64_MAX:
        raise OverflowError(name + " is outside u64")
    return value


def _budget(remaining, reserve, min_refine_cost):
    return tuple(_u64(value, name) for value, name in zip(
        (remaining, reserve, min_refine_cost),
        ("remaining", "reserve", "min_refine_cost"),
    ))


@dataclass(frozen=True, slots=True)
class PartitionBounds:
    source_stop_upper: Fraction
    source_continuation_lower: Fraction
    delta: Fraction
    stop_upper: int
    continuation_lower: int

    def __post_init__(self):
        for name in ("source_stop_upper", "source_continuation_lower", "delta"):
            value = getattr(self, name)
            if type(value) is not Fraction:
                raise TypeError("retained rational fields must be Fraction objects")
            _fraction(value, name)
        upper, lower, delta = self.source_stop_upper, self.source_continuation_lower, self.delta
        if upper <= 0 or lower < 0 or delta <= 0:
            raise ValueError("positive STOP upper/unit and nonnegative continuation lower required")
        su = _u64(self.stop_upper, "stop_upper")
        cl = _u64(self.continuation_lower, "continuation_lower")
        if not (su - 1) * delta < upper <= su * delta:
            raise ValueError("STOP integer is not the exact upward rounding")
        if not cl * delta <= lower < (cl + 1) * delta:
            raise ValueError("continuation integer is not the exact downward rounding")

    def arguments(self, remaining, reserve, min_refine_cost, *, bounds_valid):
        """Return exact Python integers; external soundness is an explicit caller fact."""
        if type(bounds_valid) is not bool:
            raise TypeError("bounds_valid must be an explicit bool supplied by the caller")
        return (*_budget(remaining, reserve, min_refine_cost),
                self.stop_upper, self.continuation_lower, int(bounds_valid))

    def record(self):
        """Decimal strings avoid rounding u64 through a binary64 JSON consumer."""
        return {
            "schema": "hepta.partition-outward-quantization.v1",
            "source_stop_upper": str(self.source_stop_upper),
            "source_continuation_lower": str(self.source_continuation_lower),
            "delta": str(self.delta),
            "stop_upper_u64_decimal": str(self.stop_upper),
            "continuation_lower_u64_decimal": str(self.continuation_lower),
            "external_bound_soundness_established_here": False,
            "native_execution_performed_here": False,
        }


def quantize_bounds(stop_upper, continuation_lower, delta):
    """Quantize represented values using exact arithmetic and a common exact unit.

    A float is its represented binary64 value. Upstream uncertainty and
    floating-point error must already be included in the supplied bounds.
    No clipping, saturation, modulo conversion, or unit change is performed.
    """
    if type(delta) is not Fraction:
        raise TypeError("delta must be an explicit exact Fraction")
    upper = _fraction(stop_upper, "stop_upper")
    lower = _fraction(continuation_lower, "continuation_lower")
    unit = _fraction(delta, "delta")
    if upper <= 0 or lower < 0 or unit <= 0:
        raise ValueError("positive STOP upper/unit and nonnegative continuation lower required")
    stop_ratio, continuation_ratio = upper / unit, lower / unit
    su = -(-stop_ratio.numerator // stop_ratio.denominator)
    cl = continuation_ratio.numerator // continuation_ratio.denominator
    return PartitionBounds(upper, lower, unit,
        _u64(su, "stop_upper"), _u64(cl, "continuation_lower"))


def budget_only_arguments(remaining, reserve, min_refine_cost):
    """Use the gate's budget branches while explicitly withholding quality bounds."""
    return (*_budget(remaining, reserve, min_refine_cost), 0, 0, 0)
