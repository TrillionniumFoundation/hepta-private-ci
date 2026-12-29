"""Bounded exact arithmetic and JSON evidence, using only the standard library."""
from dataclasses import dataclass
from fractions import Fraction
import json
import time


class AdmissionError(ValueError):
    def __init__(self, code, message):
        self.code = code
        super().__init__(message)


class ResourceFailure(RuntimeError):
    def __init__(self, code, message):
        self.code = code
        super().__init__(message)


def plain(value):
    if type(value) is Fraction:
        return [value.numerator, value.denominator]
    if isinstance(value, dict):
        return {str(k): plain(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [plain(v) for v in value]
    if value is None or type(value) in (str, int, bool):
        return value
    raise TypeError("Unsupported evidence value; floats are not exact rational inputs")


def canonical(value):
    return json.dumps(plain(value), sort_keys=True, ensure_ascii=True,
                      separators=(",", ":"), allow_nan=False).encode("ascii")


@dataclass(frozen=True)
class Limits:
    operations: int = 100000
    intermediate_bits: int = 4096
    input_bits: int = 256

    def __post_init__(self):
        for name, ceiling in (("operations", 100000), ("intermediate_bits", 4096),
                              ("input_bits", 256)):
            value = getattr(self, name)
            if type(value) is not int or not 1 <= value <= ceiling:
                raise AdmissionError("invalid_limits", "Limits may only tighten the frozen profile")


class Arithmetic:
    """Counts this API's admitted operations; it does not claim CPU instruction counts."""
    def __init__(self, limits=None, *, deadline=None, clock=time.monotonic, emit=None):
        self.limits = limits or Limits()
        self.deadline, self.clock = deadline, clock
        self.emit = emit or (lambda event: None)
        self.entered = self.returned = self.validated = self.refused = 0
        self.maximum_bits = 0
        self.last_operation = None

    def snapshot(self):
        return {"entered": self.entered, "returned": self.returned,
                "validated": self.validated, "refused": self.refused,
                "maximum_bits": self.maximum_bits, "last_operation": self.last_operation,
                "operation_cap": self.limits.operations,
                "intermediate_bit_cap": self.limits.intermediate_bits,
                "input_bit_cap": self.limits.input_bits}

    def event(self, stage, **payload):
        self.emit({"stage": stage, "arithmetic": self.snapshot(), **plain(payload)})

    def _enter(self, name):
        if self.deadline is not None and self.clock() >= self.deadline:
            self.refused += 1
            raise ResourceFailure("deadline", "Cooperative arithmetic deadline reached before operation")
        if self.entered >= self.limits.operations:
            self.refused += 1
            raise ResourceFailure("operation_cap", "Exact operation quota exhausted before operation")
        self.entered += 1
        self.last_operation = name

    def _operand(self, value):
        if type(value) is not Fraction:
            raise TypeError("Internal arithmetic operands must be exact Fraction objects")
        if max(abs(value.numerator).bit_length(), value.denominator.bit_length()) > self.limits.intermediate_bits:
            self.refused += 1
            raise ResourceFailure("operand_bits", "Operand exceeds the frozen arithmetic domain")

    def _finish(self, value):
        self.returned += 1
        if type(value) is Fraction:
            bits = max(abs(value.numerator).bit_length(), value.denominator.bit_length())
            self.maximum_bits = max(self.maximum_bits, bits)
            if bits > self.limits.intermediate_bits:
                self.event("arithmetic_result_outside_bit_cap", result=value, result_bits=bits)
                raise ResourceFailure("intermediate_bits", "Returned exact result exceeds the bit cap")
        self.validated += 1
        return value

    def input(self, pair, field):
        if type(pair) is not list or len(pair) != 2 or any(type(v) is not int for v in pair):
            raise AdmissionError("rational_pair", field+" must be [integer numerator,positive integer denominator]")
        n, d = pair
        if d <= 0:
            raise AdmissionError("denominator", field+" has a nonpositive denominator")
        if max(abs(n).bit_length(), d.bit_length()) > self.limits.input_bits:
            raise AdmissionError("input_bits", field+" exceeds the exact input word limit")
        self._enter("input_fraction")
        return self._finish(Fraction(n, d))

    def binary(self, name, left, right):
        self._operand(left); self._operand(right)
        self._enter(name)
        if name == "add":
            answer = left + right
        elif name == "subtract":
            answer = left - right
        elif name == "multiply":
            answer = left * right
        elif name == "divide":
            if right == 0:
                raise ArithmeticError("Division by zero is not an infeasibility result")
            answer = left / right
        elif name == "compare":
            answer = (left > right) - (left < right)
        else:
            raise ValueError("Unknown exact arithmetic operation")
        return self._finish(answer)

    def add(self, x, y): return self.binary("add", x, y)
    def sub(self, x, y): return self.binary("subtract", x, y)
    def mul(self, x, y): return self.binary("multiply", x, y)
    def div(self, x, y): return self.binary("divide", x, y)
    def cmp(self, x, y): return self.binary("compare", x, y)

    def total(self, values):
        result = Fraction(0)
        for value in values:
            result = self.add(result, value)
        return result
