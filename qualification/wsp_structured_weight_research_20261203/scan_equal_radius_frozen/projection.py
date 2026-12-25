"""Exact storage-safe radial contraction for a binary32 parameter ball.

This is an inward-rounded radial map, not the exact nearest point on the
discrete float32 lattice. No NumPy arithmetic is used in its norm certificate.
All norms are integer multiples of 2**-298. Finite float32 values are integer
multiples of 2**-149. Both experimental methods use this identical map.
"""

from fractions import Fraction
from math import isqrt
import struct

SHIFT = 30
SCALE = 1 << SHIFT


def units(word: int) -> int:
    word = int(word)
    if not 0 <= word < (1 << 32):
        raise ValueError("not a uint32 word")
    exponent, mantissa = (word >> 23) & 255, word & ((1 << 23) - 1)
    if exponent == 255:
        raise ValueError("nonfinite float32")
    magnitude = mantissa if exponent == 0 else ((1 << 23) + mantissa) << (exponent - 1)
    return -magnitude if word >> 31 else magnitude


def squared_units(words: list[int], center: list[int]) -> int:
    if len(words) != len(center):
        raise ValueError("different vector dimensions")
    return sum((units(a) - units(b)) ** 2 for a, b in zip(words, center))


def fraction_record(integer: int, denominator_power: int = 298) -> dict:
    value = Fraction(int(integer), 1 << denominator_power)
    return {"numerator": str(value.numerator), "denominator": str(value.denominator)}


def positive_floor_word(numerator: int) -> int:
    """Largest nonnegative F32 value <= numerator/2**SHIFT, in 2**-149 units."""
    if numerator < 0:
        raise ValueError("positive floor requires nonnegative numerator")
    if numerator == 0:
        return 0
    if numerator > units(0x7f7fffff) * SCALE:
        raise ValueError("target exceeds largest finite F32")
    if numerator < (1 << 23) * SCALE:
        return numerator >> SHIFT
    log2_units = numerator.bit_length() - 1 - SHIFT
    spacing_shift = log2_units - 23
    significand = numerator >> (SHIFT + spacing_shift)
    word = ((spacing_shift + 1) << 23) + significand - (1 << 23)
    assert 0 < word <= 0x7f7fffff
    return word


def directed_word(numerator: int, downward: bool) -> int:
    """Round exact units numerator/2**SHIFT numerically downward or upward."""
    negative = numerator < 0
    magnitude = abs(numerator)
    lower = positive_floor_word(magnitude)
    exact = units(lower) * SCALE == magnitude
    upper = lower if exact else lower + 1
    assert upper <= 0x7f7fffff
    if negative:
        return (upper if downward else lower) | (1 << 31)
    return lower if downward else upper


def project(words: list[int], center: list[int], radius_squared_units: int) -> tuple[list[int], dict]:
    if len(words) != len(center) or radius_squared_units < 0:
        raise ValueError("bad ball")
    q, a = [units(w) for w in words], [units(w) for w in center]
    delta = [x-y for x, y in zip(q, a)]
    before = sum(v*v for v in delta)
    if before <= radius_squared_units:
        return list(map(int, words)), {"contracted": False, "alpha_numerator": SCALE,
            "alpha_denominator": SCALE, "before_squared_units": str(before),
            "after_squared_units": str(before), "inward_rounded_coordinates": 0}
    alpha = isqrt((radius_squared_units << (2*SHIFT)) // before)
    assert 0 <= alpha < SCALE
    assert alpha*alpha*before <= radius_squared_units*SCALE*SCALE
    assert (alpha+1)*(alpha+1)*before > radius_squared_units*SCALE*SCALE
    answer, rounded = [], 0
    for old, original_word, d in zip(a, center, delta):
        if d == 0:
            answer.append(int(original_word))
            continue
        target = old*SCALE + alpha*d
        result = directed_word(target, downward=d > 0)
        result_units = units(result)
        # The anchor is itself representable, so rounding toward it cannot cross it.
        if d > 0:
            assert old*SCALE <= result_units*SCALE <= target
        else:
            assert target <= result_units*SCALE <= old*SCALE
        rounded += int(result_units*SCALE != target)
        answer.append(result)
    after = squared_units(answer, center)
    assert after <= radius_squared_units
    return answer, {"contracted": True, "alpha_numerator": alpha,
        "alpha_denominator": SCALE, "before_squared_units": str(before),
        "after_squared_units": str(after), "inward_rounded_coordinates": rounded}


def independent_fraction_norm(words: list[int], center: list[int]) -> Fraction:
    """Independent binary32 decode through Python's exact float.as_integer_ratio."""
    def value(w):
        x = struct.unpack("<f", struct.pack("<I", int(w)))[0]
        n, d = x.as_integer_ratio()
        return Fraction(n, d)
    return sum(((value(w)-value(a))**2 for w, a in zip(words, center)), Fraction())


def fixed_controls() -> dict:
    """Execute only inside the reviewed scientific run, never at import."""
    cases = [
        ([0x3f800000], [0], squared_units([0x3f000000], [0])),
        ([0xbf800000], [0], squared_units([0xbf000000], [0])),
        ([0x3f800000], [0xbf800000], squared_units([0], [0xbf800000])),
        ([1, 0x80000001], [0, 0], 1),
        ([0x00800001], [0x007fffff], 1),
        ([0x7f7fffff], [0], squared_units([0x7effffff], [0])),
        ([0xff7fffff], [0x7f7fffff], squared_units([0], [0x7f7fffff])),
        ([0x80000000, 0], [0, 0x80000000], 0),
    ]
    records = []
    for words, center, radius in cases:
        out, receipt = project(words, center, radius)
        exact = independent_fraction_norm(out, center)
        assert exact == Fraction(squared_units(out, center), 1 << 298)
        assert exact <= Fraction(radius, 1 << 298)
        if squared_units(words, center) <= radius:
            assert out == words
        records.append({"proposal_words": words, "anchor_words": center,
                        "radius_squared_units": str(radius), "stored_words": out,
                        "receipt": receipt})
    rejected = 0
    for word in (0x7f800000, 0xff800000, 0x7fc00000):
        try:
            units(word)
        except ValueError:
            rejected += 1
        else:
            raise AssertionError("nonfinite word accepted")
    return {"cases": records, "nonfinite_words_rejected": rejected}
