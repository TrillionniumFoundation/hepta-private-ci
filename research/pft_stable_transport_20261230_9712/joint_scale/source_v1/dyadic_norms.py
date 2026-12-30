"""Exact squared norms of stored F32/F64 arrays and outward root bounds."""
from fractions import Fraction as F
from math import isqrt
import numpy as np


def squared_norm_fraction(value):
    a = np.asarray(value)
    if a.dtype.kind != 'f' or a.dtype.itemsize not in (4, 8):
        raise ValueError('only stored F32/F64 arrays are supported')
    if a.size > 1048576:
        raise ValueError('bounded norm input exceeded')
    # F32 promotion is exact. Explicit little endian makes bit parsing portable.
    words = np.ascontiguousarray(a, dtype='<f8').view('<u8').reshape(-1)
    terms, minimum = [], None
    for word in words:
        word = int(word)
        exponent, fraction = (word >> 52) & 2047, word & ((1 << 52)-1)
        if exponent == 2047:
            raise ValueError('nonfinite norm input')
        mantissa = fraction if exponent == 0 else (1 << 52) | fraction
        if mantissa == 0:
            continue
        power = -1074 if exponent == 0 else exponent-1075
        minimum = power if minimum is None else min(minimum, power)
        terms.append((mantissa, power))
    if minimum is None:
        return F(0)
    total = sum((m*m) << (2*(p-minimum)) for m, p in terms)
    return F(total << (2*minimum)) if minimum >= 0 else F(total, 1 << (-2*minimum))


def sqrt_upper(value, bits=128):
    value = F(value)
    if value < 0 or type(bits) is not int or bits < 1:
        raise ValueError('nonnegative square and positive precision required')
    scale = 1 << bits
    numerator = value.numerator*scale*scale
    root = isqrt(numerator//value.denominator)
    if root*root*value.denominator < numerator:
        root += 1
    result = F(root, scale)
    if result*result < value:
        raise ArithmeticError('outward root invariant failed')
    return result


def norm_upper(value, bits=128):
    return sqrt_upper(squared_norm_fraction(value), bits)
