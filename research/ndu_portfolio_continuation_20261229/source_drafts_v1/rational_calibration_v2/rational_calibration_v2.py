"""Exact rational confidence-radius and missing-label geometry; source draft only.

No sampling, prediction, model update, NDU backup, external source authentication,
or checking of the statistical premises occurs in this module.
"""
from dataclasses import dataclass
from fractions import Fraction
from math import gcd, isqrt

MAX_OUTCOMES = 16
MAX_ROWS = (1 << 31) - 1
MAX_CONFIRMED = (1 << 63) - 1
INPUT_BITS = 128
LOG_SERIES_TERMS = 8
RADIUS_BITS = 32


class CalibrationContractError(ValueError):
    pass


def _integer(value, low, high, name):
    if type(value) is not int or not low <= value <= high:
        raise CalibrationContractError(name)
    return value


def _probability(value, name, *, open_interval=False):
    if type(value) is not Fraction:
        raise CalibrationContractError(name + ":EXACT_FRACTION_REQUIRED")
    a, b = value.numerator, value.denominator
    if type(a) is not int or type(b) is not int:
        raise CalibrationContractError(name + ":RANGE_OR_BITS")
    if max(a.bit_length(), b.bit_length()) > INPUT_BITS:
        raise CalibrationContractError(name + ":RANGE_OR_BITS")
    if b <= 0 or not 0 <= a <= b or gcd(a, b) != 1:
        raise CalibrationContractError(name + ":RANGE_OR_BITS")
    if open_interval and not 0 < a < b:
        raise CalibrationContractError(name + ":OPEN_INTERVAL")
    return Fraction(a, b)


def _ceil_log2_ratio(numerator, denominator):
    if numerator <= denominator:
        return 0
    power = max(0, numerator.bit_length() - denominator.bit_length())
    if (denominator << power) < numerator:
        power += 1
    if not numerator <= (denominator << power):
        raise ArithmeticError("LOG2_UPPER")
    if power and not (denominator << (power - 1)) < numerator:
        raise ArithmeticError("LOG2_MINIMAL")
    return power


def _ln2_upper():
    partial = Fraction(0, 1)
    for j in range(LOG_SERIES_TERMS):
        partial += Fraction(2, (2 * j + 1) * 3 ** (2 * j + 1))
    j = LOG_SERIES_TERMS
    tail = Fraction(9, 4 * (2 * j + 1) * 3 ** (2 * j + 1))
    return partial + tail


def _dyadic_sqrt_ceiling(value):
    scale = 1 << RADIUS_BITS
    a = value.numerator << (2 * RADIUS_BITS)
    b = value.denominator
    root = isqrt(a // b)
    if root * root * b < a:
        root += 1
    if root * root * b < a:
        raise ArithmeticError("SQRT_UPPER")
    if root and (root - 1) * (root - 1) * b >= a:
        raise ArithmeticError("SQRT_MINIMAL")
    return Fraction(root, scale)


@dataclass(frozen=True)
class RadiusResult:
    outcomes: int
    declared_rows: int
    confirmed_n: int
    delta: Fraction
    binary_log_ceiling: int | None
    log_upper_bound: Fraction | None
    radius: Fraction
    statistical_premises_verified: bool = False


def confidence_radius(outcomes, declared_rows, confirmed_n, delta):
    """Upper-enclose the Law V2 row-and-visit simultaneous TV radius."""
    k = _integer(outcomes, 1, MAX_OUTCOMES, "OUTCOMES")
    rows = _integer(declared_rows, 1, MAX_ROWS, "ROWS")
    n = _integer(confirmed_n, 0, MAX_CONFIRMED, "CONFIRMED_N")
    delta = _probability(delta, "DELTA", open_interval=True)
    if n == 0:
        return RadiusResult(k, rows, n, delta, None, None, Fraction(1, 1))
    numerator = (1 << k) * rows * n * (n + 1) * delta.denominator
    denominator = delta.numerator
    power = _ceil_log2_ratio(numerator, denominator)
    log_upper = power * _ln2_upper()
    squared = log_upper / (2 * n)
    radius = (Fraction(1, 1) if squared >= 1
              else min(Fraction(1, 1), _dyadic_sqrt_ceiling(squared)))
    return RadiusResult(k, rows, n, delta, power, log_upper, radius)


@dataclass(frozen=True)
class CompletionBound:
    confirmed_n: int
    confirmed_counts: tuple
    prediction: tuple
    epsilon: Fraction
    lower_masses: tuple
    missing_mass: Fraction
    distance_to_completions: Fraction
    prediction_in_neighborhood: bool
    law_error_upper: Fraction
    membership_only_upper: Fraction | None
    true_law_coverage_verified: bool = False


def completion_law_bound(counts, confirmed_n, prediction, epsilon):
    """Geometry conditional on a true-law TV epsilon neighborhood; not calibration."""
    n = _integer(confirmed_n, 0, MAX_CONFIRMED, "CONFIRMED_N")
    if type(counts) is not tuple or not 1 <= len(counts) <= MAX_OUTCOMES:
        raise CalibrationContractError("COUNTS_DIMENSION")
    if type(prediction) is not tuple or len(prediction) != len(counts):
        raise CalibrationContractError("PREDICTION_DIMENSION")
    counts = tuple(_integer(c, 0, n, "COUNT") for c in counts)
    if sum(counts) > n:
        raise CalibrationContractError("COUNTS_EXCEED_CONFIRMED_N")
    q = tuple(_probability(v, "PREDICTION") for v in prediction)
    if sum(q, Fraction(0, 1)) != 1:
        raise CalibrationContractError("PREDICTION_NOT_NORMALIZED")
    epsilon = _probability(epsilon, "EPSILON")
    if n == 0:
        lower = tuple(Fraction(0, 1) for _ in counts)
        missing = Fraction(1, 1)
    else:
        lower = tuple(Fraction(c, n) for c in counts)
        missing = Fraction(n - sum(counts), n)
    distance = sum((max(Fraction(0, 1), low - value)
                    for low, value in zip(lower, q)), Fraction(0, 1))
    inside = distance <= epsilon
    error = min(Fraction(1, 1), epsilon + missing + distance)
    membership = min(Fraction(1, 1), 2 * epsilon + missing) if inside else None
    return CompletionBound(n, counts, q, epsilon, lower, missing, distance,
                           inside, error, membership)
