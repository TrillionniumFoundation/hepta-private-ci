"""Independent exact positive-series enclosure, source-only and unexecuted."""
from fractions import Fraction

def reference_exp64(x):
    """Return exact lower/upper bounds for exp(x), for Fraction x in [-4,4].

    No dyadic projection, directed recurrence, exp/log or F64 operation.
    This is an independent numerical reference, not a machine-codec bound.
    """
    if type(x) is not Fraction:
        raise TypeError("An exact Fraction input is required")
    if abs(x) > 4:
        raise ValueError("The fixed reference domain is [-4,4]")
    if max(x.numerator.bit_length(),x.denominator.bit_length()) > 512:
        raise ValueError("The bounded reference input exceeds 512 bits")
    a = abs(x)
    term = Fraction(1)
    lower = term
    for k in range(1,65):
        term = term*a/Fraction(k)
        lower += term
    term65 = term*a/Fraction(65)
    upper = lower + term65/(1-a/Fraction(66))
    if x < 0:
        return Fraction(1)/upper, Fraction(1)/lower
    return lower, upper
