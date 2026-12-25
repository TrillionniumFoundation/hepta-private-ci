"""Separate pre-reserved arithmetic for saved per-input MAC and vertex rows."""
from fractions import Fraction as F
import math
from e96_arithmetic import Arithmetic, BITS, need

ROW_CAPS = dict(fraction_checks=15000000, dyadic_inputs=0, dyadic_operations=4000000,
                count_products=0, anchor_roundings_attempted=0, anchor_roundings_returned=0)


class RowArithmetic(Arithmetic):
    def __init__(self, checkpoint):
        super().__init__(checkpoint)
        self.returned = self.refused = 0
        self.first_error = None
        self.zero = self.constant(0)

    def bump(self, key):
        if key not in ROW_CAPS or self.counts[key] >= ROW_CAPS[key]:
            self.refused += 1
            raise ValueError("row_arithmetic_cap:" + key)
        self.counts[key] += 1
        if self.counts[key] & 4095 == 0:
            self.checkpoint()

    def call(self, label, action):
        try:
            self.bump("fraction_checks")
            value = action()
            self.returned += 1
            need(type(value) is F, "row_exact_Fraction")
            bits = max(abs(value.numerator).bit_length(), value.denominator.bit_length())
            self.maximum_fraction_bits = max(self.maximum_fraction_bits, bits)
            need(bits <= BITS, "row_fraction_bit_cap")
            return value
        except BaseException as error:
            if self.first_error is None:
                self.first_error = dict(operation=label, type=type(error).__name__, message=str(error))
            raise

    def constant(self, n, d=1): return self.call("constant", lambda: F(n, d))
    def add(self, a, b): return self.call("add", lambda: a+b)
    def sub(self, a, b): return self.call("sub", lambda: a-b)
    def mul(self, a, b): return self.call("mul", lambda: a*b)
    def neg(self, a): return self.call("neg", lambda: -a)
    def absolute(self, a): return self.call("absolute", lambda: abs(a))
    def div(self, a, b): return self.call("div", lambda: a/b)
    def to_fraction(self, a): return self.call("dyadic_to_fraction", lambda: F(a[0], 1 << a[1]))

    def floating(self, value):
        need(type(value) is float and math.isfinite(value), "finite_saved_word")
        return self.call("F64_to_fraction", lambda: F.from_float(value))

    def parse(self, value):
        need(type(value) is dict and set(value) == {"numerator_hex", "denominator_hex"},
             "row_fraction_fields")
        parts = []
        for name in ("numerator_hex", "denominator_hex"):
            text = value[name]
            need(type(text) is str and 0 < len(text) <= 4099, "row_fraction_input_length")
            number = int(text, 16)
            need(hex(number) == text and abs(number).bit_length() <= BITS, "row_fraction_input_bits")
            parts.append(number)
        need(parts[1] > 0, "row_positive_denominator")
        result = self.call("parse", lambda: F(*parts))
        need((result.numerator, result.denominator) == tuple(parts), "row_reduced_fraction")
        return result

    def report(self):
        return dict(counts=dict(self.counts), caps=dict(ROW_CAPS),
            returned_fractions=self.returned, refused=self.refused, first_error=self.first_error,
            bit_cap=BITS, maximum_fraction_bits=self.maximum_fraction_bits,
            maximum_dyadic_bits=self.maximum_dyadic_bits,
            scope="New Fraction attempts reserved before their operation; returned values checked. "
                  "Dyadic differences use the unchanged original implementation. Fixed literal "
                  "Fraction constructors in the pinned vertex kernel are separately declared. "
                  "JSON, comparisons, GCD, integer shifts and Python internals are not scalar-operation counts.")
