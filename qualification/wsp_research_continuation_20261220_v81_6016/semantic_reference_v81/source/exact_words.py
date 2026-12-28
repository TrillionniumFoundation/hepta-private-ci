"""Finite integer/Fraction reference numeric profile; no import-time work."""
from fractions import Fraction
import re
import struct

class ContractError(ValueError):
    pass

def need(value, message):
    if not value:
        raise ContractError(message)

def bounded(value):
    need(type(value) is Fraction and value.denominator > 0, "exact rational required")
    need(max(abs(value.numerator).bit_length(), value.denominator.bit_length()) <= 4096,
         "fixed rational size limit")
    return value

def decode_word(word, width):
    need(width in (32, 64) and type(word) is int and 0 <= word < 1 << width,
         "finite-size IEEE word")
    eb, mb, bias = (8, 23, 127) if width == 32 else (11, 52, 1023)
    exponent, significand = (word >> mb) & ((1 << eb)-1), word & ((1 << mb)-1)
    need(exponent != (1 << eb)-1, "nonfinite parameter or parent word")
    shift = 1-bias-mb if exponent == 0 else exponent-bias-mb
    if exponent:
        significand |= 1 << mb
    if word >> (width-1):
        significand = -significand
    return bounded(Fraction(significand << shift, 1) if shift >= 0
                   else Fraction(significand, 1 << -shift))

def round_even_ratio(numerator, denominator):
    need(numerator >= 0 and denominator > 0, "positive rounding ratio")
    q, r = divmod(numerator, denominator)
    return q + int(2*r > denominator or (2*r == denominator and bool(q & 1)))

def round_binary64(value):
    """Return IEEE binary64 bits using integer RN-even; reject overflow."""
    value = bounded(value)
    if value == 0:
        return 0
    sign = (1 << 63) if value < 0 else 0
    n, d = abs(value.numerator), value.denominator
    exponent = n.bit_length()-d.bit_length()
    if (n < d << exponent) if exponent >= 0 else (n << -exponent < d):
        exponent -= 1
    if exponent < -1022:
        q = round_even_ratio(n << 1074, d)
        need(0 <= q <= 1 << 52, "subnormal rounding range")
        return sign | q  # q==2^52 is the smallest normal.
    need(exponent <= 1023, "binary64 overflow")
    shift = 52-exponent
    q = round_even_ratio(n << shift, d) if shift >= 0 else round_even_ratio(n, d << -shift)
    if q == 1 << 53:
        q >>= 1
        exponent += 1
    need(exponent <= 1023 and 1 << 52 <= q < 1 << 53, "binary64 overflow or range")
    return sign | ((exponent+1023) << 52) | (q-(1 << 52))

def float_word(value):
    need(type(value) is float, "literal parent binary64 scalar")
    word = struct.unpack("<Q", struct.pack("<d", value))[0]
    decode_word(word, 64)
    return word

def word_float(word):
    decode_word(word, 64)
    return struct.unpack("<d", struct.pack("<Q", word))[0]

class FloatToken(str):
    """A JSON fractional/exponential number; never an original string."""

_DECIMAL = re.compile(r"(-?)(0|[1-9][0-9]*)(?:\.([0-9]+))?(?:[eE]([+-]?[0-9]+))?\Z")

def public_word(value):
    if type(value) is float:
        return float_word(value)
    if type(value) is int:
        need(abs(value).bit_length() <= 1075, "bounded integer public scalar")
        word = round_binary64(bounded(Fraction(value)))
        need(decode_word(word, 64) == value, "integer public scalar must be exactly represented")
        return word
    need(type(value) is FloatToken and 0 < len(value) <= 128, "original numeric public scalar")
    match = _DECIMAL.fullmatch(value)
    need(match is not None, "JSON decimal grammar")
    negative, whole, fractional, exponent = match.groups()
    fractional = fractional or ""
    digits = (whole+fractional).lstrip("0")
    if not digits:
        return (1 << 63) if negative else 0
    power = int(exponent or "0")-len(fractional)
    adjusted = power+len(digits)-1
    if adjusted < -400:
        return (1 << 63) if negative else 0
    need(adjusted <= 400, "nonfinite public scalar")
    n = int(digits) * (-1 if negative else 1)
    exact = Fraction(n * 10**power, 1) if power >= 0 else Fraction(n, 10**-power)
    return round_binary64(bounded(exact))

class Counts:
    def __init__(self, operation_limit=150000, checkpoint=None):
        need(type(operation_limit) is int and 1 <= operation_limit <= 150000, "finite operation budget")
        self.limit, self.checkpoint, self.values = operation_limit, checkpoint, {}

    def event(self, name, amount=1):
        need(type(amount) is int and amount >= 0, "count increment")
        self.values[name] = self.values.get(name, 0)+amount

    def operation(self, name, value):
        self.event("exact_operations")
        need(self.values["exact_operations"] <= self.limit, "exact operation limit")
        self.event(name)
        result = bounded(value)
        if self.checkpoint is not None:
            self.checkpoint(name, self.values["exact_operations"])
        return result

    def make(self, numerator, denominator=1, name="constructions"):
        need(type(numerator) is int and type(denominator) is int and denominator > 0,
             "integer rational construction")
        need(max(abs(numerator).bit_length(), denominator.bit_length()) <= 4096,
             "preconstruction bound")
        return self.operation(name, Fraction(numerator, denominator))

    def add(self, left, right, name="additions"):
        bounded(left); bounded(right)
        need(max(abs(left.numerator).bit_length()+right.denominator.bit_length(),
                 abs(right.numerator).bit_length()+left.denominator.bit_length())+1 <= 8193,
             "preaddition bound")
        return self.operation(name, left+right)

    def multiply(self, left, right, name="products"):
        bounded(left); bounded(right)
        return self.operation(name, left*right)
