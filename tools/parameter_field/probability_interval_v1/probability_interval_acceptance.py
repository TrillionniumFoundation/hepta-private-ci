"""Bounded exact-rational acceptance for a fixed probability-field gate."""

from fractions import Fraction

MAX_PAIRS = 256
MAX_INPUT_BITS = 512
TERMS = 32
PRECISION = 128
_SCALE = 1 << PRECISION


def _fraction(value, name):
    if isinstance(value, bool) or not isinstance(value, (int, Fraction)):
        raise ValueError(name + " must be an explicit int or Fraction")
    value = Fraction(value)
    if max(value.numerator.bit_length(), value.denominator.bit_length()) > MAX_INPUT_BITS:
        raise ValueError(name + " exceeds the input bit budget")
    return value


def _floor_units(value):
    return (value.numerator * _SCALE) // value.denominator


def _ceil_units(value):
    return -((-value.numerator * _SCALE) // value.denominator)


def _positive_series_units(z):
    """Enclose log((1+z)/(1-z)), for exact rational 0 <= z <= 1/3."""
    if not 0 <= z <= Fraction(1, 3):
        raise ValueError("series argument outside the reduction interval")
    power = z
    square = z * z
    low = high = 0
    for index in range(TERMS):
        term = 2 * power / (2 * index + 1)
        low += _floor_units(term)
        high += _ceil_units(term)
        power *= square
    remainder = 2 * power / ((2 * TERMS + 1) * (1 - square))
    high += _ceil_units(remainder)
    return low, high


_LOG_TWO = _positive_series_units(Fraction(1, 3))


def _log_units(value):
    if value <= 0:
        raise ValueError("log argument must be strictly positive")
    if max(value.numerator.bit_length(), value.denominator.bit_length()) > 2 * MAX_INPUT_BITS + 32:
        raise ValueError("log ratio exceeds the derived bit budget")
    exponent = value.numerator.bit_length() - value.denominator.bit_length()
    factor = Fraction(1 << exponent) if exponent >= 0 else Fraction(1, 1 << -exponent)
    reduced = value / factor
    if reduced < 1:
        exponent -= 1
        reduced *= 2
    if not 1 <= reduced < 2:
        raise ArithmeticError("exact range reduction failed")
    low, high = _positive_series_units((reduced - 1) / (reduced + 1))
    if exponent >= 0:
        low += exponent * _LOG_TWO[0]
        high += exponent * _LOG_TWO[1]
    else:
        low += exponent * _LOG_TWO[1]
        high += exponent * _LOG_TWO[0]
    return low, high


def log_interval(value):
    """Return proven dyadic bounds; accepts no implicit floats."""
    value = _fraction(value, "log input")
    low, high = _log_units(value)
    return Fraction(low, _SCALE), Fraction(high, _SCALE)


def _matrix(value, name, positive):
    if not isinstance(value, (list, tuple)) or not value:
        raise ValueError(name + " must be a nonempty rectangular table")
    width = None
    result = []
    for row in value:
        if not isinstance(row, (list, tuple)) or not row:
            raise ValueError(name + " has an invalid row")
        if width is None:
            width = len(row)
        if len(row) != width or (len(result) + 1) * width > MAX_PAIRS:
            raise ValueError(name + " exceeds shape or pair budget")
        parsed = [_fraction(x, name) for x in row]
        if any(x <= 0 if positive else x < 0 for x in parsed):
            raise ValueError(name + " has an invalid sign")
        result.append(parsed)
    return result


def _bounded_sum(values, name):
    total = Fraction(0)
    for value in values:
        total += value
        if max(total.numerator.bit_length(), total.denominator.bit_length()) > 2 * MAX_INPUT_BITS:
            raise ValueError(name + " exceeds the exact sum bit budget")
    return total


def _rational_record(value):
    value = Fraction(value)
    return {"numerator": str(value.numerator), "denominator": str(value.denominator)}


def check_update(parent, candidate, approximate_counts, count_l1_error=0):
    """Conditionally bound likelihood improvement without fitting a model.

    The caller must establish the true frozen-parent count error bound.
    Output is normalized after p @ A; rows of A are not silently normalized.
    """
    before = _matrix(parent, "parent", True)
    after = _matrix(candidate, "candidate", True)
    counts = _matrix(approximate_counts, "approximate_counts", False)
    shape = (len(before), len(before[0]))
    if any((len(x), len(x[0])) != shape for x in (after, counts)):
        raise ValueError("coefficient and count shapes differ")
    epsilon = _fraction(count_l1_error, "count_l1_error")
    if not 0 <= epsilon <= 2:
        raise ValueError("count L1 error must lie in [0, 2]")
    total = _bounded_sum((x for row in counts for x in row), "count total")
    if abs(total - 1) > epsilon:
        raise ValueError("count total contradicts the claimed normalized-count error")

    sum_before = [_bounded_sum(row, "parent row") for row in before]
    sum_after = [_bounded_sum(row, "candidate row") for row in after]
    normalizer_ratio = max(sum_after) / min(sum_before)
    normalizer_low, normalizer_high = _log_units(normalizer_ratio)
    gain_low_units = 0
    largest_log_magnitude_units = 0
    smallest_ratio = None
    log_calls = 1
    for old_row, new_row, count_row in zip(before, after, counts):
        for old, new, count in zip(old_row, new_row, count_row):
            ratio = new / old
            low, high = _log_units(ratio)
            log_calls += 1
            smallest_ratio = ratio if smallest_ratio is None else min(smallest_ratio, ratio)
            largest_log_magnitude_units = max(
                largest_log_magnitude_units, abs(low), abs(high)
            )
            gain_low_units += _floor_units(count * Fraction(low, _SCALE))

    count_charge_units = _ceil_units(
        epsilon * Fraction(largest_log_magnitude_units, _SCALE)
    )
    nll_gain_low_units = gain_low_units - count_charge_units - normalizer_high
    floor = min(Fraction(1), smallest_ratio / normalizer_ratio)
    if floor <= 0:
        raise ArithmeticError("positive coefficients produced a nonpositive floor")
    return {
        "schema": "pft.probability.bounded-rational-acceptance.v1",
        "rows": shape[0],
        "columns": shape[1],
        "max_pairs": MAX_PAIRS,
        "max_input_bits": MAX_INPUT_BITS,
        "series_terms": TERMS,
        "directed_dyadic_precision_bits": PRECISION,
        "log_calls": log_calls,
        "series_terms_evaluated": log_calls * TERMS,
        "fit_calls": 0,
        "svd_calls": 0,
        "qr_calls": 0,
        "normalized_count_total": _rational_record(total),
        "declared_count_l1_error": _rational_record(epsilon),
        "surrogate_gain_lower": _rational_record(Fraction(gain_low_units, _SCALE)),
        "count_error_charge_upper": _rational_record(Fraction(count_charge_units, _SCALE)),
        "normalizer_charge_lower": _rational_record(Fraction(normalizer_low, _SCALE)),
        "normalizer_charge_upper": _rational_record(Fraction(normalizer_high, _SCALE)),
        "conditional_nll_gain_lower": _rational_record(Fraction(nll_gain_low_units, _SCALE)),
        "conditional_nonincrease_lower_bound_nonnegative": nll_gain_low_units >= 0,
        "all_input_normalized_probability_floor": _rational_record(floor),
        "count_origin_verified": False,
        "declared_count_error_established_by_this_function": False,
        "floating_gate_or_native_execution_verified": False,
        "scope": "ideal common nonnegative normalized gates and the declared true-count L1 bound",
    }

