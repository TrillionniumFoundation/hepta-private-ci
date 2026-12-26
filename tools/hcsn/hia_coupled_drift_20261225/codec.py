"""Five-coordinate HCSN drift embedded in the existing ordered RN64 dot53 ABI."""
import math
import struct

LOWER = (0., -.5, -.5, 0., 0.)
UPPER = (.8, .5, .5, 1., 1.)


def encode(fields, coefficients):
    """Serialize supplied, finite, precomputed Call/Put fields and fitted coefficients."""
    fields, coefficients = tuple(fields), tuple(coefficients)
    if len(fields) != 5 or len(coefficients) != 5:
        raise ValueError("exactly five drift fields and coefficients required")
    if not all(isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v)
               for v in fields+coefficients):
        raise ValueError("finite scalar drift values required")
    if any(v < lo or v > hi for v, lo, hi in zip(coefficients, LOWER, UPPER)):
        raise ValueError("coefficients outside the fitted force model box")
    if fields[0] != 1. or max(abs(fields[1]), abs(fields[2])) > .35 or max(fields[3:]) > 0:
        raise ValueError("declared bias, input features and negative Call/Put fields required")
    left, right = fields+(0.,)*48, coefficients+(0.,)*48
    result = 0.
    for x, w in zip(left, right):
        product = x*w
        result = result+product
    if not math.isfinite(result) or abs(result) > 2.:
        raise ValueError("drift outside the fixed finite-grid domain")
    return struct.pack("<106d", *(left+right)), result
