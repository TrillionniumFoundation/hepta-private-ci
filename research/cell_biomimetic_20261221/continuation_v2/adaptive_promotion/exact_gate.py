"""Exact fixed-batch promotion arithmetic, without sampler or owner authority.

Caller must freeze candidates, bounds, thresholds, batch size and metric weights
before independent confirmation data. This function cannot establish those facts
or prevent resetting an external attempt ledger.
"""

from fractions import Fraction
from functools import lru_cache

TERMS = 32
MAX_INTEGER = (1 << 63) - 1


def integer(value, name, minimum=0, maximum=MAX_INTEGER):
    if type(value) is not int or not minimum <= value <= maximum:
        raise ValueError(name + " must be a strict bounded integer")
    return value


def probability(numerator, denominator, name):
    integer(numerator, name + " numerator", 1)
    integer(denominator, name + " denominator", 1)
    result = Fraction(numerator, denominator)
    if not 0 < result < 1:
        raise ValueError(name + " must be strictly between zero and one")
    return result


def allocation(delta, attempt, weights):
    if type(delta) is not Fraction or not 0 < delta < 1:
        raise ValueError("delta must be a proper Fraction")
    integer(attempt, "attempt", 1, 1_000_000)
    if (type(weights) is not tuple or not 1 <= len(weights) <= 32
            or any(type(w) is not Fraction or not 0 < w <= 1 for w in weights)
            or sum(weights) > 1):
        raise ValueError("fixed positive metric weights must sum to at most one")
    return tuple(delta * w / (attempt * (attempt + 1)) for w in weights)


@lru_cache(maxsize=512)
def _log_interval_checked(value):
    def series(argument):
        z = (argument - 1) / (argument + 1)
        power, total = z, Fraction(0)
        for index in range(TERMS):
            total += 2 * power / (2 * index + 1)
            power *= z * z
        tail = 2 * power / ((2 * TERMS + 1) * (1 - z * z))
        return total, total + tail

    exponent = max(0, value.numerator.bit_length() - value.denominator.bit_length())
    while Fraction(1 << exponent) > value:
        exponent -= 1
    while Fraction(1 << (exponent + 1)) <= value:
        exponent += 1
    mantissa = value / (1 << exponent)
    low, high = series(mantissa)
    low_two, high_two = series(Fraction(2))
    return low + exponent * low_two, high + exponent * high_two


def log_interval(value):
    """Rational lower/upper bounds for ln(value); no floating point decision."""
    if (type(value) is not Fraction or value < 1
            or max(value.numerator.bit_length(), value.denominator.bit_length()) > 256):
        raise ValueError("bounded rational log argument at least one required")
    return _log_interval_checked(value)


def lower_gate(samples_q, *, bound_q, threshold_q, expected_count, alpha):
    """Test mean > threshold for one predeclared complete batch and fixed alpha."""
    integer(bound_q, "bound_q", 1)
    integer(threshold_q, "threshold_q", -bound_q, bound_q)
    integer(expected_count, "expected_count", 1, 1_000_000)
    if (type(samples_q) is not tuple or len(samples_q) != expected_count
            or any(type(x) is not int or abs(x) > bound_q for x in samples_q)):
        raise ValueError("complete fixed batch of bounded strict integer scores required")
    if type(alpha) is not Fraction or not 0 < alpha < 1:
        raise ValueError("alpha must be a proper Fraction")
    _, log_upper = log_interval(1 / alpha)
    mean_q = Fraction(sum(samples_q), expected_count)
    gap_q = mean_q - threshold_q
    left = expected_count * gap_q * gap_q
    right = 2 * bound_q * bound_q * log_upper
    accepted = gap_q > 0 and left > right
    return dict(passed=accepted, count=expected_count, mean_q=mean_q,
                threshold_q=threshold_q, bound_q=bound_q, alpha=alpha,
                gap_q=gap_q, square_left=left, square_right_upper=right,
                log_upper=log_upper,
                scope="bounded score rule only; sampling and owner authority are external")


def encode(value):
    if type(value) is Fraction:
        return [value.numerator, value.denominator]
    if type(value) is dict:
        return {key: encode(item) for key, item in value.items()}
    if type(value) in (tuple, list):
        return [encode(item) for item in value]
    return value
