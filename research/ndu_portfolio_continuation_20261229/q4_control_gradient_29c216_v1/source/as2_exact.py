"""Bounded exact producer primitives. Importing this module performs no experiment."""
from fractions import Fraction
import hashlib
import json
from math import isqrt
import re

Q_BITS = 96
Q_DEN = 1 << Q_BITS
FRACTION_BITS = 8192
INTERMEDIATE_BITS = 32768
INPUT_CAP = 64 << 10
OUTPUT_CAP = 3 << 20
COUNTER_CAPS = {
    'cases_started': 20, 'cases_completed': 20, 'prefix_candidates': 40,
    'coordinate_checks': 127, 'root_constructions': 39,
    'fraction_operations': 32768, 'comparisons': 8192,
}


class InvalidInput(ValueError):
    pass


class BudgetExceeded(RuntimeError):
    pass


def require(ok, message):
    if not ok:
        raise InvalidInput(message)


def pin(raw):
    return {'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()}


def parse(raw):
    require(type(raw) is bytes and len(raw) <= INPUT_CAP, 'Complete bounded original input bytes')

    def pairs(items):
        result = {}
        for key, value in items:
            require(type(key) is str and key not in result, 'Unique JSON object keys')
            result[key] = value
        return result

    def reject(_):
        raise InvalidInput('JSON floating values and nonfinite constants are not part of this protocol')

    def integer(text):
        require(len(text) <= 20, 'Bounded metadata JSON integer')
        return int(text)

    return json.loads(raw, object_pairs_hook=pairs, parse_float=reject, parse_constant=reject, parse_int=integer)


def encode(value):
    raw = (json.dumps(value, sort_keys=True, indent=2, ensure_ascii=True, allow_nan=False) + '\n').encode()
    require(len(raw) <= OUTPUT_CAP, 'Complete output cap; never truncate a mathematical record')
    return raw


def rational(value):
    require(type(value) is list and len(value) == 2 and all(type(x) is str for x in value),
            'Rational is exactly two decimal strings')
    a, b = value
    require(1 <= len(a) <= 2468 and 1 <= len(b) <= 2467
            and re.fullmatch(r'0|-?[1-9][0-9]*', a) is not None
            and re.fullmatch(r'[1-9][0-9]*', b) is not None, 'Canonical signed numerator/positive denominator')
    n, d = int(a), int(b)
    require(abs(n).bit_length() <= FRACTION_BITS and d.bit_length() <= FRACTION_BITS,
            'Input rational bit cap')
    q = Fraction(n, d)
    require(str(q.numerator) == a and str(q.denominator) == b, 'Canonical reduced rational')
    return q


def wire(value):
    require(type(value) is Fraction, 'Only exact Fraction is serialized as a rational')
    require(abs(value.numerator).bit_length() <= FRACTION_BITS
            and value.denominator.bit_length() <= FRACTION_BITS, 'Saved rational bit cap')
    return [str(value.numerator), str(value.denominator)]


def interval(lo, hi):
    require(type(lo) is Fraction and type(hi) is Fraction and lo <= hi, 'Ordered exact interval')
    return {'lower': wire(lo), 'upper': wire(hi)}


class Arithmetic:
    """Counts explicit primitive calls; Fraction's internal gcd and sorting are not these counters."""
    def __init__(self):
        self.counts = {name: 0 for name in COUNTER_CAPS}
        self.high_water = {'numerator_bits': 0, 'denominator_bits': 0, 'root_integer_bits': 0}

    def bump(self, name):
        value = self.counts[name] + 1
        if value > COUNTER_CAPS[name]:
            raise BudgetExceeded('Registered counter exhausted: ' + name)
        self.counts[name] = value

    def checked(self, value):
        if type(value) is not Fraction:
            value = Fraction(value)
        nb, db = abs(value.numerator).bit_length(), value.denominator.bit_length()
        if max(nb, db) > FRACTION_BITS:
            raise BudgetExceeded('Exact reduced rational bit cap exhausted')
        self.high_water['numerator_bits'] = max(self.high_water['numerator_bits'], nb)
        self.high_water['denominator_bits'] = max(self.high_water['denominator_bits'], db)
        return value

    def add(self, a, b):
        self.bump('fraction_operations')
        return self.checked(a + b)

    def sub(self, a, b):
        self.bump('fraction_operations')
        return self.checked(a - b)

    def mul(self, a, b):
        self.bump('fraction_operations')
        return self.checked(a * b)

    def div(self, a, b):
        self.bump('fraction_operations')
        require(b != 0, 'Exact division by nonzero denominator')
        return self.checked(a / b)

    def sum(self, values):
        result = Fraction(0)
        for value in values:
            result = self.add(result, value)
        return result

    def compare(self, a, b):
        self.bump('comparisons')
        return (a > b) - (a < b)

    def sqrt_q96(self, radicand):
        require(type(radicand) is Fraction and radicand >= 0, 'Nonnegative exact root radicand')
        self.bump('root_constructions')
        scaled_numerator = radicand.numerator << (2 * Q_BITS)
        width = max(scaled_numerator.bit_length(), radicand.denominator.bit_length())
        if width > INTERMEDIATE_BITS:
            raise BudgetExceeded('Q96 root intermediate integer bit cap exhausted')
        self.high_water['root_integer_bits'] = max(self.high_water['root_integer_bits'], width)
        k = isqrt(scaled_numerator // radicand.denominator)
        lo = self.checked(Fraction(k, Q_DEN))
        square = self.mul(lo, lo)
        is_exact = self.compare(square, radicand) == 0
        hi = lo if is_exact else self.checked(Fraction(k + 1, Q_DEN))
        return {'bits': Q_BITS, 'radicand': wire(radicand),
                'lower': wire(lo), 'upper': wire(hi)}, lo, hi

    def record(self):
        return {'counts': dict(self.counts), 'caps': dict(COUNTER_CAPS),
                'high_water': dict(self.high_water),
                'counter_scope': 'Explicit producer arithmetic calls only; no claim to count Python/Fraction internal operations',
                'fraction_bits': FRACTION_BITS, 'root_intermediate_bits': INTERMEDIATE_BITS}
