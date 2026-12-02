"""Exact affine bounds, first-index ties and dyadic arithmetic controls."""
from fractions import Fraction as F
import json
import math
import random
import plan_math as pm


def main():
    assert pm.ETA == F(1, 2**1075) > 0 and float(pm.ETA) == 0
    expected = (F(100, 2**53)*392 + F(100, 2**1075))/(1-F(100, 2**53))
    assert pm.ERROR_EXACT == expected and F(pm.ERROR_UPPER) >= expected
    assert F(math.nextafter(pm.ERROR_UPPER, -math.inf)) < expected
    checked = 0
    for value in (0., 2**-40, .125, .5, .75, 1.):
        for bound in (F(value)-F(pm.ERROR_UPPER)-pm.MARGIN,
                      -F(value)-F(pm.ERROR_UPPER)-pm.MARGIN,
                      -2*F(pm.ERROR_UPPER)-pm.MARGIN):
            lower = pm.directed(bound, False)
            assert F(lower) <= bound < F(math.nextafter(lower, math.inf))
            checked += 1
    rng = random.Random(20261202)
    for _ in range(100):
        left = [rng.uniform(-1, 1) for _ in range(48)] + [1.]
        right = [rng.uniform(-8, 8) for _ in range(49)]
        reference = sum((F(a)*F(b) for a,b in zip(left, right)), F(0))
        assert pm.dyadic_dot(left, pm.ratios(right)) == reference
    legal = [True] * 6
    assert pm.choose([0, .5, .5, .4, -.5, .5], legal) == 1
    assert pm.choose([0, 0, -1, -1, 0, 0], legal) == 0
    assert pm.choose([0, .1, .2, .3, -.5, .5], legal) == 5
    legal[1] = False
    assert pm.choose([0, .5, .5, .4, -.5, .5], legal) == 2
    try:
        pm.dyadic_dot([0.]*48, pm.ratios([0.]*49))
    except AssertionError:
        pass
    else:
        raise AssertionError("truncated dot accepted")
    print(json.dumps({"schema": "hepta.row11-q147.arithmetic-controls.v1", "pass": True,
        "exact_subnormal_roundoff_term_retained": True, "directed_RHS_cases": checked,
        "independent_dyadic_dot_cases": 100, "first_index_ties_and_dimension_guard": True,
        "solver_calls": 0, "model_calls": 0, "private_inputs": 0}))


if __name__ == "__main__":
    main()
