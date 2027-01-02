"""Exact real-arithmetic effect of a mixture-only edit on a common state."""

from fractions import Fraction
import math


def rational(value):
    if type(value) is int or type(value) is Fraction:
        return Fraction(value)
    if type(value) is float and math.isfinite(value):
        return Fraction.from_float(value)
    raise ValueError("finite explicit real coefficient required")


def effect_intervals(memory_rows, old_weights, new_weights, *, lower, upper):
    """Return tight intervals on the declared independent memory-coordinate box.

    The caller establishes identical core, rates and complete readout matrices.
    This routine describes exact arithmetic on stored coefficients. It neither
    grants model adoption nor bounds runtime floating-point rounding error.
    """
    old = tuple(map(rational, old_weights))
    new = tuple(map(rational, new_weights))
    low, high = rational(lower), rational(upper)
    if not old or len(old) != len(new) or low >= high:
        raise ValueError("matching nonempty profiles and nondegenerate box required")
    if any(x <= 0 for x in old + new):
        raise ValueError("positive stored mixture coefficients required")
    delta = tuple(b - a for a, b in zip(old, new, strict=True))
    results = []
    for raw in memory_rows:
        row = tuple(map(rational, raw))
        if len(row) != 4:
            raise ValueError("four explicit memory channels required")
        coefficients = tuple(2 * w * change for w in row for change in delta)
        minimum = sum((c * (low if c >= 0 else high) for c in coefficients), Fraction())
        maximum = sum((c * (high if c >= 0 else low) for c in coefficients), Fraction())
        results.append(
            {
                "minimum": minimum,
                "maximum": maximum,
                "protected": all(c == 0 for c in coefficients),
            }
        )
    return results

