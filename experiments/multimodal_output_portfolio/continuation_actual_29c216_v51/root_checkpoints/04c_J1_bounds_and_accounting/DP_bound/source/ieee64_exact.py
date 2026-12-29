"""Finite binary64 RNE with integers/Fraction only; no host float arithmetic.

This is a mathematical word evaluator, not a native-worker invocation.
Nonzero negative rationals that underflow produce negative zero. Exact rational
arithmetic identifies both zeros; the proof uses order, not signed-zero replay.
"""
from fractions import Fraction as F

MAX_INTEGER_BITS = 8192


def need(value, message):
    if not value:
        raise ValueError(message)


def bounded(value):
    need(type(value) is F and max(abs(value.numerator).bit_length(),
        value.denominator.bit_length()) <= MAX_INTEGER_BITS, 'Bounded exact rational')
    return value


def power2(exponent):
    need(type(exponent) is int and -4096 <= exponent <= 4096, 'Bounded binary exponent')
    return F(1 << exponent) if exponent >= 0 else F(1, 1 << -exponent)


def word(text):
    need(type(text) is str and len(text) == 16
        and all(c in '0123456789abcdef' for c in text), 'Canonical big-endian F64 word')
    value = int(text, 16)
    need((value >> 52) & 2047 != 2047, 'Finite F64 word')
    return value


def hexword(value):
    need(type(value) is int and 0 <= value < 1 << 64, 'F64 bit pattern')
    need((value >> 52) & 2047 != 2047, 'Finite F64 result')
    return format(value, '016x')


def exact(value):
    value = word(value) if type(value) is str else value
    hexword(value)
    exponent, fraction = (value >> 52) & 2047, value & ((1 << 52) - 1)
    result = F(fraction) * power2(-1074) if exponent == 0 else F((1 << 52) | fraction) * power2(exponent - 1075)
    return bounded(-result if value >> 63 else result)


def rne(value):
    value = bounded(value)
    if value == 0:
        return 0
    sign = int(value < 0)
    numerator, denominator = abs(value.numerator), value.denominator
    exponent = numerator.bit_length() - denominator.bit_length()
    below = numerator < denominator << exponent if exponent >= 0 else numerator << -exponent < denominator
    if below:
        exponent -= 1
    quantum = max(-1074, exponent - 52)
    if quantum >= 0:
        scaled_numerator, scaled_denominator = numerator, denominator << quantum
    else:
        scaled_numerator, scaled_denominator = numerator << -quantum, denominator
    quotient, remainder = divmod(scaled_numerator, scaled_denominator)
    quotient += int(2 * remainder > scaled_denominator
        or (2 * remainder == scaled_denominator and quotient & 1))
    if quotient == 0:
        return sign << 63
    if quotient >= 1 << 53:
        need(quotient == 1 << 53, 'At most one normal rounding carry')
        quotient >>= 1
        quantum += 1
    if quotient < 1 << 52:
        need(quantum == -1074, 'Subnormal quantum')
        result = (sign << 63) | quotient
    else:
        field = quantum + 1075
        need(1 <= field < 2047, 'Finite normal rounding domain')
        result = (sign << 63) | (field << 52) | (quotient - (1 << 52))
    hexword(result)
    return result


class Words:
    def __init__(self, cap=128):
        self.cap, self.trace = cap, []

    def op(self, name, kind, left, right):
        need(len(self.trace) < self.cap and kind in ('add', 'sub', 'mul', 'div'), 'Finite word-operation budget')
        a, b = exact(left), exact(right)
        if kind == 'add':
            raw = a + b
        elif kind == 'sub':
            raw = a - b
        elif kind == 'mul':
            raw = a * b
        else:
            need(b != 0, 'Nonzero divisor')
            raw = a / b
        out = rne(raw)
        self.trace.append({'name': name, 'operation': kind,
            'left_word': hexword(left), 'right_word': hexword(right), 'output_word': hexword(out)})
        return out


def compensated_two(first, second, operations):
    """Literal original CompensatedSum on two fixed positive scaled words."""
    total = correction = 0
    for i, value in enumerate((first, second)):
        prefix = 'scaled_total.' + str(i)
        nxt = operations.op(prefix + '.next', 'add', total, value)
        if abs(exact(total)) >= abs(exact(value)):
            part = operations.op(prefix + '.sub', 'sub', total, nxt)
            delta = operations.op(prefix + '.delta', 'add', part, value)
        else:
            part = operations.op(prefix + '.sub', 'sub', value, nxt)
            delta = operations.op(prefix + '.delta', 'add', part, total)
        correction = operations.op(prefix + '.correction', 'add', correction, delta)
        total = nxt
    return operations.op('scaled_total.finish', 'add', total, correction)
