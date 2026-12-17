"""Exact outward q-interval inputs for the fixed local R21/R20 HIA selectors.

This module creates integer call arguments only. It does not execute HIA, prove
input provenance, supply a Bellman bound, or authorize a downstream logarithm.
All five q entries, including inactive ones, follow the frozen selector domain.
"""

from dataclasses import dataclass
from fractions import Fraction

U16_MAX = 65535
MAX_ENDPOINT_BITS = 4096
MAX_SCALE_BITS = MAX_ENDPOINT_BITS + 16


class QuantizationRangeError(ValueError):
    """The requested common scale cannot encode every endpoint as u16."""


@dataclass(frozen=True)
class QuantizedOddsCalls:
    input_intervals: tuple
    scale: Fraction
    legal_mask: int
    lower_r21_words: tuple
    upper_r20_words: tuple
    lower_endpoint_gaps: tuple
    upper_endpoint_gaps: tuple

    @property
    def quantized_intervals(self):
        return tuple(
            (self.scale * lo, self.scale * hi)
            for lo, hi in zip(self.lower_r21_words[:5], self.upper_r20_words[:5])
        )


def _rational(value, name, max_bits):
    if type(value) is int:
        result = Fraction(value, 1)
    elif type(value) is Fraction:
        result = Fraction(value.numerator, value.denominator)
    else:
        raise TypeError(name + " must be an exact int or Fraction; no float cast")
    if (abs(result.numerator).bit_length() > max_bits
            or result.denominator.bit_length() > max_bits):
        raise ValueError(name + " exceeds the declared rational bit limit")
    return result


def _intervals(values):
    if type(values) not in (tuple, list):
        raise TypeError("intervals must be a tuple or list")
    captured = tuple(values)
    if len(captured) != 5:
        raise ValueError("exactly five intervals are required")
    result = []
    for item in captured:
        if type(item) not in (tuple, list):
            raise TypeError("each interval must be a tuple or list")
        pair = tuple(item)
        if len(pair) != 2:
            raise ValueError("each interval needs exactly two endpoints")
        lo = _rational(pair[0], "lower endpoint", MAX_ENDPOINT_BITS)
        hi = _rational(pair[1], "upper endpoint", MAX_ENDPOINT_BITS)
        if lo < 0 or hi < lo:
            raise ValueError("intervals must satisfy 0 <= lower <= upper")
        result.append((lo, hi))
    return tuple(result)


def covering_scale(intervals):
    """Return max(upper)/65535 exactly; all-zero inputs need explicit scale.

    This helper examines all five entries. It does not ignore inactive actions.
    Its positive return fits MAX_SCALE_BITS and is sufficient for u16 encoding
    when used with the same captured interval values.
    """
    captured = _intervals(intervals)
    maximum = max(hi for _, hi in captured)
    if maximum == 0:
        raise ValueError("all-zero intervals require an explicit positive scale")
    return maximum / U16_MAX


def quantize_intervals(intervals, legal_mask, delta):
    """Package a lower R21 call and upper R20 call at one exact common scale.

    For every legal q_i within the supplied intervals, the mathematical
    conclusion is Delta*T_21(lower) <= T_exp(3)(q) <= Delta*T_20(upper).
    Valid interval provenance, action coverage, utility and fee identity remain
    caller obligations. Returned words are not a bounds-valid flag.
    """
    captured = _intervals(intervals)
    if type(legal_mask) is not int or not 1 <= legal_mask <= 31:
        raise ValueError("legal_mask must be an exact int in [1,31]")
    scale = _rational(delta, "delta", MAX_SCALE_BITS)
    if scale <= 0:
        raise ValueError("delta must be positive")
    lower, upper = [], []
    lower_gaps, upper_gaps = [], []
    for index, (lo, hi) in enumerate(captured):
        a, b = lo / scale, hi / scale
        low_word = a.numerator // a.denominator
        high_word = (b.numerator + b.denominator - 1) // b.denominator
        if not (0 <= low_word <= high_word <= U16_MAX):
            raise QuantizationRangeError(
                "interval %d cannot fit u16 at the requested delta" % index
            )
        lower.append(low_word)
        upper.append(high_word)
        lower_gaps.append(lo - scale * low_word)
        upper_gaps.append(scale * high_word - hi)
    return QuantizedOddsCalls(
        input_intervals=captured,
        scale=scale,
        legal_mask=legal_mask,
        lower_r21_words=tuple(lower) + (legal_mask,),
        upper_r20_words=tuple(upper) + (legal_mask,),
        lower_endpoint_gaps=tuple(lower_gaps),
        upper_endpoint_gaps=tuple(upper_gaps),
    )
