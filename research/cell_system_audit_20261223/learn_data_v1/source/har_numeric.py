"""Exact rational/surd implementation of the frozen HAR preprocessing."""
from fractions import Fraction
import re

Q = 1 << 24
FEATURE_LIMIT = Q // 48
TOKEN = re.compile(r"[+-]?(?:[0-9]+(?:\.[0-9]*)?|\.[0-9]+)(?:[eE][+-]?[0-9]+)?\Z", re.ASCII)

def require(condition, message):
    if not condition:
        raise ValueError(message)

def decimal_fraction(token):
    require(isinstance(token, str) and 0 < len(token) <= 64, "bounded decimal token")
    require(TOKEN.fullmatch(token) is not None, "finite decimal syntax")
    split = re.split("[eE]", token)
    require(sum(c.isdigit() for c in split[0]) <= 32, "decimal significand extent")
    if len(split) == 2:
        require(abs(int(split[1])) <= 128, "decimal exponent extent")
    value = Fraction(token)
    require(value.numerator.bit_length() <= 1024 and value.denominator.bit_length() <= 1024,
            "bounded exact decimal")
    return value

def mean_square(values, expected_count):
    total, count = Fraction(0), 0
    for value in values:
        total += value * value
        count += 1
    require(count == expected_count and count > 0, "normalizer fit cardinality")
    return total / count

def _sign(value):
    return (value > 0) - (value < 0)

def surd_comparator(a, b, mean_sq):
    """Return exact sign(a+b/sqrt(mean_sq)-num/den), without evaluating sqrt."""
    require(mean_sq > 0 or b == 0, "positive radicand for nonzero surd")
    an, ad = a.numerator, a.denominator
    bn, bd = b.numerator, b.denominator
    c1 = mean_sq.numerator * bd * bd
    c2 = bn * bn * mean_sq.denominator
    sign_b = _sign(bn)
    def compare(num, den=1):
        require(den > 0, "positive comparison denominator")
        shifted_num, shifted_den = an * den - num * ad, ad * den
        sign_a = _sign(shifted_num)
        if not sign_b:
            return sign_a
        if not sign_a:
            return sign_b
        if sign_a == sign_b:
            return sign_a
        magnitude_order = _sign(shifted_num * shifted_num * c1
                                - shifted_den * shifted_den * c2)
        return sign_a * magnitude_order
    return compare

def quantize_feature(a, b, mean_sq):
    """RNE of (a+b/sqrt(M))*Q/48 followed by the declared coordinate clamp."""
    a, b = a * Q / 48, b * Q / 48
    compare = surd_comparator(a, b, mean_sq)
    require(compare(-Q, 48) >= 0 and compare(Q, 48) <= 0, "normalized feature bound")
    low, high = -FEATURE_LIMIT - 1, FEATURE_LIMIT + 1
    require(compare(low) >= 0 and compare(high) < 0, "rounding search enclosure")
    while high - low > 1:
        middle = (low + high) // 2
        if compare(middle) >= 0:
            low = middle
        else:
            high = middle
    half = compare(2 * low + 1, 2)
    nearest = low if half < 0 or (half == 0 and low % 2 == 0) else low + 1
    result = min(FEATURE_LIMIT, max(-FEATURE_LIMIT, nearest))
    return result, compare(nearest) != 0, result != nearest

def normalized_sample(value, mean_sq):
    """Represent a clipped normalized sample as a+b/sqrt(M)."""
    require(mean_sq >= 0, "nonnegative mean square")
    if mean_sq == 0:
        clipped = min(Fraction(1), max(Fraction(-1), value))
        return clipped, Fraction(0), clipped != value
    if value * value > 9 * mean_sq:
        return Fraction(_sign(value)), Fraction(0), True
    return Fraction(0), value / 3, False

def channel_features(values, mean_sq):
    require(len(values) == 128, "exact raw window extent")
    result = []
    counts = {"clipped_samples": 0, "rounded_features": 0, "clamped_features": 0}
    for offset in range(0, 128, 8):
        signed_a, signed_b = Fraction(0), Fraction(0)
        absolute_a, absolute_b = Fraction(0), Fraction(0)
        for value in values[offset:offset + 8]:
            a, b, clipped = normalized_sample(value, mean_sq)
            signed_a += a
            signed_b += b
            absolute_a += abs(a)
            absolute_b += abs(b)
            counts["clipped_samples"] += int(clipped)
        features = []
        for a, b in ((signed_a, signed_b), (absolute_a, absolute_b)):
            integer, rounded, clamped = quantize_feature(a / 8, b / 8, mean_sq)
            features.append(integer)
            counts["rounded_features"] += int(rounded)
            counts["clamped_features"] += int(clamped)
        result.append(features)
    return result, counts

def fraction_record(value):
    return {"numerator": str(value.numerator), "denominator": str(value.denominator)}

def scale_record(mean_sq):
    return {
        "mean_square": fraction_record(mean_sq),
        "scale": "1" if mean_sq == 0 else "3*sqrt(mean_square)",
        "zero_rms_substitution": mean_sq == 0,
        "evaluation": "exact rational comparisons; no floating sqrt or epsilon"
    }
