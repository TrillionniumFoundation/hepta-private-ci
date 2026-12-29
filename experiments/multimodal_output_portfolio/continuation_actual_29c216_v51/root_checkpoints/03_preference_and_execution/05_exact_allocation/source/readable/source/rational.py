"""Finite exact arithmetic shared only as a representation/size boundary."""
from fractions import Fraction

INPUT_BITS = 256
INTERMEDIATE_BITS = 4096


def require(ok, message):
    if not ok:
        raise ValueError(message)


def fraction(pair):
    require(type(pair) is list and len(pair) == 2, "Explicit rational pair")
    n, d = pair
    require(type(n) is int and type(d) is int and d > 0
            and n.bit_length() <= INPUT_BITS and d.bit_length() <= INPUT_BITS,
            "Bounded exact integers, no float/bool")
    return Fraction(n, d)


def vector(raw, n=4):
    require(type(raw) is list and len(raw) == n, "Fixed vector width")
    return tuple(fraction(x) for x in raw)


class Arithmetic:
    def __init__(self, limit, guard):
        require(type(limit) is int and 0 < limit <= 100000, "Explicit arithmetic cap")
        self.limit, self.guard, self.count = limit, guard, 0

    def record(self, x):
        self.count += 1
        require(self.count <= self.limit, "Predeclared rational operation cap")
        require(type(x) is Fraction and x.numerator.bit_length() <= INTERMEDIATE_BITS
                and x.denominator.bit_length() <= INTERMEDIATE_BITS,
                "Exact intermediate bit bound")
        if self.count % 64 == 0:
            self.guard()
        return x

    def operands(self, a, b):
        require(all(type(x) is Fraction and x.numerator.bit_length() <= INTERMEDIATE_BITS
                    and x.denominator.bit_length() <= INTERMEDIATE_BITS for x in (a, b)),
                "Every arithmetic operand is a bounded exact rational")

    def add(self, a, b):
        self.operands(a, b); return self.record(a + b)
    def sub(self, a, b):
        self.operands(a, b); return self.record(a - b)
    def mul(self, a, b):
        self.operands(a, b); return self.record(a * b)
    def div(self, a, b):
        self.operands(a, b)
        require(b != 0, "No zero pivot/divisor")
        return self.record(a / b)

    def dot(self, a, b):
        require(len(a) == len(b), "Exact dot dimensions")
        value = Fraction()
        for x, y in zip(a, b):
            value = self.add(value, self.mul(x, y))
        return value


def projected(value):
    if type(value) is Fraction:
        require(value.numerator.bit_length() <= INTERMEDIATE_BITS
                and value.denominator.bit_length() <= INTERMEDIATE_BITS, "Output rational bit cap")
        return {"rational": [value.numerator, value.denominator]}
    if type(value) is tuple:
        return {"tuple": [projected(x) for x in value]}
    if type(value) is list:
        return [projected(x) for x in value]
    if type(value) is dict:
        require(all(type(k) is str for k in value), "Exact string-key object")
        return {k: projected(v) for k, v in value.items()}
    if value is None or type(value) in (str, int, bool):
        return value
    raise TypeError("No float/model/implicit output conversion")
