"""Independent exact Fraction oracle; SOURCE ONLY, not imported or run.

Pin: theory 5375b477e68ea1e8ea4c1379641544a83a0e5b71.
Only the theory/interface was read, not the primary integer kernel.
No bit-length normalization, binary long-division loop, or huge dyadic power.
This checks arithmetic, not stream provenance, ownership, or first-hit history.
"""
from fractions import Fraction

P = 27
READOUT_BITS = 20
LOW = 2**P
HIGH = 2 ** (P + 1)
MIN_E = -(2**62)
MAX_I64 = 2**63 - 1


def _integers(*values):
    if any(type(value) is not int for value in values):
        raise TypeError("exact integers required; bool is not accepted")


def _state(m, e, zero):
    _integers(m, e)
    if type(zero) is not bool:
        raise TypeError("zero must be a bool")
    if zero:
        if (m, e) != (0, 0):
            raise ValueError("zero state must be canonical m=e=0")
    elif not (LOW <= m < HIGH and MIN_E <= e <= MAX_I64):
        raise ValueError("positive state outside the arithmetic domain")


def normalize(m, e, a, d, zero=False):
    """Return {m,e,k,zero}; k=None means no positive normalization shift."""
    _state(m, e, zero)
    _integers(a, d)
    if not (1 <= d <= 2**33 and 0 <= a <= 2 * d):
        raise ValueError("multiplier outside the declared generic domain")
    if zero or a == 0:
        return {"m": 0, "e": 0, "k": None, "zero": True}

    local = Fraction(m * a, d)
    k = 0
    while local < LOW:
        local *= 2
        k -= 1
        if k < -33:
            raise ArithmeticError("normalization exceeded its proved bound")
    while local >= HIGH:
        local /= 2
        k += 1
        if k > 1:
            raise ArithmeticError("normalization exceeded its proved bound")
    mantissa = local.numerator // local.denominator
    exponent = e + k
    if not MIN_E <= exponent <= MAX_I64:
        raise OverflowError("exponent budget exhausted; no accepted update")
    if not LOW <= mantissa < HIGH:
        raise ArithmeticError("normalization invariant failed")
    return {"m": mantissa, "e": exponent, "k": k, "zero": False}


def readout(m, e, zero=False):
    """Exact floor(2**20 W), restricted to the proved first-hit arithmetic range.

    e<=-6 is checked, but this function cannot certify the prior stream.
    A zero readout does not erase an internal positive state.
    """
    _state(m, e, zero)
    if zero:
        return 0
    if e > -6:
        raise ValueError("outside the first-hit readout exponent bound")
    shift = e + READOUT_BITS
    if shift <= -(P + 1):
        return 0
    local = Fraction(m, 1)
    if shift >= 0:
        local *= 2**shift
    else:
        local /= 2 ** (-shift)
    return local.numerator // local.denominator
