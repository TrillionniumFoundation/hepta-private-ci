"""Bounded rational intervals. Source-only: no import-time computation or I/O."""
from fractions import Fraction as F
from math import isqrt
import re

BITS = 96
MAX_BITS = 12000


def need(ok, message):
    if not ok:
        raise ValueError(message)


def bounded(x):
    need(type(x) is F, 'Fraction only; no implicit floating-point constants')
    need(x.numerator.bit_length() <= MAX_BITS and x.denominator.bit_length() <= MAX_BITS,
         'Finite rational bit budget')
    return x


def rat(x):
    need(type(x) is list and len(x) == 2 and all(type(s) is str for s in x), 'Rational string pair')
    n, d = x
    need(len(n) <= 4096 and len(d) <= 4096 and re.fullmatch(r'0|-?[1-9][0-9]*', n)
         and re.fullmatch(r'[1-9][0-9]*', d), 'Canonical rational spelling')
    q = bounded(F(int(n), int(d)))
    need(str(q.numerator) == n and str(q.denominator) == d, 'Reduced rational')
    return q


def pair(q):
    q = bounded(q)
    return [str(q.numerator), str(q.denominator)]


def iv(a, b=None):
    b = a if b is None else b
    need(bounded(a) <= bounded(b), 'Ordered rational interval')
    return (a, b)


def pack(a):
    return [pair(a[0]), pair(a[1])]


def unpack(a):
    need(type(a) is list and len(a) == 2, 'Interval pair')
    return iv(rat(a[0]), rat(a[1]))


def add(a, b):
    return iv(a[0] + b[0], a[1] + b[1])


def neg(a):
    return iv(-a[1], -a[0])


def sub(a, b):
    return add(a, neg(b))


def mul(a, b):
    p = (a[0] * b[0], a[0] * b[1], a[1] * b[0], a[1] * b[1])
    return iv(min(p), max(p))


def scale(a, x):
    return mul(a, iv(x))


def div(a, b):
    need(not b[0] <= 0 <= b[1], 'Denominator interval excludes zero')
    return mul(a, iv(F(1) / b[1], F(1) / b[0]))


def square(a):
    lo = F(0) if a[0] <= 0 <= a[1] else min(a[0] ** 2, a[1] ** 2)
    return iv(lo, max(a[0] ** 2, a[1] ** 2))


def meet(a, b):
    return iv(max(a[0], b[0]), min(a[1], b[1]))


def total(items):
    out = iv(F(0))
    for item in items:
        out = add(out, item)
    return out


def sqrt_enclosure(a):
    need(a[0] >= 0, 'Nonnegative square-root radicand')
    unit = 1 << BITS
    lower = isqrt((a[0].numerator << (2 * BITS)) // a[0].denominator)
    top = isqrt((a[1].numerator << (2 * BITS)) // a[1].denominator)
    if top * top * a[1].denominator != (a[1].numerator << (2 * BITS)):
        top += 1
    result = iv(F(lower, unit), F(top, unit))
    need(result[0] ** 2 <= a[0] and result[1] ** 2 >= a[1], 'Directed square proof')
    return result
