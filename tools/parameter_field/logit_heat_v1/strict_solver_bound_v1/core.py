"""Integer outward bounds for a fixed Q24 softmax objective gradient."""
from fractions import Fraction
import time

BITS = 160
SCALE = 1 << BITS
GATE_SCALE = 1 << 24
TAYLOR_TERMS = 32


def ceil_div(numerator, denominator):
    if denominator <= 0:
        raise ValueError("positive denominator required")
    return -((-numerator) // denominator)


def negative_exp_bounds(numerator, denominator):
    """Return integer lo,hi enclosing SCALE*exp(-numerator/denominator)."""
    if not isinstance(numerator, int) or not isinstance(denominator, int):
        raise TypeError("integer fraction required")
    if denominator <= 0 or numerator < 0 or numerator > 1024 * denominator:
        raise ValueError("domain is 0 <= x <= 1024")
    if numerator == 0:
        return SCALE, SCALE
    squarings = 0
    reduced_denominator = denominator
    while 8 * numerator > reduced_denominator:
        reduced_denominator *= 2
        squarings += 1
    term_lo = term_hi = SCALE
    positive_lo = positive_hi = SCALE
    for k in range(1, TAYLOR_TERMS + 1):
        divisor = reduced_denominator * k
        term_lo = term_lo * numerator // divisor
        term_hi = ceil_div(term_hi * numerator, divisor)
        positive_lo += term_lo
        positive_hi += term_hi
    next_hi = ceil_div(term_hi * numerator,
                       reduced_denominator * (TAYLOR_TERMS + 1))
    tail_denominator = reduced_denominator * (TAYLOR_TERMS + 2)
    tail_hi = ceil_div(next_hi * tail_denominator,
                       tail_denominator - numerator)
    positive_hi += tail_hi
    lo = SCALE * SCALE // positive_hi
    hi = ceil_div(SCALE * SCALE, positive_lo)
    for _ in range(squarings):
        lo = lo * lo // SCALE
        hi = ceil_div(hi * hi, SCALE)
    return lo, min(hi, SCALE)


def _exact_coefficients(coefficients):
    ratios = [[float(value).as_integer_ratio() for value in row]
              for row in coefficients]
    common = max(den for row in ratios for _, den in row)
    if any(common % den for row in ratios for _, den in row):
        raise ValueError("coefficients must be dyadic")
    integers = [[num * (common // den) for num, den in row] for row in ratios]
    return integers, common


def gradient_bounds(gates, labels, coefficients, deadline=None):
    """Exact-real objective uses Q24 gates and stored binary64 B as dyadics."""
    rows, features = gates.shape
    if rows < 1 or coefficients.shape[0] != features or labels.shape != (rows,):
        raise ValueError("shape mismatch")
    classes = coefficients.shape[1]
    if classes < 2:
        raise ValueError("at least two classes required")
    integers, coefficient_denominator = _exact_coefficients(coefficients)
    logit_denominator = coefficient_denominator * GATE_SCALE
    sums_lo = [[0] * classes for _ in range(features)]
    sums_hi = [[0] * classes for _ in range(features)]
    maximum_logit_range = Fraction(0)
    for row in range(rows):
        if deadline is not None and time.monotonic() > deadline:
            raise TimeoutError("strict gradient wall budget")
        units = [int(value) for value in gates[row]]
        label = int(labels[row])
        if min(units) < 0 or sum(units) != GATE_SCALE or not 0 <= label < classes:
            raise ValueError("Q24 nonnegative partition and valid label required")
        logits = [sum(units[k] * integers[k][j] for k in range(features))
                  for j in range(classes)]
        maximum = max(logits)
        maximum_logit_range = max(maximum_logit_range,
                                  Fraction(maximum - min(logits), logit_denominator))
        exponentials = [negative_exp_bounds(maximum - value, logit_denominator)
                        for value in logits]
        total_lo = sum(pair[0] for pair in exponentials)
        total_hi = sum(pair[1] for pair in exponentials)
        if total_lo < SCALE:
            raise ArithmeticError("max-shifted normalizer lower bound")
        for j, (exp_lo, exp_hi) in enumerate(exponentials):
            probability_lo = exp_lo * SCALE // total_hi
            probability_hi = min(SCALE, ceil_div(exp_hi * SCALE, total_lo))
            if j == label:
                probability_lo -= SCALE
                probability_hi -= SCALE
            for k, unit in enumerate(units):
                sums_lo[k][j] += unit * probability_lo
                sums_hi[k][j] += unit * probability_hi
    lower = []
    upper = []
    for k in range(features):
        for j in range(classes):
            regularizer_sum = Fraction(integers[k][j], coefficient_denominator)
            lower.append((Fraction(sums_lo[k][j], SCALE * GATE_SCALE) + regularizer_sum) / rows)
            upper.append((Fraction(sums_hi[k][j], SCALE * GATE_SCALE) + regularizer_sum) / rows)
    norm_squared_upper = sum(max(abs(lo), abs(hi)) ** 2 for lo, hi in zip(lower, upper))
    return {
        "lower": lower, "upper": upper,
        "gradient_norm_squared_upper": norm_squared_upper,
        "objective_gap_upper": Fraction(rows, 2) * norm_squared_upper,
        "parameter_distance_squared_upper": rows * rows * norm_squared_upper,
        "maximum_exact_logit_range": maximum_logit_range,
        "rows": rows, "features": features, "classes": classes,
        "exact_dot_products": rows * classes,
    }
