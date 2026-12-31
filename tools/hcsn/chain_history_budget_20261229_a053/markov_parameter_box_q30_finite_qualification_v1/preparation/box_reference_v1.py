"""SOURCE_ONLY independent exact reference; no candidate module or ratio calls."""
from fractions import Fraction

Q = 65536
M = 1073741824
MAX_BITS = 4096
HALF = Fraction(1, 2)


def bounded(value):
    value = Fraction(value)
    if max(abs(value.numerator).bit_length(), value.denominator.bit_length()) > MAX_BITS:
        raise ValueError("reference rational bit cap")
    return value


def parameter(pair):
    if (type(pair) is not list or len(pair) != 2
            or not all(type(v) is int for v in pair) or pair[1] <= 0):
        raise ValueError("exact rational pair required")
    return bounded(Fraction(pair[0], pair[1]))


def initial_weights():
    return HALF, HALF


def advance_weights(weights, p, h, observation):
    """Forward joint weights P(X_t, observed prefix); normalize only for q."""
    if not (0 < p < 1 and 0 <= h <= 1 and observation in (-1, 1)):
        raise ValueError("reference model domain")
    previous_plus, previous_minus = weights
    predicted_plus = bounded(previous_plus * (1 - h) + previous_minus * h)
    predicted_minus = bounded(previous_plus * h + previous_minus * (1 - h))
    plus_likelihood = p if observation == 1 else 1 - p
    minus_likelihood = 1 - p if observation == 1 else p
    plus = bounded(predicted_plus * plus_likelihood)
    minus = bounded(predicted_minus * minus_likelihood)
    evidence = bounded(plus + minus)
    if evidence <= 0:
        raise ValueError("positive prefix evidence required")
    return (plus, minus), bounded(plus / evidence)


def signed_product_interval(a0, a1, b0, b1):
    """Sign-partitioned interval product, not a four-corner enumeration."""
    if not (a0 <= a1 and b0 <= b1):
        raise ValueError("ordered exact intervals")
    if a0 >= 0:
        if b0 >= 0:
            lo, hi, tag = a0 * b0, a1 * b1, "nonnegative/nonnegative"
        elif b1 <= 0:
            lo, hi, tag = a1 * b0, a0 * b1, "nonnegative/nonpositive"
        else:
            lo, hi, tag = a1 * b0, a1 * b1, "nonnegative/cross"
    elif a1 <= 0:
        if b0 >= 0:
            lo, hi, tag = a0 * b1, a1 * b0, "nonpositive/nonnegative"
        elif b1 <= 0:
            lo, hi, tag = a1 * b1, a0 * b0, "nonpositive/nonpositive"
        else:
            lo, hi, tag = a0 * b1, a0 * b0, "nonpositive/cross"
    else:
        if b0 >= 0:
            lo, hi, tag = a0 * b1, a1 * b1, "cross/nonnegative"
        elif b1 <= 0:
            lo, hi, tag = a1 * b0, a0 * b0, "cross/nonpositive"
        else:
            lo = min(a0 * b1, a1 * b0)
            hi = max(a0 * b0, a1 * b1)
            tag = "cross/cross"
    return bounded(lo), bounded(hi), tag


def posterior_odds(predicted, likelihood):
    if not (0 <= predicted <= 1 and 0 < likelihood < 1):
        raise ValueError("reference odds domain")
    if predicted == 0 or predicted == 1:
        return predicted
    contrary_odds = bounded(((1 - predicted) / predicted)
                            * ((1 - likelihood) / likelihood))
    return bounded(1 / (1 + contrary_odds))


def outward_direct(lower, upper):
    """Exact big-integer multiply/divide; does not reuse binary long division."""
    lo = lower.numerator * M // lower.denominator
    scaled = upper.numerator * M
    hi = (scaled + upper.denominator - 1) // upper.denominator
    return lo, hi


def interval_update(bounds, box, observation):
    p_lo, p_hi, h_lo, h_hi = (Fraction(x, Q) for x in box)
    q_lo, q_hi = (Fraction(x, M) for x in bounds)
    product_lo, product_hi, tag = signed_product_interval(
        1 - 2 * h_hi, 1 - 2 * h_lo, q_lo - HALF, q_hi - HALF)
    predicted_lo = bounded(HALF + product_lo)
    predicted_hi = bounded(HALF + product_hi)
    if observation == 1:
        l_lo, l_hi = p_lo, p_hi
    elif observation == -1:
        l_lo, l_hi = 1 - p_hi, 1 - p_lo
    else:
        raise ValueError("reference binary observation")
    lower = posterior_odds(predicted_lo, l_lo)
    upper = posterior_odds(predicted_hi, l_hi)
    lo, hi = outward_direct(lower, upper)
    return {"bounds": (lo, hi), "prediction_lower": predicted_lo,
            "prediction_upper": predicted_hi, "posterior_lower": lower,
            "posterior_upper": upper, "product_case": tag}


def manual_box_codec(values):
    if len(values) != 7:
        raise ValueError("seven u32 fields")
    return b"MIB1" + b"".join(value.to_bytes(4, "little") for value in values)


def manual_point_projection(p, h, cursor, lower, upper):
    return b"MIQ1" + b"".join(value.to_bytes(4, "little")
                            for value in (p, h, cursor, lower, upper))


def risk(action, q):
    if action == 1:
        return 1 - q
    if action == -1:
        return q
    raise ValueError("binary reference action")

