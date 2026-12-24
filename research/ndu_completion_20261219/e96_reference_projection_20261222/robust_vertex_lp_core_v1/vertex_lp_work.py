"""Exact adapter to the frozen Bland primitives; no implicit execution or IO."""
from fractions import Fraction as F
from margin_simplex import Arithmetic, SCALAR_CAP, clean, subtract_multiple

ZERO, ONE = F(0), F(1)
INPUT_BITS, RETURN_BITS = 16384, 32768
INPUT_RECORD_CAP, PIVOT_CAP, ROUND_CAP, ACTIVE_CAP = 500000, 20000, 128, 256


class Incomplete(RuntimeError):
    pass


def need(condition, label):
    if not condition:
        raise ValueError(label)


def record(value):
    need(type(value) is F, "exact_record")
    return {"numerator_hex": hex(value.numerator), "denominator_hex": hex(value.denominator)}


class Work(Arithmetic):
    """Unchanged registered mul/sub/div; explicit new returned-value profile."""
    def __init__(self, checkpoint, role):
        super().__init__(checkpoint)
        self.role, self.parsed_records, self.maximum_input_bits = role, 0, 0
        self.completed_pivots = 0

    def checked(self, value):
        self.checked_values += 1
        need(type(value) is F, "exact_Fraction")
        bits = max(abs(value.numerator).bit_length(), value.denominator.bit_length())
        self.largest_bits = max(self.largest_bits, bits)
        if bits > RETURN_BITS:
            raise Incomplete("returned_fraction_32768_bit_cap")
        return value

    def read(self, raw, bits=INPUT_BITS):
        need(type(raw) is dict and set(raw) == {"numerator_hex", "denominator_hex"},
             "canonical_hex_fraction_record")
        need(bits in (INPUT_BITS, RETURN_BITS), "declared_record_bit_profile")
        if self.parsed_records >= INPUT_RECORD_CAP:
            raise Incomplete("parsed_record_cap")
        self.parsed_records += 1
        if self.parsed_records % 256 == 1:
            self.checkpoint()
        nraw, draw = raw["numerator_hex"], raw["denominator_hex"]
        need(type(nraw) is type(draw) is str and len(nraw) <= (bits+3)//4+3
             and len(draw) <= (bits+3)//4+2, "bounded_record_text")
        n, d = int(nraw, 16), int(draw, 16)
        found = max(abs(n).bit_length(), abs(d).bit_length())
        self.maximum_input_bits = max(self.maximum_input_bits, found)
        need(found <= bits and d > 0 and hex(n) == nraw and hex(d) == draw,
             "canonical_bounded_integers")
        value = self.checked(F(n, d))
        need(value.numerator == n and value.denominator == d, "reduced_fraction_record")
        return value

    def neg(self, a):
        return self.operation("sub", ZERO, a)

    def add(self, a, b):
        return self.operation("sub", a, self.neg(b))

    def sub(self, a, b):
        return self.operation("sub", a, b)

    def mul(self, a, b):
        return self.operation("mul", a, b)

    def div(self, a, b):
        need(b != 0, "nonzero_exact_divisor")
        return self.operation("div", a, b)

    def absolute(self, a):
        return self.checked(abs(a))

    def total(self, values):
        value = ZERO
        for item in values:
            value = self.add(value, item)
        return value

    def dot(self, left, right):
        need(len(left) == len(right), "exact_dot_shape")
        value = ZERO
        for a, b in zip(left, right, strict=True):
            value = self.add(value, self.mul(a, b))
        return value

    def report(self):
        result = super().report()
        result.update(role=self.role, parsed_records=self.parsed_records,
            completed_pivots=self.completed_pivots,
            maximum_input_bits=self.maximum_input_bits,
            input_bits=INPUT_BITS, returned_bits=RETURN_BITS,
            registered_scalar_cap=SCALAR_CAP, parsed_record_cap=INPUT_RECORD_CAP,
            scope="Original registered mul/sub/div; add uses two sub operations. "
                  "Canonical input constructions and checked abs counted separately. "
                  "Not all Python comparisons, integer temporaries, allocations or GCD work.")
        return result
