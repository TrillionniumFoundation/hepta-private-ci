"""Finite exact-reference work and admission limits; not a sandbox."""
from contextlib import contextmanager
from fractions import Fraction
import hashlib
import json
import time

MAX_DIM = 32
MAX_PARTS = 16
MAX_AXIS = MAX_DIM * MAX_PARTS
MAX_BITS = 4096
MAX_BYTES = 2 * 1024 * 1024
MAX_ARITHMETIC = 1_000_000
MAX_HASH_BYTES = 32 * 1024 * 1024
MAX_VALIDATIONS = 2_000_000


class ContractError(ValueError):
    pass


class Work:
    def __init__(self):
        self.counts = {}
        self.arithmetic = 0
        self.hash_bytes = 0
        self.validations = 0

    def count(self, name, amount=1):
        self.counts[name] = self.counts.get(name, 0) + amount

    def check(self, condition, message):
        self.validations += 1
        self.count("validation_checks")
        if self.validations > MAX_VALIDATIONS:
            raise ContractError("validation budget")
        if not condition:
            raise ContractError(message)

    def rational(self, value):
        self.check(type(value) is Fraction, "exact Fraction required")
        self.check(value.numerator.bit_length() <= MAX_BITS
                   and value.denominator.bit_length() <= MAX_BITS,
                   "canonical rational bit cap")
        return value

    def arithmetic_call(self, kind, left, right):
        self.rational(left)
        self.rational(right)
        self.arithmetic += 1
        self.count(kind + "_attempted")
        self.check(self.arithmetic <= MAX_ARITHMETIC, "arithmetic budget")
        if kind == "add":
            result = left + right
        elif kind == "subtract":
            result = left - right
        elif kind == "multiply":
            result = left * right
        elif kind == "divide":
            self.check(right != 0, "division by zero")
            result = left / right
        else:
            raise ContractError("unknown arithmetic")
        self.rational(result)
        self.count(kind + "_completed")
        return result

    def add(self, left, right):
        return self.arithmetic_call("add", left, right)

    def sub(self, left, right):
        return self.arithmetic_call("subtract", left, right)

    def mul(self, left, right):
        return self.arithmetic_call("multiply", left, right)

    def div(self, left, right):
        return self.arithmetic_call("divide", left, right)

    def digest(self, obj):
        raw = canonical_bytes(obj)
        self.hash_bytes += len(raw)
        self.count("hash_calls_attempted")
        self.count("hash_input_bytes", len(raw))
        self.check(self.hash_bytes <= MAX_HASH_BYTES, "hash input budget")
        result = hashlib.sha256(raw).hexdigest()
        self.count("hash_calls_completed")
        return result


@contextmanager
def operation(trace, label):
    if type(trace) is not dict or trace:
        raise ContractError("caller trace must be an empty plain dict")
    work = Work()
    started_wall, started_cpu = time.monotonic(), time.process_time()
    trace.update(operation=label, status="running", counts=work.counts)
    try:
        yield work
    except BaseException as error:
        trace["status"] = "failed"
        trace["error_type"] = type(error).__name__
        trace["error"] = str(error)[:512]
        raise
    else:
        trace["status"] = "completed"
    finally:
        trace["cpu_seconds"] = time.process_time() - started_cpu
        trace["wall_seconds"] = time.monotonic() - started_wall
        trace["arithmetic_attempts"] = work.arithmetic
        trace["hash_input_bytes"] = work.hash_bytes
        trace["validation_checks"] = work.validations


def canonical_bytes(value):
    raw = json.dumps(value, ensure_ascii=True, sort_keys=True,
                     separators=(",", ":"), allow_nan=False).encode("ascii")
    if len(raw) > MAX_BYTES:
        raise ContractError("canonical message byte cap")
    return raw


def rational_wire(value):
    if type(value) is not Fraction:
        raise ContractError("wire rational type")
    if (value.numerator.bit_length() > MAX_BITS
            or value.denominator.bit_length() > MAX_BITS):
        raise ContractError("wire rational bit cap")
    return [str(value.numerator), str(value.denominator)]


def vector_wire(values):
    return [rational_wire(value) for value in values]


def matrix_wire(values):
    return [vector_wire(row) for row in values]
