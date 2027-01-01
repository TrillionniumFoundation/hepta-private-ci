"""Predetermined rational boundary controls; not checkpoint evaluation."""
from fractions import Fraction
import struct


def run(k, constants):
    counts = {"signed_interval_operations": 0, "square_root": 0,
              "binary32_rounding": 0, "IEEE_decode": 0, "GELU_enclosure": 0}
    intervals = [(-2*k.S, 3*k.S), (0, 0), k.rational(1, 3),
                 (-1, 1), (8*k.S-1, 8*k.S+1)]
    for a in intervals:
        for b in intervals:
            exact = [Fraction(x*y, k.S*k.S) for x in a for y in b]
            result = k.multiply(a, b)
            k.need(Fraction(result[0], k.S) <= min(exact)
                   and max(exact) <= Fraction(result[1], k.S), "CONTROL_SIGNED_MULTIPLY")
            counts["signed_interval_operations"] += 1
        for n, d in ((-3, 7), (0, 1), (113, 100)):
            exact = [Fraction(x*n, k.S*d) for x in a]
            result = k.scale(a, n, d)
            k.need(Fraction(result[0], k.S) <= min(exact)
                   and max(exact) <= Fraction(result[1], k.S), "CONTROL_SIGNED_SCALE")
            counts["signed_interval_operations"] += 1
    for n, d in ((0, 1), (1, 1), (2, 1), (1, 3), (1, 1 << 298),
                 ((1 << 256)-1, 1 << 256), ((1 << 256)+1, 1 << 256),
                 (1 << 500, 3)):
        lo, hi = k.sqrt_rational(n, d)
        k.need(0 <= lo <= hi <= lo+1 and lo*lo*d <= n*k.S*k.S <= hi*hi*d,
               "CONTROL_SQRT_PERFECT_NEIGHBOR_AND_SUBNORMAL_SCALE")
        counts["square_root"] += 1
    unit = 1 << 149
    half_ulp = 1 << 125
    rounding = [(1, 150, 0), (3, 150, 2), (-3, 150, -2),
                (unit+half_ulp, 149, unit),
                (unit+half_ulp+1, 149, unit+2*half_ulp),
                (unit+half_ulp-1, 149, unit),
                (unit+3*half_ulp, 149, unit+4*half_ulp),
                (-unit-half_ulp, 149, -unit)]
    maximum = k.f32_word_q149(0x7f7fffff)
    rounding.append((maximum+(1 << 252)-1, 149, maximum))
    for n, shift, expected in rounding:
        k.need(k.round_f32(n, shift) == expected, "CONTROL_RNE_TIE_OR_NEIGHBOR")
        counts["binary32_rounding"] += 1
    try:
        k.round_f32(maximum+(1 << 252), 149)
    except ValueError as exc:
        k.need(str(exc) == "F32_ROUND_OVERFLOW", "CONTROL_RNE_WRONG_REJECTION")
    else:
        raise ValueError("CONTROL_RNE_MISSING_OVERFLOW_REJECTION")
    counts["binary32_rounding"] += 1
    for dtype, words, expected in (
            ("F32", [0, 0x80000000, 1, 0x3f800000, 0xbf800000],
             [0, 0, 1, unit, -unit]),
            ("F16", [0, 0x8000, 1, 0x3c00, 0xbc00],
             [0, 0, 1 << 125, unit, -unit])):
        fmt = "<"+("I" if dtype == "F32" else "H")*len(words)
        k.need(k.decode(struct.pack(fmt, *words), dtype) == expected, "CONTROL_IEEE_DECODE")
        counts["IEEE_decode"] += len(words)
    points = [(0, 298)]
    for n, shift in ((1, 298), (1, 0), ((8 << 16)-1, 16), (8, 0), ((8 << 16)+1, 16)):
        points.extend(((n, shift), (-n, shift)))
    c_lo, c_hi = (Fraction(v, k.S) for v in constants["c"])
    for n, shift in points:
        t = Fraction(abs(n), 1 << shift)
        if t == 0:
            expected = (Fraction(0), Fraction(0))
        elif t >= 8:
            expected = ((t-k.TAIL_ERROR, t) if n > 0 else (-k.TAIL_ERROR, Fraction(0)))
        else:
            term, polynomial = t, t
            for degree in range(1, 129):
                term *= t*t*Fraction(2*degree-1, 2*degree*(2*degree+1))
                polynomial += term if degree % 2 == 0 else -term
            following = term*t*t*Fraction(257, 258*259)
            integral_lo, integral_hi = max(Fraction(0), polynomial-following), polynomial
            expected = t/2+t*c_lo*integral_lo, t/2+t*c_hi*integral_hi
            if n < 0:
                expected = expected[0]-t, expected[1]-t
        actual = k.gelu(n, shift, constants["c"])
        k.need(Fraction(actual[0], k.S) <= expected[0] <= expected[1]
               <= Fraction(actual[1], k.S), "CONTROL_GELU_RATIONAL_ENCLOSURE")
        counts["GELU_enclosure"] += 1
    k.need(counts == {"signed_interval_operations": 40, "square_root": 8,
                      "binary32_rounding": 10, "IEEE_decode": 10, "GELU_enclosure": 11},
           "FROZEN_CONTROL_COUNTS")
    return {"passed": True, "counts": counts,
            "scope": "Exact rational enclosure checks at fixed synthetic boundaries; not a native-kernel test."}
