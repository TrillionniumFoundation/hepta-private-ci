"""Bounded Fraction/dual arithmetic for one predeclared reference entry."""
from fractions import Fraction
import math
import time

OP_CAP = 200_000
BIT_CAP = 4096
INTERNAL_SECONDS = 30
_WORK = None


def pack(value):
    return [str(value.numerator), str(value.denominator)]


class Work:
    def __init__(self):
        self.started = time.monotonic()
        self.attempted, self.completed = {}, {}
        self.last = None

    def enter(self, tag, operands):
        self.attempted[tag] = self.attempted.get(tag, 0) + 1
        self.last = {"tag": tag, "operands": operands, "computed": False, "result": None}
        if sum(self.attempted.values()) > OP_CAP:
            raise RuntimeError("operation_cap")
        if time.monotonic() - self.started >= INTERNAL_SECONDS:
            raise TimeoutError("internal_deadline")

    def finish(self, tag):
        self.completed[tag] = self.completed.get(tag, 0) + 1

    def snapshot(self):
        return {"attempted": dict(self.attempted), "completed": dict(self.completed),
                "last_operation": self.last,
                "elapsed_seconds": time.monotonic() - self.started,
                "op_cap": OP_CAP, "bit_cap": BIT_CAP,
                "meaning": "logical bounded operations; internal Fraction gcd steps not counted"}


def initialize():
    global _WORK
    if _WORK is not None:
        raise RuntimeError("meter_already_initialized")
    _WORK = Work()
    return _WORK


def bounded(value):
    if max(abs(value.numerator).bit_length(), value.denominator.bit_length()) > BIT_CAP:
        raise OverflowError("fraction_bit_cap")
    return value


def q(numerator, denominator=1):
    if type(numerator) is not int or type(denominator) is not int:
        raise TypeError("integer_rational_input")
    _WORK.enter("construct", [str(numerator), str(denominator)])
    if max(abs(numerator).bit_length(), abs(denominator).bit_length()) > BIT_CAP:
        raise OverflowError("input_bit_cap")
    value = Fraction(numerator, denominator)
    _WORK.last.update(computed=True, result=pack(value))
    bounded(value)
    _WORK.finish("construct")
    return value


def operation(tag, left, right):
    bounded(left)
    bounded(right)
    _WORK.enter(tag, [pack(left), pack(right)])
    if tag == "add": value = left + right
    elif tag == "sub": value = left - right
    elif tag == "mul": value = left * right
    elif tag == "div": value = left / right
    else: raise ValueError("operation_tag")
    _WORK.last.update(computed=True, result=pack(value))
    bounded(value)
    _WORK.finish(tag)
    return value


def add(a, b): return operation("add", a, b)
def sub(a, b): return operation("sub", a, b)
def mul(a, b): return operation("mul", a, b)
def div(a, b): return operation("div", a, b)


def cmp(a, b):
    bounded(a)
    bounded(b)
    _WORK.enter("compare", [pack(a), pack(b)])
    result = (a > b) - (a < b)
    _WORK.last.update(computed=True, result=result)
    _WORK.finish("compare")
    return result


def maximum(values):
    iterator = iter(values)
    best = next(iterator)
    for value in iterator:
        if cmp(value, best) > 0:
            best = value
    return best


def floating(tag, function, *args):
    _WORK.enter("float:" + tag, [float(x).hex() for x in args])
    result = function(*args)
    _WORK.last.update(computed=True, result=float(result).hex())
    if not math.isfinite(result):
        raise ArithmeticError("nonfinite_float")
    _WORK.finish("float:" + tag)
    return result


class Dual:
    def __init__(self, value, derivative=None):
        self.value = bounded(value) if isinstance(value, Fraction) else q(value)
        self.derivative = q(0) if derivative is None else bounded(derivative)

    @staticmethod
    def cast(value):
        return value if isinstance(value, Dual) else Dual(value)

    def __add__(self, other):
        other = self.cast(other)
        return Dual(add(self.value, other.value), add(self.derivative, other.derivative))
    __radd__ = __add__

    def __sub__(self, other):
        other = self.cast(other)
        return Dual(sub(self.value, other.value), sub(self.derivative, other.derivative))

    def __rsub__(self, other):
        return self.cast(other).__sub__(self)

    def __mul__(self, other):
        other = self.cast(other)
        derivative = add(mul(self.derivative, other.value),
                         mul(self.value, other.derivative))
        return Dual(mul(self.value, other.value), derivative)
    __rmul__ = __mul__

    def __truediv__(self, other):
        other = self.cast(other)
        numerator = sub(mul(self.derivative, other.value),
                        mul(self.value, other.derivative))
        return Dual(div(self.value, other.value),
                    div(numerator, mul(other.value, other.value)))
