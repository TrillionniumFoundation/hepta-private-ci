"""Canonical exact Fraction words for the independent aggregate profile."""
from fractions import Fraction
import math
import re

BITS = 4096
NUM = re.compile(r"(?:0|-?[1-9][0-9]*)\Z")
DEN = re.compile(r"[1-9][0-9]*\Z")
FIELDS = {"fraction_numerator_decimal", "fraction_denominator_decimal"}


def encode(value):
    if type(value) is not Fraction:
        raise TypeError("Only exact Fraction values, not subclasses")
    n, d = value.numerator, value.denominator
    if (d <= 0 or abs(n).bit_length() > BITS or d.bit_length() > BITS
            or math.gcd(n, d) != 1 or (n == 0 and d != 1)):
        raise ValueError("Fraction domain, bit bound or canonical form differs")
    return {"fraction_numerator_decimal": str(n),
            "fraction_denominator_decimal": str(d)}


def decode(words):
    if type(words) is not dict or set(words) != FIELDS:
        raise ValueError("Complete exact Fraction words required")
    ns, ds = words["fraction_numerator_decimal"], words["fraction_denominator_decimal"]
    if (type(ns) is not str or type(ds) is not str or len(ns) > 1235 or len(ds) > 1234
            or NUM.fullmatch(ns) is None or DEN.fullmatch(ds) is None):
        raise ValueError("Canonical bounded decimal integers required")
    n, d = int(ns), int(ds)
    if (abs(n).bit_length() > BITS or d.bit_length() > BITS
            or math.gcd(n, d) != 1 or (n == 0 and d != 1)):
        raise ValueError("Fraction canonical or 4096-bit bound differs")
    result = Fraction(n, d)
    if encode(result) != words:
        raise ValueError("Fraction words changed during reconstruction")
    return result
