"""Exact rational intervals and metered arithmetic for one fixed reset study.

This is research code. It does not grant model selection or production authority.
Counters count named source operations, not machine instructions or internal GCDs.
"""
from fractions import Fraction
import time


class Refusal(Exception):
    def __init__(self, code, detail=""):
        super().__init__(code + (": " + detail if detail else ""))
        self.code = code


class Meter:
    def __init__(self, maximum=5000000, deadline=None, clock=time.monotonic):
        self.maximum = maximum
        self.deadline = deadline
        self.clock = clock
        self.attempted = {}
        self.completed = {}
        self.max_fraction_bits = 0

    def begin(self, name):
        self.attempted[name] = self.attempted.get(name, 0) + 1
        if self.deadline is not None and self.clock() >= self.deadline:
            raise Refusal("DEADLINE", name)
        if sum(self.attempted.values()) > self.maximum:
            raise Refusal("WORK_BUDGET", name)

    def finish(self, name):
        self.completed[name] = self.completed.get(name, 0) + 1

    def event(self, name):
        self.begin(name)
        self.finish(name)

    def fraction(self, value):
        bits = max(abs(value.numerator).bit_length(), value.denominator.bit_length())
        self.max_fraction_bits = max(self.max_fraction_bits, bits)
        if bits > 4096:
            raise Refusal("FRACTION_WIDTH", str(bits))
        return value

    def snapshot(self):
        return {
            "attempted": dict(self.attempted), "completed": dict(self.completed),
            "attempted_total": sum(self.attempted.values()),
            "completed_total": sum(self.completed.values()),
            "maximum": self.maximum, "max_fraction_bits": self.max_fraction_bits,
            "counter_scope": "named source operations; internal Fraction/GCD work is timed but not instruction-counted",
        }


class Arithmetic:
    def __init__(self, meter):
        self.meter = meter

    def operation(self, name, left, right):
        self.meter.begin(name)
        if name == "add":
            value = left + right
        elif name == "sub":
            value = left - right
        elif name == "mul":
            value = left * right
        elif name == "div":
            if right == 0:
                raise Refusal("ZERO_DENOMINATOR")
            value = left / right
        else:
            raise ValueError(name)
        value = self.meter.fraction(value)
        self.meter.finish(name)
        return value

    def add(self, a, b):
        return self.operation("add", a, b)

    def sub(self, a, b):
        return self.operation("sub", a, b)

    def mul(self, a, b):
        return self.operation("mul", a, b)

    def div(self, a, b):
        return self.operation("div", a, b)

    def cmp(self, a, b):
        self.meter.begin("compare")
        result = (a > b) - (a < b)
        self.meter.finish("compare")
        return result

    def add_interval(self, a, b):
        return self.add(a[0], b[0]), self.add(a[1], b[1])

    def sub_interval(self, a, b):
        return self.sub(a[0], b[1]), self.sub(a[1], b[0])

    def mul_interval(self, a, b):
        values = [self.mul(x, y) for x in a for y in b]
        self.meter.event("interval_minmax")
        return min(values), max(values)

    def div_positive_interval(self, a, b):
        if self.cmp(b[0], Fraction(0)) <= 0:
            raise Refusal("NONPOSITIVE_INTERVAL_DENOMINATOR")
        reciprocal = self.div(Fraction(1), b[1]), self.div(Fraction(1), b[0])
        return self.mul_interval(a, reciprocal)

    def exp_positive(self, x, terms):
        if not isinstance(terms, int) or isinstance(terms, bool) or not 1 <= terms <= 64:
            raise Refusal("EXP_ORDER")
        if not Fraction(0) <= x <= Fraction(1):
            raise Refusal("EXP_DOMAIN")
        self.meter.event("positive_exp")
        term = total = Fraction(1)
        for k in range(1, terms + 1):
            self.meter.event("positive_exp_term")
            term = self.div(self.mul(term, x), Fraction(k))
            total = self.add(total, term)
        first_omitted = self.div(self.mul(term, x), Fraction(terms + 1))
        ratio = self.div(x, Fraction(terms + 2))
        tail = self.div(first_omitted, self.sub(Fraction(1), ratio))
        return total, self.add(total, tail)

    def exp_negative_reference(self, x, even_terms):
        if not isinstance(even_terms, int) or isinstance(even_terms, bool):
            raise Refusal("REFERENCE_EXP_ORDER")
        if not 2 <= even_terms <= 64 or even_terms % 2:
            raise Refusal("REFERENCE_EXP_ORDER")
        if not Fraction(0) <= x <= Fraction(1):
            raise Refusal("REFERENCE_EXP_DOMAIN")
        self.meter.event("negative_reference_exp")
        term = total = Fraction(1)
        for k in range(1, even_terms + 1):
            self.meter.event("negative_reference_term")
            term = self.div(self.mul(term, x), Fraction(k))
            total = self.sub(total, term) if k % 2 else self.add(total, term)
        first_omitted = self.div(self.mul(term, x), Fraction(even_terms + 1))
        return self.sub(total, first_omitted), total


def point(value):
    value = Fraction(value)
    return value, value


def interval_json(value):
    return {"lower": str(value[0]), "upper": str(value[1])}


def dyadic_interval_json(value, meter, bits=96):
    meter.event("dyadic_export")
    denominator = 1 << bits
    low = (value[0].numerator * denominator) // value[0].denominator
    high = -((-value[1].numerator * denominator) // value[1].denominator)
    return {"lower_numerator": str(low), "upper_numerator": str(high), "scale_bits": bits}
