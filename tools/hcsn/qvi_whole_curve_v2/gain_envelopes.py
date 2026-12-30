"""Sign-aware softplus bounds on an explicit quadratic parameter curve."""
from fractions import Fraction as F
from curve_envelope import quadratic_tube, softplus_bound


def signed_softplus_bound(base, first, second, radius):
    if not all(isinstance(x, F) for x in (base, first, second, radius)) or radius <= 0:
        raise ValueError("exact rational quadratic curve required")
    old = softplus_bound(quadratic_tube(base, first, second, radius))
    spread = radius * abs(first) + radius * radius * abs(second) / 2
    upper, lower = base + spread, base - spread
    if lower < -600 or upper > 65536:
        raise ValueError("raw gain tube leaves the frozen reviewed domain")
    d1, d2 = abs(first) + radius * abs(second), abs(second)
    primal = min(old[0], F(7, 10) + max(upper, F(0)))
    sigmoid, curvature = F(1), F(1, 4)
    if upper <= 0:
        m = (-upper).numerator // (-upper).denominator
        b = F(1, 1 << m)
        primal = min(primal, b)
        sigmoid = b / (1 + b)
        curvature = b / (1 + b) ** 2
    result = (primal, sigmoid * d1, sigmoid * d2 + curvature * d1 * d1)
    if any(not 0 <= new <= previous for new, previous in zip(result, old)):
        raise AssertionError("signed primitive does not refine the old majorant")
    return result

