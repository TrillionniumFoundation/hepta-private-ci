"""Bounded exact arithmetic instrumentation, not a model or risk evaluator."""
from fractions import Fraction as Q
from time import monotonic
from fixed_spec import RATIONAL_BITS, POLYNOMIAL_TERMS, COMPUTE_WALL_SECONDS

class BudgetExceeded(RuntimeError):
    pass

class Work:
    def __init__(self, name, operation_limit, started):
        self.name = name
        self.operation_limit = operation_limit
        self.started = started
        self.counts = {"add":0, "multiply":0, "divide":0}
        self.maximum_rational_bits = 0
        self.maximum_polynomial_terms = 0

    def deadline(self):
        if monotonic()-self.started > COMPUTE_WALL_SECONDS:
            raise BudgetExceeded("fixed total wall budget")

    def seen(self, value):
        if type(value) not in (Q, int):
            raise TypeError("exact rational only")
        value = Q(value)
        bits = max(abs(value.numerator).bit_length(), value.denominator.bit_length())
        self.maximum_rational_bits = max(self.maximum_rational_bits, bits)
        if bits > RATIONAL_BITS:
            raise BudgetExceeded("fixed rational bit budget")
        return value

    def tick(self, name):
        self.counts[name] += 1
        total = sum(self.counts.values())
        if total > self.operation_limit:
            raise BudgetExceeded("fixed "+self.name+" fraction operation budget")
        if total % 1024 == 0:
            self.deadline()

    def add(self, a, b):
        self.tick("add")
        return self.seen(a+b)

    def mul(self, a, b):
        self.tick("multiply")
        return self.seen(a*b)

    def div(self, a, b):
        self.tick("divide")
        if b == 0:
            raise ZeroDivisionError("exact denominator")
        return self.seen(a/b)

    def size(self, value):
        self.maximum_polynomial_terms = max(self.maximum_polynomial_terms, len(value))
        if len(value) > POLYNOMIAL_TERMS:
            raise BudgetExceeded("fixed sparse polynomial term budget")
        self.deadline()
        return value

    def snapshot(self):
        return {"name":self.name, "fraction_operations":dict(self.counts),
                "operation_limit":self.operation_limit,
                "maximum_rational_bits":self.maximum_rational_bits,
                "maximum_polynomial_terms":self.maximum_polynomial_terms}
