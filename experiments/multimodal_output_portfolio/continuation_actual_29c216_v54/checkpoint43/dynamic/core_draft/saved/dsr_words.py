"""Independent finite binary64 rounding from integer words, including signed zero.

This reader never imports NumPy, a producer, a model, or a square-root solver.
It checks the prescribed four products and three separately rounded additions.
"""
from fractions import Fraction as F
import re

SIGN = 1 << 63
FRACTION_MASK = (1 << 52) - 1
SHARES = {'U': (F(1, 4),) * 4, 'TA': (F(1, 2), F(1, 2), F(0), F(0)),
          'IV': (F(0), F(0), F(1, 2), F(1, 2))}


def need(ok, why):
    if not ok:
        raise ValueError(why)


def bits(word):
    need(type(word) is str and re.fullmatch('[0-9a-f]{16}', word) is not None,
         'One canonical little-endian binary64 word')
    value = int.from_bytes(bytes.fromhex(word), 'little')
    need(((value >> 52) & 2047) != 2047, 'Finite source/result word')
    return value


def word(value):
    need(type(value) is int and 0 <= value < 1 << 64, 'One unsigned 64-bit encoding')
    return value.to_bytes(8, 'little').hex()


def dyadic(value):
    exponent = (value >> 52) & 2047
    significand = value & FRACTION_MASK
    need(exponent != 2047, 'No infinity or NaN')
    if exponent:
        significand += 1 << 52
        power = exponent - 1075
    else:
        power = -1074
    x = F(significand << power) if power >= 0 else F(significand, 1 << (-power))
    return -x if value & SIGN else x


def nearest_integer(x):
    need(x >= 0, 'Nonnegative magnitude for ties-even rounding')
    q, r = divmod(x.numerator, x.denominator)
    return q + int(2 * r > x.denominator or (2 * r == x.denominator and q & 1))


def rounded(x, zero_negative=False):
    """RN-even of an exact rational; the caller supplies the exact-zero sign."""
    need(type(x) is F and type(zero_negative) is bool, 'Exact arithmetic only')
    need(max(abs(x.numerator).bit_length(), x.denominator.bit_length()) <= 4096,
         'Finite word arithmetic bit bound')
    if x == 0:
        return SIGN if zero_negative else 0
    sign = SIGN if x < 0 else 0
    x = abs(x)
    if x < F(1, 1 << 1022):
        significand = nearest_integer(x * (1 << 1074))
        need(0 <= significand <= 1 << 52, 'Subnormal or rounded smallest normal')
        return sign | significand
    e = x.numerator.bit_length() - x.denominator.bit_length()
    if (x.numerator < x.denominator << e) if e >= 0 else (x.numerator << (-e) < x.denominator):
        e -= 1
    unit = F(1 << (e - 52)) if e >= 52 else F(1, 1 << (52 - e))
    significand = nearest_integer(x / unit)
    need(1 << 52 <= significand <= 1 << 53, 'Normalized rounded significand')
    if significand == 1 << 53:
        significand >>= 1
        e += 1
    need(-1022 <= e <= 1023, 'Finite result; overflow is not silently clamped')
    return sign | ((e + 1023) << 52) | (significand - (1 << 52))


def product(value, positive_weight):
    need(positive_weight in (F(0), F(1, 4), F(1, 2)), 'Three-share exact multiplier')
    return rounded(dyadic(value) * positive_weight, bool(value & SIGN))


def add(left, right):
    x, y = dyadic(left), dyadic(right)
    # RN-even exact cancellation has +0. Only -0 + -0 keeps a negative zero.
    negative_zero = x == y == 0 and bool(left & SIGN) and bool(right & SIGN)
    return rounded(x + y, negative_zero)


def inspect_mix(share_id, drives, held, require):
    require(type(share_id) is str and share_id in SHARES, 'Fixed original share ID')
    require(type(drives) is list and len(drives) == 4
            and all(type(row) is list and len(row) == 5 for row in drives), 'All four five-word drive buffers')
    require(type(held) is list and len(held) == 5, 'Complete five-word held output')
    decoded = [[bits(x) for x in row] for row in drives]
    actual = [bits(x) for x in held]
    transcript = []
    for j in range(5):
        products = [product(decoded[m][j], SHARES[share_id][m]) for m in range(4)]
        partials = [add(products[0], products[1])]
        partials.append(add(partials[-1], products[2]))
        partials.append(add(partials[-1], products[3]))
        require(actual[j] == partials[-1], 'All 64 result bits, including zero sign, match independent exact rounding')
        transcript.append({'coordinate': j, 'products': [word(x) for x in products],
                           'partial_sums': [word(x) for x in partials], 'held': held[j]})
    return {'schema': 'ndu.dynamic-share.independent-held-words.v1', 'share_id': share_id,
            'coordinates': transcript, 'producer_or_model_imports': 0, 'root_calls': 0}
