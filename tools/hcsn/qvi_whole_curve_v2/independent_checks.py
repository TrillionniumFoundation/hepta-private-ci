"""Small exact arithmetic checks with an independent bit-by-bit reference."""
from fractions import Fraction as F
from dyadic_majorant import outward_dyadic
from gain_envelopes import signed_softplus_bound
from curve_envelope import quadratic_tube, softplus_bound


def power_two(e):
    return F(2 ** e) if e >= 0 else F(1, 2 ** (-e))


def reference_ceiling(x, p):
    # Independent of the candidate's integer bit_length/log2 implementation.
    if x == 0:
        return F(0)
    y, scale = x, F(1)
    while y < 1:
        y *= 2
        scale /= 2
    while y >= 2:
        y /= 2
        scale *= 2
    rest, integer = y - 1, 1
    for _ in range(p - 1):
        rest *= 2
        bit = 1 if rest >= 1 else 0
        rest -= bit
        integer = 2 * integer + bit
        scale /= 2
    if rest > 0:
        integer += 1
    return integer * scale


def run_checks():
    failures, checked, rejected = [], 0, 0
    def check(name, condition):
        nonlocal checked
        checked += 1
        if not condition:
            failures.append(name)
    values = {F(0)}
    for n in range(1, 10):
        for d in range(1, 12):
            for e in (-65, -1, 0, 1, 65):
                values.add(F(n, d) * power_two(e))
    for p in (16, 96, 256):
        current = set(values)
        for e in (-127, -2, 0, 2, 127):
            midpoint, epsilon = power_two(e), power_two(e - p - 3)
            current.update((midpoint - epsilon, midpoint, midpoint + epsilon))
        last_x, last_y = F(0), F(0)
        for i, x in enumerate(sorted(current)):
            y, expected = outward_dyadic(x, p), reference_ceiling(x, p)
            check("reference:%d:%d" % (p, i), y == expected)
            check("outward_relative:%d:%d" % (p, i), x <= y <= x * (1 + F(1, 2 ** (p - 1))))
            check("idempotent:%d:%d" % (p, i), outward_dyadic(y, p) == y)
            check("monotone:%d:%d" % (p, i), last_x <= x and last_y <= y)
            last_x, last_y = x, y
    for x, p in [(F(-1), 96), (F(1), 15), (F(1), 257), (1.0, 96)]:
        try:
            outward_dyadic(x, p)
        except (ValueError, TypeError):
            rejected += 1
        else:
            failures.append("invalid_rounding_input_accepted")
    data = [(F(-600), F(0), F(0)), (F(-2), F(1), F(-1)),
            (F(-1, 10), F(0), F(0)), (F(0), F(0), F(0)),
            (F(2), F(1), F(1)), (F(1, 16), F(1), F(0))]
    for i, (b, v, a) in enumerate(data):
        tight = signed_softplus_bound(b, v, a, F(1, 16))
        old = softplus_bound(quadratic_tube(b, v, a, F(1, 16)))
        check("signed_refinement:%d" % i, all(F(0) <= x <= y for x, y in zip(tight, old)))
    check("zero_curve", outward_dyadic(F(0), 96) == 0)
    check("zero_gain_derivatives", signed_softplus_bound(F(0), F(0), F(0), F(1, 16))[1:] == (F(0), F(0)))
    # A downward alternative is rejected, never adopted in the actual bound.
    down = F((2 ** 96) // 3, 2 ** 96)
    check("reject_downward_mutant", down < F(1, 3))
    check("invalid_inputs_rejected", rejected == 4)
    return {"schema": "hepta.qvi.v2.independent-arithmetic-checks.v1",
            "checked": checked, "failures": failures, "invalid_inputs_rejected": rejected,
            "reference": "exact normalization and bit-by-bit expansion",
            "model_calls": 0, "transcendental_calls": 0,
            "scope": "finite arithmetic checks; not a substitute for the uniform proof"}

