"""Bounded exact binary arithmetic, independent of floating-point reductions."""
from fractions import Fraction
import math
import struct
import time

ZERO = (0, 0)
ONE = (1, 0)


class Dyadic:
    def __init__(self, operation_cap=160_000_000, bit_cap=8192,
                 cpu_deadline=None, wall_deadline=None):
        self.operation_cap, self.bit_cap = operation_cap, bit_cap
        self.cpu_deadline, self.wall_deadline = cpu_deadline, wall_deadline
        self.operations = 0
        self.maximum_bits = 0
        self.counts = dict(words=0, bounds=0, additions=0, multiplications=0,
                           comparisons=0)

    def tick(self, kind):
        self.operations += 1
        self.counts[kind] += 1
        if self.operations > self.operation_cap:
            raise ValueError('exact arithmetic operation cap')
        if self.operations % 16384 == 0:
            self.budget()

    def budget(self):
        if self.cpu_deadline is not None and time.process_time() >= self.cpu_deadline:
            raise ValueError('exact arithmetic CPU reserve')
        if self.wall_deadline is not None and time.monotonic() >= self.wall_deadline:
            raise ValueError('exact arithmetic wall reserve')

    def check_bits(self, bits):
        if bits > self.bit_cap:
            raise ValueError('exact arithmetic bit cap')
        self.maximum_bits = max(self.maximum_bits, bits)

    def make(self, numerator, exponent):
        if type(numerator) is not int or type(exponent) is not int:
            raise ValueError('integer dyadic representation')
        if abs(exponent) > self.bit_cap:
            raise ValueError('dyadic exponent cap')
        if numerator == 0:
            return ZERO
        self.check_bits(abs(numerator).bit_length())
        shift = (abs(numerator) & -abs(numerator)).bit_length()-1
        if abs(exponent+shift) > self.bit_cap:
            raise ValueError('normalized dyadic exponent cap')
        return numerator >> shift, exponent+shift

    def word(self, raw):
        self.tick('words')
        if type(raw) is not bytes or len(raw) != 8:
            raise ValueError('one little-endian binary64 word')
        bits = struct.unpack('<Q', raw)[0]
        exponent, mantissa = (bits >> 52) & 2047, bits & ((1 << 52)-1)
        if exponent == 2047:
            raise ValueError('nonfinite binary64 word')
        if exponent:
            mantissa |= 1 << 52
            power = exponent-1023-52
        else:
            power = -1074
        return self.make(-mantissa if bits >> 63 else mantissa, power)

    def floating(self, value):
        if type(value) is not float or not math.isfinite(value):
            raise ValueError('finite Python float required')
        return self.word(struct.pack('<d', value))

    def bound(self, text):
        self.tick('bounds')
        if type(text) is not str or len(text) > 5000:
            raise ValueError('bounded canonical rational text')
        value = Fraction(text)
        if str(value) != text:
            raise ValueError('canonical reduced rational text')
        denominator = value.denominator
        if denominator & (denominator-1):
            raise ValueError('non-dyadic bound')
        return self.make(value.numerator, -(denominator.bit_length()-1))

    def add(self, left, right):
        self.tick('additions')
        a, ea = left
        b, eb = right
        if not a:
            return right
        if not b:
            return left
        power = min(ea, eb)
        self.check_bits(max(abs(a).bit_length()+ea-power,
                            abs(b).bit_length()+eb-power)+1)
        return self.make((a << (ea-power))+(b << (eb-power)), power)

    def sub(self, left, right):
        return self.add(left, (-right[0], right[1]))

    def mul(self, left, right):
        self.tick('multiplications')
        if not left[0] or not right[0]:
            return ZERO
        self.check_bits(abs(left[0]).bit_length()+abs(right[0]).bit_length())
        return self.make(left[0]*right[0], left[1]+right[1])

    def compare(self, left, right):
        self.tick('comparisons')
        difference = self.sub(left, right)[0]
        return (difference > 0)-(difference < 0)

    def dot(self, left, right):
        if len(left) != len(right):
            raise ValueError('dot axis mismatch')
        answer = ZERO
        for a, b in zip(left, right):
            answer = self.add(answer, self.mul(a, b))
        return answer

    def norm_squared(self, values):
        return self.dot(values, values)

    def summary(self):
        return dict(operations=self.operations, counts=self.counts.copy(),
                    maximum_bits=self.maximum_bits, bit_cap=self.bit_cap,
                    operation_cap=self.operation_cap)


def fraction(value):
    numerator, exponent = value
    return Fraction(numerator << exponent, 1) if exponent >= 0 else Fraction(numerator, 1 << -exponent)


def text(value):
    return str(fraction(value))


def body_words(raw, arithmetic):
    if type(raw) is not bytes or len(raw) != 196*8:
        raise ValueError('complete 196-word body')
    return [arithmetic.word(raw[i:i+8]) for i in range(0, len(raw), 8)]


MUTABLE = tuple(i for row in range(3) for i in (*range(48*row, 48*(row+1)), 192+row))
PROTECTED = tuple(i for i in range(196) if i not in MUTABLE)


def exact_delta(parent, candidate, arithmetic):
    p, c = body_words(parent, arithmetic), body_words(candidate, arithmetic)
    if any(parent[8*i:8*i+8] != candidate[8*i:8*i+8] for i in PROTECTED):
        raise ValueError('protected Belief word changed')
    return [arithmetic.sub(c[i], p[i]) for i in MUTABLE]


def head_responses(hidden48_bytes, delta147, arithmetic):
    if len(hidden48_bytes) != 384 or len(delta147) != 147:
        raise ValueError('state feature/parameter axis')
    feature = [arithmetic.word(hidden48_bytes[i:i+8]) for i in range(0, 384, 8)]+[ONE]
    return [arithmetic.dot(feature, delta147[49*j:49*(j+1)]) for j in range(3)]


def sparse_value(responses, blocks, arithmetic):
    value = ZERO
    for block, sign in blocks:
        if type(block) is not int or not 0 <= block < 3 or sign not in (-1, 1):
            raise ValueError('invalid sparse block')
        term = responses[block]
        value = arithmetic.add(value, (sign*term[0], term[1]))
    return value
