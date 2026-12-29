"""Bounded V3 qualification; no V2 suite or legacy 128-case replay."""
import json
import math
import sys
import unittest

import mpmath as mp
from scipy.optimize import brentq

if __package__:
    from .moment_risk_v3 import DriverV3, from_moments_v3
else:
    from moment_risk_v3 import DriverV3, from_moments_v3

OBSERVATIONS = []


def reference(mean, variance, driver, reward, candidate):
    with mp.workdps(900):
        dt, rho, curvature, beta = map(mp.mpf, (driver.dt, driver.rho, driver.curvature, driver.beta))
        rhs = mp.mpf(mean) + dt * mp.mpf(reward) - beta * dt * (mp.sqrt(1 + mp.mpf(variance) / dt) - 1)
        normalization = abs(rhs) or mp.mpf(1)
        def f(u):
            return ((1 + dt * rho) * u + dt * curvature * mp.log(mp.cosh(u)) - rhs) / normalization
        def derivative(u):
            return (1 + dt * rho + dt * curvature * mp.tanh(u)) / normalization
        return +mp.findroot(f, mp.mpf(candidate), df=derivative, solver="newton",
                            tol=mp.mpf("1e-150"), maxsteps=80)


class MomentRiskV3Tests(unittest.TestCase):
    def assert_reference(self, label, mean, variance=0., driver=None, reward=0.):
        driver = DriverV3() if driver is None else driver
        result = from_moments_v3(mean, variance, driver, reward)
        self.assertEqual(result["schema"], "hepta.moment-risk-numerics.v3")
        self.assertTrue(all(math.isfinite(v) for v in result.values() if isinstance(v, (int, float))))
        expected = reference(mean, variance, driver, reward, result["value"])
        with mp.workdps(900):
            error = abs(mp.mpf(result["value"]) - expected)
            ulps = error / mp.mpf(math.ulp(result["value"]))
            OBSERVATIONS.append({"label": label, "input": {"mean": mean, "variance": variance,
                "reward": reward, "dt": driver.dt, "rho": driver.rho,
                "curvature": driver.curvature, "beta": driver.beta}, "result": result,
                "reference_root": mp.nstr(expected, 80), "absolute_error": mp.nstr(error, 40),
                "root_error_ulps": mp.nstr(ulps, 40)})
            self.assertLessEqual(ulps, 8)
        return result

    def test_sqrt_rhs_cancellation(self):
        result = self.assert_reference("sqrt_rhs_cancellation", 2.**-54, 2.**-53,
                                      DriverV3(dt=1., rho=0., curvature=0., beta=1.))
        self.assertGreater(result["value"], 0.)
        self.assertGreater(result["rhs"], 0.)

    def test_large_coefficient_ln2_cancellation(self):
        b = 5e307
        result = self.assert_reference("large_coefficient_ln2_cancellation", float(-b * math.log(2.)),
                                      driver=DriverV3(dt=1., rho=b, curvature=b, beta=0.))
        self.assertLess(result["value"], -18.)
        self.assertGreater(result["value"], -19.)

    def test_both_half_subnormal_ties_rejected(self):
        driver = DriverV3(dt=1., rho=1., curvature=0., beta=0.)
        for mean in (math.ulp(0.), -math.ulp(0.)):
            with self.subTest(mean=mean), self.assertRaisesRegex(ValueError, "nonzero root"):
                from_moments_v3(mean, 0., driver)

    def test_exact_identity_subnormal_and_extreme(self):
        driver = DriverV3(dt=1., rho=0., curvature=0., beta=0.)
        for mean in (0., math.ulp(0.), -math.ulp(0.), sys.float_info.max, -sys.float_info.max):
            with self.subTest(mean=mean):
                result = from_moments_v3(mean, 0., driver)
                self.assertEqual((result["value"], result["implicit_residual"]), (mean, 0.))

    def test_original_overflow_both_signs(self):
        for mean in (1.5e308, -1.5e308):
            with self.subTest(mean=mean):
                self.assert_reference("original_overflow_" + str(mean), mean)

    def test_ordinary_high_precision_and_brent(self):
        driver = DriverV3()
        for mean, variance, reward in ((-2., 1., -.1), (0., 3., 0.), (2., .5, .1)):
            with self.subTest(mean=mean):
                result = self.assert_reference("ordinary_" + str(mean), mean, variance, driver, reward)
                rhs = mean + driver.dt * reward - driver.beta * driver.dt * (math.sqrt(1 + variance / driver.dt) - 1)
                expected = brentq(lambda u: (1 + driver.dt * driver.rho) * u
                    + driver.dt * driver.curvature * math.log(math.cosh(u)) - rhs,
                    -50., 50., xtol=5e-15, rtol=1e-14)
                self.assertLess(abs(result["value"] - expected), 2e-13)

    def test_exact_partial_sum_cancellation(self):
        maximum = sys.float_info.max
        driver = DriverV3(dt=1., rho=0., curvature=0., beta=maximum)
        result = from_moments_v3(maximum, 3., driver, maximum)
        self.assertEqual((result["value"], result["rhs"], result["penalty"]), (maximum,) * 3)

    def test_invalid_inputs_and_explicit_version(self):
        for mean in (True, "1", math.nan, math.inf, complex(1, 0)):
            with self.subTest(mean=mean), self.assertRaises(ValueError):
                from_moments_v3(mean, 0., DriverV3())
        with self.assertRaises(ValueError):
            from_moments_v3(0., 0., object())
        with self.assertRaises(ValueError):
            from_moments_v3(0., -1., DriverV3())
        for fields in ({"dt": 0.}, {"rho": .1, "curvature": .2}, {"beta": -1.},
                       {"dt": 2., "rho": sys.float_info.max, "curvature": 0.}):
            with self.subTest(fields=fields), self.assertRaises(ValueError):
                DriverV3(**fields)

    def test_unrepresentable_derived_domain(self):
        tiny, maximum = math.ulp(0.), sys.float_info.max
        cases = [(0., maximum, DriverV3(dt=tiny, rho=0., curvature=0.), 0.),
                 (0., tiny, DriverV3(dt=1., rho=0., curvature=0., beta=tiny), 0.),
                 (maximum, 0., DriverV3(dt=1., rho=0., curvature=0., beta=0.), maximum)]
        for mean, variance, driver, reward in cases:
            with self.subTest(mean=mean, variance=variance), self.assertRaises(ValueError):
                from_moments_v3(mean, variance, driver, reward)


if __name__ == "__main__":
    run = unittest.main(verbosity=2, exit=False)
    print(json.dumps({"schema": "hepta.moment-risk-v3.bounded-unit-results.v1",
        "methods": run.result.testsRun, "failures": len(run.result.failures),
        "errors": len(run.result.errors), "skipped": len(run.result.skipped),
        "all_passed": run.result.wasSuccessful(), "high_precision_digits": 900,
        "observations": OBSERVATIONS}, indent=2, allow_nan=False))
    raise SystemExit(0 if run.result.wasSuccessful() else 1)
