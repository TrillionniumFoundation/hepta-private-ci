"""Bounded exact arithmetic for the finite control study, not a runtime owner."""
from collections import Counter
from fractions import Fraction
import re
import time


class Refusal(Exception):
    def __init__(self, code, message):
        super().__init__(message)
        self.code = code


class Budget:
    def __init__(self, limit=250000, seconds=10, clock=time.monotonic):
        self.limit = limit
        self.clock = clock
        self.deadline = clock() + seconds
        self.attempted = 0
        self.completed = 0
        self.counts = Counter()
        self.provisional = None

    def begin(self, operation):
        self.attempted += 1
        if self.attempted > self.limit:
            raise Refusal('WORK_LIMIT', 'declared arithmetic/control work exhausted')
        if self.clock() >= self.deadline:
            raise Refusal('DEADLINE', 'original monotonic deadline reached')
        return operation

    def end(self, operation, value):
        self.completed += 1
        self.counts[operation] += 1
        if isinstance(value, Fraction) and max(
            value.numerator.bit_length(), value.denominator.bit_length()
        ) > 4096:
            raise Refusal('RATIONAL_SIZE', 'intermediate exceeds 4096-bit profile')
        return value

    def tick(self, operation):
        return self.end(self.begin(operation), None)

    def add(self, a, b):
        op = self.begin('add')
        return self.end(op, a + b)

    def sub(self, a, b):
        op = self.begin('subtract')
        return self.end(op, a - b)

    def mul(self, a, b):
        op = self.begin('multiply')
        return self.end(op, a * b)

    def div(self, a, b):
        op = self.begin('divide')
        if b == 0:
            raise Refusal('ZERO_DIVISOR', 'zero exact divisor')
        return self.end(op, a / b)

    def dot(self, a, b):
        if len(a) != len(b):
            raise Refusal('DIMENSION', 'dot-product dimensions differ')
        value = Fraction(0)
        for x, y in zip(a, b):
            value = self.add(value, self.mul(x, y))
        return value

    def parse(self, value):
        op = self.begin('input_rational')
        if not isinstance(value, str) or len(value) > 160 or re.fullmatch(
            r'-?(?:0|[1-9][0-9]*)(?:/[1-9][0-9]*)?', value
        ) is None:
            raise Refusal('INPUT_ENCODING', 'exact canonical rational string required')
        try:
            answer = Fraction(value)
        except (ValueError, ZeroDivisionError) as error:
            raise Refusal('INPUT_ENCODING', str(error)) from error
        if str(answer) != value or max(
            answer.numerator.bit_length(), answer.denominator.bit_length()
        ) > 256:
            raise Refusal('INPUT_ENCODING', 'noncanonical or oversized rational')
        return self.end(op, answer)

    def snapshot(self):
        return {'attempted': self.attempted, 'completed': self.completed,
                'operations': dict(sorted(self.counts.items())),
                'limit': self.limit, 'provisional': self.provisional,
                'unmeasured_inside_primitive': ['integer arithmetic', 'GCD', 'allocation'],
                'hardware_instructions': None}


def solve_square(matrix, rhs, budget):
    """Exact pivoted Gauss-Jordan. Singular bases are a normal enumeration case."""
    budget.tick('linear_system')
    n = len(rhs)
    if n == 0 or any(len(row) != n for row in matrix) or len(matrix) != n:
        raise Refusal('DIMENSION', 'nonempty square system required')
    rows = [list(row) + [value] for row, value in zip(matrix, rhs)]
    for column in range(n):
        pivot = None
        for index in range(column, n):
            budget.tick('pivot_comparison')
            if rows[index][column] != 0:
                pivot = index
                break
        if pivot is None:
            return None
        rows[column], rows[pivot] = rows[pivot], rows[column]
        scale = rows[column][column]
        rows[column] = [budget.div(value, scale) for value in rows[column]]
        for index in range(n):
            if index == column:
                continue
            scale = rows[index][column]
            rows[index] = [budget.sub(value, budget.mul(scale, base))
                           for value, base in zip(rows[index], rows[column])]
    return [row[-1] for row in rows]


def encode(value):
    if isinstance(value, Fraction):
        return str(value)
    if isinstance(value, dict):
        return {str(key): encode(item) for key, item in value.items()}
    if isinstance(value, (tuple, list)):
        return [encode(item) for item in value]
    return value
