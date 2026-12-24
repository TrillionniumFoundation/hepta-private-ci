"""Charged exact rational primitives; no file, model, or process operations."""
from fractions import Fraction
import time

CAPS = dict(fraction_returns=50000, operations=200000, bits=32768, raw_input_bits=4096, seconds=10)


class BudgetExceeded(RuntimeError):
    pass


class InvalidInput(ValueError):
    pass


class Book:
    def __init__(self, purpose):
        self.purpose = purpose
        self.started = time.monotonic_ns()
        self.operations = self.fraction_attempts = self.fraction_returns = 0
        self.checkpoints = self.max_bits = self.max_input_bits = 0
        self.kinds = {}
        self.first_error = None

    def error(self, error):
        if self.first_error is None:
            self.first_error = dict(type=type(error).__name__, message=str(error))

    def time_check(self):
        self.checkpoints += 1
        if time.monotonic_ns() - self.started >= CAPS["seconds"] * 1000000000:
            error = BudgetExceeded("cooperative_exact_arithmetic_deadline")
            self.error(error)
            raise error

    def tick(self, kind):
        if self.first_error is not None:
            raise BudgetExceeded("book_stopped_after_first_error")
        self.time_check()
        if self.operations >= CAPS["operations"]:
            error = BudgetExceeded("registered_operation_cap")
            self.error(error)
            raise error
        self.operations += 1
        self.kinds[kind] = self.kinds.get(kind, 0) + 1

    def need(self, condition, label):
        self.tick("check")
        if not condition:
            error = InvalidInput(label)
            self.error(error)
            raise error

    def fraction(self, kind, operation):
        self.tick(kind)
        if self.fraction_attempts >= CAPS["fraction_returns"]:
            error = BudgetExceeded("fraction_attempt_cap")
            self.error(error)
            raise error
        self.fraction_attempts += 1
        value = operation()
        self.fraction_returns += 1
        if type(value) is not Fraction:
            raise TypeError("exact_Fraction_return")
        bits = max(abs(value.numerator).bit_length(), value.denominator.bit_length())
        self.max_bits = max(self.max_bits, bits)
        if bits > CAPS["bits"]:
            error = BudgetExceeded("returned_fraction_bit_cap")
            self.error(error)
            raise error
        self.time_check()
        return value

    def read(self, value, raw_input=False):
        self.need(type(value) is list and len(value) == 2, "rational_pair")
        n, d = value
        self.need(type(n) is int and type(d) is int, "integer_pair_not_bool")
        bits = max(abs(n).bit_length(), abs(d).bit_length())
        self.max_input_bits = max(self.max_input_bits, bits)
        limit = CAPS["raw_input_bits"] if raw_input else CAPS["bits"]
        self.need(bits <= limit and d > 0, "bounded_positive_denominator")
        q = self.fraction("construct", lambda: Fraction(n, d))
        self.need(q.numerator == n and q.denominator == d, "canonical_rational_pair")
        return q

    def add(self, a, b):
        return self.fraction("add", lambda: a + b)

    def sub(self, a, b):
        return self.fraction("sub", lambda: a - b)

    def mul(self, a, b):
        return self.fraction("mul", lambda: a * b)

    def div(self, a, b):
        self.need(b.numerator != 0, "nonzero_exact_divisor")
        return self.fraction("div", lambda: a / b)

    def neg(self, a):
        return self.fraction("neg", lambda: -a)

    def absolute(self, a):
        return self.fraction("abs", lambda: abs(a))

    def equal(self, a, b):
        self.tick("eq")
        value = a == b
        self.time_check()
        return value

    def greater(self, a, b):
        self.tick("gt")
        value = a > b
        self.time_check()
        return value

    def dot(self, a, b, zero):
        self.need(len(a) == len(b), "dot_shape")
        value = zero
        for x, y in zip(a, b):
            value = self.add(value, self.mul(x, y))
        return value

    def encode(self, q):
        self.tick("encode")
        return [q.numerator, q.denominator]

    def report(self):
        return dict(purpose=self.purpose, caps=dict(CAPS), operations=self.operations,
            operation_kinds=dict(self.kinds), fraction_attempts=self.fraction_attempts,
            fraction_returns=self.fraction_returns, max_returned_bits=self.max_bits,
            max_input_bits=self.max_input_bits, checkpoints=self.checkpoints,
            elapsed_ns=time.monotonic_ns()-self.started, first_error=self.first_error,
            scope="Registered rational primitives/checks/encoding; not Python instructions or GCD bit operations.")


def inputs(document, book):
    book.need(type(document) is dict and set(document) == {"schema", "B", "b0"},
              "exact_input_fields")
    book.need(document["schema"] == "hepta.sparse-nullspace.input.v1", "input_schema")
    raw_B, raw_b = document["B"], document["b0"]
    book.need(type(raw_B) is list and len(raw_B) == 3
              and all(type(row) is list and len(row) == 32 for row in raw_B), "B_3_by_32")
    book.need(type(raw_b) is list and len(raw_b) == 32, "b0_32")
    B = [[book.read(x, raw_input=True) for x in row] for row in raw_B]
    b = [book.read(x, raw_input=True) for x in raw_b]
    return B, b, book.read([0, 1], raw_input=True), book.read([1, 1], raw_input=True)


def stopped(book, error, partial):
    book.error(error)
    return dict(schema="hepta.sparse-nullspace.result.v1", complete=False,
        status=("incomplete" if isinstance(error, BudgetExceeded) else
                "rejected" if isinstance(error, InvalidInput) else "failed"),
        certificate=None, partial=partial, cost=book.report(), failure=book.first_error)
