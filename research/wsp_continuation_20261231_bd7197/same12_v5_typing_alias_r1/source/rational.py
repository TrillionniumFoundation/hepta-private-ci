"""Bounded exact arithmetic for a separately admitted same12 experiment.
Importing this module does not inspect inputs or run the experiment.
"""
from fractions import Fraction as Q
import hashlib
import json
import time

N = 12
INPUT_BITS = 32768
STATE_BITS = 65536
WORK_BITS = 131073
ARITHMETIC_CAP = 300000000

class LimitStop(RuntimeError):
    """Finite resource stop, never a proof of infeasibility."""

def need(ok, code):
    if not ok:
        raise ValueError(code)

def bounded(value, bits=WORK_BITS):
    need(type(value) is Q, "EXACT_FRACTION_NOT_FLOAT")
    if max(abs(value.numerator).bit_length(), value.denominator.bit_length()) > bits:
        raise LimitStop("RATIONAL_SIZE_LIMIT")
    return value

def qwire(value):
    bounded(value)
    return {"numerator_hex": format(value.numerator, "x"),
            "denominator_hex": format(value.denominator, "x")}

def ready(value):
    if type(value) is Q:
        return qwire(value)
    if type(value) is dict:
        need(all(type(k) is str for k in value), "STRING_JSON_KEYS")
        return {k: ready(v) for k, v in value.items()}
    if type(value) in (tuple, list):
        return [ready(v) for v in value]
    need(value is None or type(value) in (str, int, bool, float), "JSON_VALUE_TYPE")
    return value

def wire(value):
    return (json.dumps(ready(value), sort_keys=True, separators=(",", ":"),
                       ensure_ascii=True, allow_nan=False) + "\n").encode("ascii")

def digest(value):
    return hashlib.sha256(wire(value)).hexdigest()

class Arithmetic:
    def __init__(self, deadline, counts=None):
        need(type(deadline) in (int, float), "DEADLINE_NUMBER")
        self.deadline = deadline
        self.arm_deadline = None
        self.counts = {} if counts is None else counts

    def due(self):
        now = time.monotonic()
        if now >= self.deadline:
            raise LimitStop("GLOBAL_WORK_DEADLINE")
        if self.arm_deadline is not None and now >= self.arm_deadline:
            raise LimitStop("ARM_ACCEPTANCE_DEADLINE")

    def mark(self, key, amount=1, cap=None):
        need(type(key) is str and type(amount) is int and amount >= 0, "COUNTER_SCHEMA")
        new = self.counts.get(key, 0) + amount
        if cap is not None and new > cap:
            raise LimitStop("COUNT_LIMIT_" + key)
        self.counts[key] = new

    def check(self, value, bits=WORK_BITS):
        self.due()
        return bounded(value, bits)

    def _op(self, name, left, right):
        self.due()
        bounded(left); bounded(right)
        self.mark("rational_binary_operations_attempted", cap=ARITHMETIC_CAP)
        self.mark(name + "_attempted")
        if name == "add":
            value = left + right
        elif name == "sub":
            value = left - right
        elif name == "mul":
            value = left * right
        elif name == "div":
            need(right != 0, "NONZERO_DIVISOR")
            value = left / right
        else:
            raise ValueError("UNKNOWN_ARITHMETIC")
        bounded(value)
        self.mark("rational_binary_operations_completed")
        self.mark(name + "_completed")
        return value

    def add(self, left, right):
        return self._op("add", left, right)

    def sub(self, left, right):
        return self._op("sub", left, right)

    def mul(self, left, right):
        return self._op("mul", left, right)

    def div(self, left, right):
        return self._op("div", left, right)

    def total(self, values):
        answer = Q()
        for value in values:
            answer = self.add(answer, value)
        return answer

    def dot(self, left, right):
        need(len(left) == len(right) and len(left) <= 24, "BOUNDED_DOT_DIMENSION")
        self.mark("dot_calls_attempted")
        answer = self.total(self.mul(x, y) for x, y in zip(left, right))
        self.mark("dot_calls_completed")
        return answer

    def state(self, point):
        need(type(point) is tuple and len(point) == N, "EXACT_STATE_SHAPE")
        for value in point:
            self.check(value, STATE_BITS)
        return point

    def row(self, row, point, category):
        self.mark(category + "_row_checks_attempted")
        value = self.add(row["constant"], self.dot(row["coefficients"], point))
        self.mark(category + "_row_checks_completed")
        return value

    def independent_row(self, row, point):
        need(type(row) is tuple and len(row) == 3, "PHYSICAL_ROW_TUPLE")
        self.mark("physical_independent_row_checks_attempted")
        value = row[1]
        for j in range(N - 1, -1, -1):
            value = self.add(value, self.mul(row[2][j], point[j]))
        self.mark("physical_independent_row_checks_completed")
        return value
