"""Exact dyadic distance bounds; independent of the field implementation."""
from fractions import Fraction

SCALE = 1 << 149
SQUARED_SCALE = 1 << 298
UNIT = Fraction(1, 1 << 53)
GAMMA130 = 130*UNIT/(1-130*UNIT)


def integer_row(row):
    result = []
    for value in row:
        numerator, denominator = float(value).as_integer_ratio()
        if SCALE % denominator:
            raise ValueError("finite F32 dyadic required")
        result.append(numerator*(SCALE//denominator))
    return result


def thresholds(radii2):
    result = []
    for value in radii2:
        radius = Fraction.from_float(float(value))
        if radius <= 0:
            raise ValueError("positive finite squared radius required")
        outer = radius*SQUARED_SCALE/(1-GAMMA130)
        inner = radius*SQUARED_SCALE/(1+GAMMA130)
        result.append((outer.numerator//outer.denominator,
                       -(-inner.numerator//inner.denominator)))
    return result


def classify(hidden, center, threshold):
    """Return outside/inside/rounding_band and exact coordinate-term count.

    Nonnegative partial sums greater than floor(R^2*2^298) prove exclusion.
    Inside decisions require every coordinate and the separate upper-error bound.
    The caller verifies equal dimension and finite F32 input arrays.
    """
    outer_floor, inner_ceil = threshold
    total = 0
    for index, (h, c) in enumerate(zip(hidden, center)):
        delta = h-c
        total += delta*delta
        if total > outer_floor:
            return "outside", index+1
    return ("inside" if total < inner_ceil else "rounding_band"), len(hidden)
