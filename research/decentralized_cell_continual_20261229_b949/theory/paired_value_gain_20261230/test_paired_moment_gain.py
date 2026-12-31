"""Exact complete-distribution controls with nonzero risk aversion."""
from fractions import Fraction as F
from math import isqrt
import json
import time
import unittest

from paired_value_gain import ClipProfile, Interval, net_gain, paired_backup_gain
from paired_moment_gain import paired_phi_gain

P = (F(8, 17), F(9, 17))
OLD = (F(-1), F(0))
NEW = (F(-1, 2), F(-1, 2))
OBSERVATIONS = []


def point(x):
    return Interval(F(x), F(x))


def actual(outcomes, fee=F(0)):
    mean = sum((p * v for p, v in zip(P, outcomes)), F(0))
    variance = sum((p * (v - mean) ** 2 for p, v in zip(P, outcomes)), F(0))
    square = 1 + variance
    n, d = isqrt(square.numerator), isqrt(square.denominator)
    if n * n != square.numerator or d * d != square.denominator:
        raise ValueError("this independent reference requires an exact rational square")
    phi = mean - (F(n, d) - 1)
    value = max(F(-1), min(F(0), (phi - fee) / 2))
    return mean, variance, phi - fee, value


def bound_and_actual(before, after, fee=F(0)):
    old, new = actual(before, fee), actual(after, fee)
    input_gain = paired_phi_gain(point(new[0] - old[0]), point(new[1] - old[1]),
                                 magnitude=F(1), beta=F(1))
    profile = ClipProfile.ndu(magnitude=F(1), rho=F(1), lam=F(0), threshold=point(-2))
    bound = paired_backup_gain(point(old[2]), input_gain, profile)
    gain = new[3] - old[3]
    OBSERVATIONS.append({"old": [str(x) for x in before], "new": [str(x) for x in after],
                         "fee": str(fee), "bound": [str(bound.lo), str(bound.hi)],
                         "actual_gain": str(gain), "input_gain": [str(input_gain.lo), str(input_gain.hi)]})
    return bound, gain


class MomentGainTests(unittest.TestCase):
    def test_nonuniform_change_can_improve_risk_adjusted_complete_value(self):
        bound, actual_gain = bound_and_actual(OLD, NEW)
        self.assertEqual(actual_gain, F(3, 68))
        self.assertEqual(bound, Interval(F(47, 1156), F(55, 1156)))
        self.assertGreater(bound.lo, 0)
        self.assertLess(actual(NEW)[0], actual(OLD)[0])
        self.assertLessEqual(bound.lo, actual_gain)
        self.assertLessEqual(actual_gain, bound.hi)

    def test_reverse_risk_change_has_a_strict_negative_upper_bound(self):
        bound, actual_gain = bound_and_actual(NEW, OLD)
        self.assertEqual(actual_gain, F(-3, 68))
        self.assertLess(bound.hi, 0)
        self.assertLessEqual(bound.lo, actual_gain)
        self.assertLessEqual(actual_gain, bound.hi)

    def test_clipping_and_additional_cost_each_prevent_false_acceptance(self):
        clipped, actual_gain = bound_and_actual(OLD, NEW, F(2))
        self.assertEqual((clipped, actual_gain), (point(0), F(0)))
        gross, _ = bound_and_actual(OLD, NEW)
        self.assertLess(net_gain(gross, point(F(1, 8))).hi, 0)


if __name__ == "__main__":
    started = time.monotonic()
    run = unittest.main(verbosity=2, exit=False)
    result = {"tests_run": run.result.testsRun, "failures": len(run.result.failures),
              "errors": len(run.result.errors), "passed": run.result.wasSuccessful(),
              "elapsed_seconds": time.monotonic() - started, "observations": OBSERVATIONS,
              "scope": "fixed exact two-outcome PMF; beta=1, lambda=0; no natural/model claim",
              "model_calls": 0, "native_calls": 0, "training_runs": 0,
              "original_finite_belief_update_calls": 0}
    print(json.dumps(result, sort_keys=True))
    raise SystemExit(0 if result["passed"] else 1)
