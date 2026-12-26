"""Exact rational arithmetic with explicit outward dyadic projection."""
from dataclasses import dataclass
from fractions import Fraction as F

PRECISION = 96
MAX_BITS = 16384
MAX_OPERATIONS = 2000000
MAX_TRANSCENDENTALS = 16000


class ArithmeticLimit(RuntimeError):
    pass


def fraction(value):
    if type(value) is int:
        value = F(value)
    if type(value) is not F:
        raise TypeError('Only integers and exact Fractions enter real intervals')
    if max(value.numerator.bit_length(), value.denominator.bit_length()) > MAX_BITS:
        raise ArithmeticLimit('Exact rational exceeds the fixed bit limit')
    return value


def down(value):
    value = fraction(value)
    return F((value.numerator << PRECISION) // value.denominator, 1 << PRECISION)


def up(value):
    return -down(-fraction(value))


@dataclass(frozen=True)
class Interval:
    lo: F
    hi: F

    def __post_init__(self):
        low, high = fraction(self.lo), fraction(self.hi)
        if low > high:
            raise ValueError('Reversed interval endpoints')
        object.__setattr__(self, 'lo', low)
        object.__setattr__(self, 'hi', high)


def point(value):
    value = fraction(value)
    return Interval(value, value)


def wire(value):
    if type(value) is F:
        return {'numerator_hex': hex(value.numerator), 'denominator_hex': hex(value.denominator)}
    if type(value) is Interval:
        return {'lower': wire(value.lo), 'upper': wire(value.hi)}
    if isinstance(value, dict):
        return {str(k): wire(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [wire(v) for v in value]
    return value


class Engine:
    def __init__(self, journal=None):
        self.journal = journal
        self.attempted = {}
        self.completed = {}
        self.total_attempted = 0
        self.transcendentals = 0
        self.maximum_rational_bits = 0

    def enter(self, name):
        self.total_attempted += 1
        self.attempted[name] = self.attempted.get(name, 0) + 1
        if self.total_attempted > MAX_OPERATIONS:
            raise ArithmeticLimit('Fixed arithmetic operation quota exhausted')

    def leave(self, name, result):
        for v in (result.lo, result.hi):
            self.maximum_rational_bits = max(self.maximum_rational_bits,
                v.numerator.bit_length(), v.denominator.bit_length())
        self.completed[name] = self.completed.get(name, 0) + 1
        return result

    def rounded(self, low, high):
        return Interval(down(low), up(high))

    def add(self, a, b):
        self.enter('add')
        return self.leave('add', self.rounded(a.lo+b.lo, a.hi+b.hi))

    def neg(self, a):
        self.enter('neg')
        return self.leave('neg', Interval(-a.hi, -a.lo))

    def sub(self, a, b):
        self.enter('sub')
        return self.leave('sub', self.rounded(a.lo-b.hi, a.hi-b.lo))

    def mul(self, a, b):
        self.enter('mul')
        terms = (a.lo*b.lo, a.lo*b.hi, a.hi*b.lo, a.hi*b.hi)
        return self.leave('mul', self.rounded(min(terms), max(terms)))

    def div(self, a, b):
        self.enter('div')
        if b.lo <= 0 <= b.hi:
            raise ValueError('Divisor interval contains zero')
        terms = (a.lo/b.lo, a.lo/b.hi, a.hi/b.lo, a.hi/b.hi)
        return self.leave('div', self.rounded(min(terms), max(terms)))

    def sum(self, values):
        result = point(0)
        for value in values:
            result = self.add(result, value)
        return result

    def clip(self, a, low, high):
        self.enter('intersection')
        result = Interval(max(a.lo, fraction(low)), min(a.hi, fraction(high)))
        return self.leave('intersection', result)

    def power_nonnegative(self, a, exponent):
        if a.lo < 0 or type(exponent) is not int or not 0 <= exponent <= 64:
            raise ValueError('Nonnegative interval and bounded integer power required')
        result = point(1)
        for _ in range(exponent):
            result = self.mul(result, a)
        return result

    def stats(self):
        return {'attempted': dict(self.attempted), 'completed': dict(self.completed),
                'total_attempted': self.total_attempted,
                'transcendentals': self.transcendentals,
                'maximum_returned_rational_bits': self.maximum_rational_bits,
                'bit_limit': MAX_BITS, 'operation_limit': MAX_OPERATIONS,
                'transcendental_limit': MAX_TRANSCENDENTALS,
                'precision_bits': PRECISION}
