"""Exact dyadic stored-readout kernel for a separately frozen audit.

No model execution, gradients, random generation or approximate arithmetic.
The factory snapshots the supplied field objects. Every read checks identity,
shape, dtype and all field bytes before using cached exact coefficients.
"""
import math
from fractions import Fraction

U = Fraction(1, 2**53)
GAMMA = 99 * U / (1 - 99 * U)
TINY = Fraction(196, 2**1074)


def dyadic(value):
    value = float(value)
    if not math.isfinite(value):
        raise ValueError("Nonfinite dyadic input")
    numerator, denominator = value.as_integer_ratio()
    exponent = denominator.bit_length() - 1
    if denominator != 1 << exponent:
        raise ValueError("Expected power-of-two denominator")
    return numerator, exponent


class PreparedField:
    def __init__(self, field):
        if tuple(field.shape) != (2, 48):
            raise ValueError("Expected two-by-48 field")
        self.field = field
        self.dtype = field.dtype.str
        self.snapshot = field.tobytes(order="C")
        pairs = [[dyadic(field[row, col]) for col in range(48)]
                 for row in range(2)]
        self.exponent = max(k for row in pairs for _, k in row)
        a0, a1 = [[n << (self.exponent - k) for n, k in row]
                  for row in pairs]
        self.weight_integer = tuple(y - x for x, y in zip(a0, a1))
        self.absolute_integer = tuple(abs(x) + abs(y) for x, y in zip(a0, a1))
        denominator = 1 << self.exponent
        self.weights = tuple(Fraction(n, denominator) for n in self.weight_integer)

    def require_unchanged(self, field):
        if (field is not self.field or tuple(field.shape) != (2, 48)
                or field.dtype.str != self.dtype
                or field.tobytes(order="C") != self.snapshot):
            raise ValueError("Prepared field identity or bytes changed")


def make_stored_readout(fields):
    """Return an original-signature closure for the supplied fixed fields.

    fields is a mapping with NumPy-compatible (2,48) arrays as values.
    Field selection is by live object identity; no values are inferred,
    optimized, clipped or converted back to F32 during an evaluation.
    """
    prepared = {}
    for field in fields.values():
        key = id(field)
        if key not in prepared:
            prepared[key] = PreparedField(field)
    gamma_n, gamma_d = GAMMA.numerator, GAMMA.denominator
    tiny_n, tiny_d = TINY.numerator, TINY.denominator
    tiny_k = tiny_d.bit_length() - 1
    assert tiny_d == 1 << tiny_k

    def stored_readout(field, h, observed):
        record = prepared.get(id(field))
        if record is None:
            raise ValueError("Field was not prepared")
        record.require_unchanged(field)
        if len(h) != 48:
            raise ValueError("Expected 48 design values")
        pairs = [dyadic(value) for value in h]
        h_k = max(k for _, k in pairs)
        design = [n << (h_k - k) for n, k in pairs]
        common_k = record.exponent + h_k
        exact_n = sum(x * w for x, w in zip(design, record.weight_integer))
        scale_n = sum(abs(x) * a for x, a in zip(design, record.absolute_integer))
        exact = Fraction(exact_n, 1 << common_k)

        # gamma*scale + tiny, combined as integers before one reduction.
        bound_k = max(common_k, tiny_k)
        bound_n = ((gamma_n * scale_n << (bound_k - common_k))
                   + (tiny_n * gamma_d << (bound_k - tiny_k)))
        bound_d = gamma_d << bound_k
        bound = Fraction(bound_n, bound_d)

        # Compare exactly; do not round the observed error or tolerance.
        observed_n, observed_k = dyadic(observed)
        difference_k = max(common_k, observed_k)
        difference_n = abs((observed_n << (difference_k - observed_k))
                           - (exact_n << (difference_k - common_k)))
        assert difference_n * bound_d <= bound_n * (1 << difference_k)
        return exact, list(record.weights), bound

    return stored_readout
