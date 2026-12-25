"""Independent exact dyadic/RNE oracle. Source preparation never imports this file."""
from fractions import Fraction as Q

SIGN, EXP, FRAC = 1 << 63, 0x7ff0000000000000, (1 << 52) - 1


def require(ok, message):
    if not ok:
        raise ValueError(message)


def finite(word):
    return type(word) is int and 0 <= word < (1 << 64) and word & EXP != EXP


def exact(word):
    require(finite(word), "Finite binary64 raw word")
    exponent, fraction = (word >> 52) & 2047, word & FRAC
    mantissa = fraction if exponent == 0 else (1 << 52) + fraction
    power = -1074 if exponent == 0 else exponent - 1075
    value = Q(mantissa << power) if power >= 0 else Q(mantissa, 1 << -power)
    return -value if word & SIGN else value


def nearest_integer(n, d):
    floor, remainder = divmod(n, d)
    return floor + int(2 * remainder > d or (2 * remainder == d and floor & 1))


def rne64(value, negative_zero=False):
    """Exact rational to binary64, including gradual underflow and overflow."""
    require(type(value) in (int, Q), "No host float enters the RNE oracle")
    value = Q(value)
    sign = SIGN if value < 0 or (value == 0 and negative_zero) else 0
    if value == 0:
        return sign
    n, d = abs(value.numerator), value.denominator
    exponent = n.bit_length() - d.bit_length()
    if (n < d << exponent) if exponent >= 0 else (n << -exponent < d):
        exponent -= 1
    if exponent < -1022:
        mantissa = nearest_integer(n << 1074, d)
        require(0 <= mantissa <= 1 << 52, "Subnormal rounding range")
        return sign | mantissa
    shift = 52 - exponent
    mantissa = nearest_integer(n << shift, d) if shift >= 0 else nearest_integer(n, d << -shift)
    if mantissa == 1 << 53:
        mantissa >>= 1
        exponent += 1
    if exponent > 1023:
        return sign | EXP
    require(1 << 52 <= mantissa < 1 << 53, "Normal rounded significand")
    return sign | ((exponent + 1023) << 52) | (mantissa - (1 << 52))


def multiply(a, b):
    return rne64(exact(a) * exact(b), bool((a ^ b) & SIGN))


def add(a, b):
    # Under RNE, exact cancellation gives +0; -0 + -0 is the sole zero exception.
    return rne64(exact(a) + exact(b), a == SIGN and b == SIGN)


def words(raw):
    require(type(raw) is bytes and len(raw) % 8 == 0, "Whole little-endian words")
    return [int.from_bytes(raw[i:i + 8], "little") for i in range(0, len(raw), 8)]


def bytes_of(values):
    require(all(type(v) is int and 0 <= v < 1 << 64 for v in values), "u64 words")
    return b"".join(v.to_bytes(8, "little") for v in values)


def first_argmax(scores, mask):
    allowed = [j for j in range(3) if mask & (1 << j)]
    require(allowed and all(finite(word) for word in scores), "Finite legal scores")
    winner = allowed[0]
    for other in allowed[1:]:
        if exact(scores[other]) > exact(scores[winner]):
            winner = other
    return winner


def evaluate(raw_x, raw_parameters, mask, lengths=(768, 2328, 32)):
    """Core-only reference; the separate owned-range oracle handles ABI refusals."""
    result = dict(status=1, output=None, products=0, additions=0, trace_words=[])
    if tuple(lengths) != (768, 2328, 32):
        return result
    require(len(raw_x) == 768 and len(raw_parameters) == 2328, "Nominal owned payloads")
    result["status"] = 2
    if type(mask) is not int or not 1 <= mask <= 7:
        return result
    x, parameters = words(raw_x), words(raw_parameters)
    result["status"] = 3
    if not all(finite(word) for word in x + parameters):
        return result
    result["status"] = 4
    sums = [0, 0, 0]
    for i in range(96):
        for j in range(3):
            product = multiply(x[i], parameters[3 * i + j])
            result["products"] += 1
            result["trace_words"].append(product)
            if not finite(product):
                return result
            sums[j] = add(sums[j], product)
            result["additions"] += 1
            result["trace_words"].append(sums[j])
            if not finite(sums[j]):
                return result
    for j in range(3):
        sums[j] = add(sums[j], parameters[288 + j])
        result["additions"] += 1
        result["trace_words"].append(sums[j])
        if not finite(sums[j]):
            return result
    result.update(status=0, output=bytes_of(sums + [first_argmax(sums, mask)]))
    return result
