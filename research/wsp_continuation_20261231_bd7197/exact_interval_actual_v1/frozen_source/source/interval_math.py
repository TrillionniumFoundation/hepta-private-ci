"""Exact dyadic points and conditional IEEE-754 binary64 output intervals.
No numerical library, model, original score, or host floating arithmetic is used here.
"""
from fractions import Fraction
from consumer_io import need

U_ALL = Fraction(1, 1 << 52)
U_RNE = Fraction(1, 1 << 53)
G_ALL = 99 * U_ALL / (1 - 99 * U_ALL)
G_RNE = 99 * U_RNE / (1 - 99 * U_RNE)
TINY = Fraction(196, 1 << 1074)
A_LIMIT = Fraction(1 << 900)
MAX_BITS = 4096

def add(counts, key, n=1):
    counts[key] = counts.get(key, 0) + n

def bounded(q):
    need(type(q) is Fraction and q.numerator.bit_length() <= MAX_BITS
         and q.denominator.bit_length() <= MAX_BITS, "EXACT_RATIONAL_BIT_BOUND")
    return q

def rational(q):
    bounded(q)
    return {"numerator": str(q.numerator), "denominator": str(q.denominator)}

def decode_word(bits, width):
    need(type(bits) is int and width in (32, 64) and 0 <= bits < (1 << width),
         "FLOAT_WORD_DOMAIN")
    m, e, bias = (23, 8, 127) if width == 32 else (52, 11, 1023)
    exponent = (bits >> m) & ((1 << e) - 1)
    mantissa = bits & ((1 << m) - 1)
    need(exponent != (1 << e) - 1, "FINITE_FLOAT_WORD_REQUIRED")
    power = 1 - bias - m if exponent == 0 else exponent - bias - m
    if exponent:
        mantissa |= 1 << m
    if bits >> (width - 1):
        mantissa = -mantissa
    q = Fraction(mantissa << max(power, 0), 1 << max(-power, 0))
    return bounded(q)

def dyadic_power(q):
    need(q != 0, "NONZERO_GRID_TERM")
    a = abs(q.numerator)
    trailing = (a & -a).bit_length() - 1
    den = q.denominator
    need(den & (den - 1) == 0, "DYADIC_PRODUCT")
    return trailing - (den.bit_length() - 1)

def certificate(h, field, guard, counts):
    """Two exact 48-term rows, then one exact difference; no reduced-row shortcut."""
    need(len(h) == 48 and len(field) == 96, "FIXED_POINT_SHAPE")
    add(counts, "new_exact_score_entered")
    rows = []
    absolute = Fraction(0)
    minimum_grid_power = None
    for row in range(2):
        acc = None
        for j in range(48):
            if j % 8 == 0:
                guard()
            p = bounded(h[j] * field[row * 48 + j])
            add(counts, "exact_point_product_returned")
            absolute = bounded(absolute + abs(p))
            add(counts, "absolute_scale_accumulations")
            if p:
                k = dyadic_power(p)
                minimum_grid_power = k if minimum_grid_power is None else min(k, minimum_grid_power)
            if acc is None:
                acc = p
            else:
                acc = bounded(acc + p)
                add(counts, "exact_row_sum_additions")
        rows.append(acc)
        add(counts, "exact_row_dot_returned")
    score = bounded(rows[1] - rows[0])
    add(counts, "exact_final_subtractions")
    # An explicit sufficient domain, not a claim that every finite input is safe.
    finite_range_proved = absolute <= A_LIMIT
    grid_proved = minimum_grid_power is None or minimum_grid_power >= -1022
    if not finite_range_proved:
        mode, radius, low, high, action = "UNSUPPORTED_OVERFLOW_DOMAIN", None, None, None, None
        add(counts, "unsupported_overflow_domain")
    else:
        if grid_proved:
            mode = "ALL_FOUR_STANDARD_ROUNDING_MODES_CONDITIONAL"
            radius = bounded(G_ALL * absolute)
            add(counts, "four_mode_nonunderflow_certificates")
        else:
            mode = "RNE_ONLY_WITH_GRADUAL_UNDERFLOW_CONDITIONAL"
            radius = bounded(G_RNE * absolute + TINY)
            add(counts, "rne_only_underflow_certificates")
        low, high = bounded(score - radius), bounded(score + radius)
        action = 1 if low > 0 else -1 if high < 0 else None
        add(counts, "interval_radius_evaluations")
        add(counts, "interval_endpoint_evaluations", 2)
        add(counts, "strict_positive_certificates" if action == 1 else
            "strict_negative_certificates" if action == -1 else "zero_containing_unknown")
    result = {
        "exact_score": rational(score),
        "absolute_product_scale": rational(absolute),
        "minimum_nonzero_product_grid_power": minimum_grid_power,
        "range_sufficient_bound_2pow900": finite_range_proved,
        "grid_minimum_normal_sufficient_condition": grid_proved,
        "rounding_scope": mode,
        "radius": rational(radius) if radius is not None else None,
        "low": rational(low) if low is not None else None,
        "high": rational(high) if high is not None else None,
        "certified_action": action,
        "zero_policy": "Any interval containing zero is unknown, including [0,0].",
        "actual_numpy_score_observed": False
    }
    add(counts, "new_exact_score_returned")
    return result
