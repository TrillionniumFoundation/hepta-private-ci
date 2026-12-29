"""Exact dyadic/Fraction operations with explicit attempted-work and bit limits."""
from fractions import Fraction as Q
import time

INTEGER_BITS = 16384
COLUMN_ARITHMETIC_CAP = 2000000
HEAD_ARITHMETIC_CAP = 16000000
QUALIFICATION_ARITHMETIC_CAP = 20000000
ITERATION_CAP = 128


class Invalid(ValueError):
    pass


class Limited(RuntimeError):
    pass


class InternalFailure(RuntimeError):
    pass


class Work:
    def __init__(self, *, deadline, emit, total_cap=QUALIFICATION_ARITHMETIC_CAP,
                 column_cap=COLUMN_ARITHMETIC_CAP, bit_cap=INTEGER_BITS, head_cap=HEAD_ARITHMETIC_CAP):
        if (type(total_cap) is not int or not 0 <= total_cap <= QUALIFICATION_ARITHMETIC_CAP
                or type(column_cap) is not int or not 0 <= column_cap <= COLUMN_ARITHMETIC_CAP
                or type(bit_cap) is not int or not 1 <= bit_cap <= INTEGER_BITS
                or type(head_cap) is not int or not 0 <= head_cap <= HEAD_ARITHMETIC_CAP):
            raise Invalid("Work limits must only tighten the fixed protocol")
        self.deadline = deadline
        self.emit = emit
        self.total_cap = total_cap
        self.column_cap = column_cap
        self.bit_cap = bit_cap
        self.head_cap = head_cap
        self.head_start = None
        self.head_identity = None
        self.counts = {"arithmetic_attempts":0,"rational_checks":0,"dot_products":0,
            "linear_solves":0,"pivots":0,"rank_tests":0,"ldl_factorizations":0,
            "iterations":0,"columns_started":0,"columns_completed":0,"columns_failed":0,
            "kkt_checks":0,"float_parses":0,"direction_float_conversions":0,
            "candidate_coordinates":0,"candidate_trust_rows":0,"max_integer_bits_seen":0}
        self.column = None
        self.column_arithmetic = 0

    def tick(self, key, amount=1):
        if key not in self.counts or type(amount) is not int or amount < 0:
            raise Invalid("Unknown work counter")
        self.counts[key] += amount
        if key == "arithmetic_attempts":
            self.column_arithmetic += amount if self.column is not None else 0
            if (self.counts[key] > self.total_cap or self.column_arithmetic > self.column_cap
                    or (self.head_start is not None and self.counts[key]-self.head_start>self.head_cap)):
                self.emit("work_refused", reason="arithmetic_cap", counts=dict(self.counts),
                          column=self.column, column_arithmetic=self.column_arithmetic)
                raise Limited("Exact arithmetic work cap exhausted")
        if time.monotonic() > self.deadline:
            self.emit("work_refused", reason="cooperative_deadline", counts=dict(self.counts),
                      column=self.column)
            raise Limited("Cooperative deadline reached")

    def checked(self, x):
        self.tick("rational_checks")
        if type(x) is not Q:
            raise Invalid("The exact interface accepts Fraction, not float/int/bool")
        bits = max(abs(x.numerator).bit_length(), x.denominator.bit_length())
        self.counts["max_integer_bits_seen"] = max(self.counts["max_integer_bits_seen"], bits)
        if bits > self.bit_cap:
            self.emit("work_refused", reason="integer_bits", bits=bits, cap=self.bit_cap,
                      numerator_hex=format(x.numerator,"x"), denominator_hex=format(x.denominator,"x"),
                      counts=dict(self.counts), column=self.column)
            raise Limited("Exact rational integer-bit cap exceeded")
        return x

    def begin_head(self, identity):
        if self.head_start is not None or self.column is not None:
            raise Invalid("Nested head scope is forbidden")
        self.head_start = self.counts["arithmetic_attempts"]
        self.head_identity = identity
        self.emit("head_scope_started",identity=identity,arithmetic_cap=self.head_cap)

    def end_head(self, completed):
        if self.head_start is None:
            raise InternalFailure("No active head scope")
        identity=self.head_identity
        amount=self.counts["arithmetic_attempts"]-self.head_start
        self.head_start=None
        self.head_identity=None
        self.emit("head_scope_finished",identity=identity,completed=completed,
                  arithmetic_attempts=amount,counts=dict(self.counts))

    def begin_column(self, identity):
        if self.column is not None:
            raise Invalid("A column is already active")
        self.column = identity
        self.column_arithmetic = 0
        self.tick("columns_started")
        self.emit("column_started", identity=identity, counts=dict(self.counts))

    def end_column(self, completed):
        identity, amount = self.column, self.column_arithmetic
        if identity is None:
            raise InternalFailure("No active column to close")
        self.counts["columns_completed" if completed else "columns_failed"] += 1
        self.column = None
        self.column_arithmetic = 0
        self.emit("column_finished", identity=identity, completed=completed,
                  arithmetic_attempts=amount, counts=dict(self.counts))

    def binary(self, a, b, operation):
        self.checked(a); self.checked(b); self.tick("arithmetic_attempts")
        if operation == "add": result = a+b
        elif operation == "sub": result = a-b
        elif operation == "mul": result = a*b
        elif operation == "div":
            if b == 0: raise InternalFailure("Exact division by zero")
            result = a/b
        else: raise Invalid("Unknown arithmetic operation")
        return self.checked(result)

    def add(self,a,b): return self.binary(a,b,"add")
    def sub(self,a,b): return self.binary(a,b,"sub")
    def mul(self,a,b): return self.binary(a,b,"mul")
    def div(self,a,b): return self.binary(a,b,"div")

    def total(self, values):
        out = Q()
        for value in values: out = self.add(out,value)
        return out

    def dot(self,a,b):
        if len(a) != len(b): raise Invalid("Dot dimension differs")
        self.tick("dot_products")
        return self.total(self.mul(x,y) for x,y in zip(a,b))
