"""Exact saved-word arithmetic. No target computation at import."""
from fractions import Fraction as Q
import struct
MAX_BITS = 4096

def need(ok, reason):
    if not ok:
        raise ValueError(reason)

def bump(c, key, n=1):
    c[key] = c.get(key, 0) + n

def bounded(x):
    need(isinstance(x, Q), "RATIONAL_REQUIRED")
    need(x.numerator.bit_length() <= MAX_BITS and x.denominator.bit_length() <= MAX_BITS, "RATIONAL_BIT_LIMIT")
    return x

def pair(x):
    bounded(x)
    return {"num": str(x.numerator), "den": str(x.denominator)}

def parameter(x):
    need(type(x) in (int, float), "PARAMETER_TYPE")
    n, d = (x, 1) if type(x) is int else x.as_integer_ratio()
    return bounded(Q(n, d))

def decode_f32(raw, count, c):
    need(type(raw) is bytes and len(raw) == 4 * count, "F32_EXTENT")
    out = []
    for (word,) in struct.iter_unpack("<I", raw):
        bump(c, "F32_words_attempted")
        e, f = (word >> 23) & 255, word & 0x7fffff
        need(e != 255, "NONFINITE_F32")
        v = f if e == 0 else ((1 << 23) | f) << (e - 1)
        if word >> 31:
            v = -v
        need(abs(v).bit_length() <= 277, "F32_INTEGER_BOUND")
        out.append(v)
        bump(c, "F32_words_completed")
    return out

def log5_outer(c):
    x = Q(2, 3)
    power, lo = x, Q(0)
    for j in range(64):
        lo += 2 * power / (2 * j + 1)
        power *= x * x
        bump(c, "log5_series_terms_completed")
    hi = lo + 2 * power / (129 * (1 - x * x))
    need(0 < lo < hi, "LOG5_INTERVAL")
    return bounded(lo), bounded(hi)
