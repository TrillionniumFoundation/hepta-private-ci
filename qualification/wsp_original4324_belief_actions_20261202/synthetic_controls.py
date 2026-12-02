"""Zero-model controls against independent exact rational series and tie cases."""
from fractions import Fraction as F
import json
import math
import random
import plan_math as pm


def reference_atanh(x):
    power = x
    result = F(0)
    for n in range(160):
        result += 2 * power / (2 * n + 1)
        power *= x * x
    remainder = 2 * power / (321 * (1 - x * x))
    return result, result + remainder


def reference_log(q):
    value = (1 + F(q)) / (1 - F(q))
    exponent = 0
    while value >= 2:
        value /= 2
        exponent += 1
    lo, hi = reference_atanh((value - 1) / (value + 1))
    two_lo, two_hi = reference_atanh(F(1, 3))
    return lo + exponent * two_lo, hi + exponent * two_hi


def main():
    reports = []
    cases = (0.0, math.nextafter(0.0, 1.0), 2**-30, 0.5, 0.999, math.nextafter(1.0, 0.0))
    for q in cases:
        lo, hi = pm.log_threshold(q)
        ref_lo, ref_hi = reference_log(q)
        assert F(lo, pm.GRID) <= ref_lo <= ref_hi <= F(hi, pm.GRID)
        for terminal in (False, True):
            rhs, interval = pm.inner_rhs(q, terminal)
            assert interval == (lo, hi)
            mathematical = -ref_hi if terminal else ref_lo
            assert F(rhs) <= mathematical - pm.ERROR_EXACT - pm.MARGIN
        reports.append({"q_word":pm.words([q]), "grid_width":hi-lo, "reference_enclosed":True})
    assert pm.choose([0.0, -0.0, 0.0, 0.0, 0.0, 0.0], [True]*6) == 0
    assert pm.choose([0.0, 0.5, -1.0, -1.0, 0.5, -0.5], [True]*6) == 1
    assert pm.choose([0.0, 0.0, 0.0, 0.0, -0.5, 0.5], [True]*6) == 5
    generator = random.Random(127)
    for _ in range(20):
        left = [generator.uniform(-1,1) for _ in range(49)]
        right = [generator.uniform(-8,8) for _ in range(49)]
        expected = sum((F(a)*F(b) for a,b in zip(left,right)),F(0))
        assert pm.dyadic_dot(left,pm.ratios(right)) == expected
    radius, square = pm.radius([(-1)**i*i/48 for i in range(49)])
    assert F(math.nextafter(radius,-math.inf))**2 < square <= F(radius)**2
    assert F(pm.ERROR_UPPER) >= pm.ERROR_EXACT
    print(json.dumps({"schema":"hepta.b49.synthetic-controls.v1","log_references":reports,
        "first_legal_strict_tie_cases":3,"exact_dot_independent_cases":20,
        "source_only_minimal_radius":True,"affine_roundoff_outward":True,
        "model_calls":0,"solver_calls":0,"private_inputs":0,"pass":True},indent=2))


if __name__ == "__main__":
    main()
