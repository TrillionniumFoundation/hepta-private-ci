"""Local scalar V2 regressions; independent high-precision and Brent equations."""
import math
import sys
import unittest

import mpmath as mp
from scipy.optimize import brentq

if __package__:
    from .moment_risk_v2 import DriverV2, from_moments_v2
else:
    from moment_risk_v2 import DriverV2, from_moments_v2


def reference(mean, variance, driver, reward, candidate):
    # Canonical equation, high precision and Newton: not the V2 rational
    # evaluator, sign-split logcosh, bisection or rounded intermediate RHS.
    with mp.workdps(450):
        dt, rho, curvature, beta = map(
            mp.mpf, (driver.dt, driver.rho, driver.curvature, driver.beta))
        rhs = (mp.mpf(mean) + dt * mp.mpf(reward)
               - beta * dt * (mp.sqrt(1 + mp.mpf(variance) / dt) - 1))
        scale = abs(rhs) if rhs else mp.mpf(1)

        def equation(u):
            return ((1 + dt * rho) * u
                    + dt * curvature * mp.log(mp.cosh(u)) - rhs) / scale

        def derivative(u):
            return (1 + dt * rho + dt * curvature * mp.tanh(u)) / scale

        expected = mp.findroot(equation, mp.mpf(candidate), df=derivative,
                               solver="newton", tol=mp.mpf("1e-70"), maxsteps=50)
        return +expected


class MomentRiskV2Tests(unittest.TestCase):
    def assert_reference(self, mean, variance=0.0, driver=None, reward=0.0):
        driver = DriverV2() if driver is None else driver
        result = from_moments_v2(mean, variance, driver, reward)
        self.assertEqual(result["schema"], "hepta.moment-risk-numerics.v2")
        self.assertTrue(all(math.isfinite(v) for k, v in result.items() if k != "schema"))
        expected = reference(mean, variance, driver, reward, result["value"])
        with mp.workdps(450):
            error = abs(mp.mpf(result["value"]) - expected)
            self.assertLessEqual(error, 8 * mp.mpf(math.ulp(result["value"])))
        self.assertGreaterEqual(result["implicit_residual"], 0.0)
        return result

    def test_original_positive_overflow(self):
        result = self.assert_reference(1.5e308)
        self.assertGreater(result["value"], 1e308)

    def test_extreme_both_signs(self):
        for mean in (sys.float_info.max, -sys.float_info.max,
                     -1.5e308, 1e200, -1e200):
            with self.subTest(mean=mean):
                self.assert_reference(mean)

    def test_identity_zero_subnormal_and_extreme(self):
        driver = DriverV2(dt=1.0, rho=0.0, curvature=0.0, beta=0.0)
        tiny = math.ulp(0.0)
        for mean in (0.0, tiny, -tiny, sys.float_info.min, -sys.float_info.min,
                     1.0, -1.0, sys.float_info.max, -sys.float_info.max):
            with self.subTest(mean=mean):
                result = from_moments_v2(mean, 0.0, driver)
                self.assertEqual((result["value"], result["implicit_residual"]), (mean, 0.0))
        self.assertEqual(from_moments_v2(0.0, 0.0, DriverV2())["value"], 0.0)

    def test_small_values_and_logcosh_branch(self):
        for mean in (math.ulp(0.0), -math.ulp(0.0),
                     sys.float_info.min, -sys.float_info.min,
                     1e-12, -1e-12, 1.0, -1.0, 1.3, -1.3):
            with self.subTest(mean=mean):
                self.assert_reference(mean)

    def test_equal_large_coefficients_preserve_lower_slope(self):
        driver = DriverV2(dt=1.0, rho=5e307, curvature=5e307, beta=0.0)
        for mean in (-1.5e308, -1e307, -1.0, 1.0):
            with self.subTest(mean=mean):
                self.assert_reference(mean, driver=driver)

    def test_penalty_intermediate_can_exceed_binary64(self):
        self.assert_reference(-1.0, 1e200,
                              DriverV2(dt=1.0, rho=0.4, curvature=0.15, beta=1e200))

    def test_rhs_overflowing_partial_sum_can_cancel(self):
        driver = DriverV2(dt=1.0, rho=0.0, curvature=0.0, beta=sys.float_info.max)
        result = self.assert_reference(sys.float_info.max, 3.0, driver,
                                       reward=sys.float_info.max)
        self.assertEqual(result["penalty"], sys.float_info.max)
        self.assertEqual(result["rhs"], sys.float_info.max)

    def test_ordinary_domain_against_independent_brent(self):
        driver = DriverV2()
        for mean, variance, reward in ((-4.0, 0.0, -0.2), (-2.0, 1.0, -0.1),
                                       (0.0, 3.0, 0.0), (2.0, 0.5, 0.1),
                                       (20.0, 10.0, -0.5), (-20.0, 10.0, 0.5)):
            with self.subTest(mean=mean, variance=variance):
                result = self.assert_reference(mean, variance, driver, reward)
                rhs = mean + driver.dt * reward - driver.beta * driver.dt * (
                    math.sqrt(1.0 + variance / driver.dt) - 1.0)
                expected = brentq(
                    lambda u: (1 + driver.dt * driver.rho) * u
                    + driver.dt * driver.curvature * math.log(math.cosh(u)) - rhs,
                    -50.0, 50.0, xtol=5e-15, rtol=1e-14)
                self.assertLess(abs(result["value"] - expected), 2e-13)

    def test_invalid_scalars_and_no_implicit_driver_migration(self):
        for mean in (True, "1", math.nan, math.inf, -math.inf, complex(1, 0)):
            with self.subTest(mean=mean):
                with self.assertRaises(ValueError):
                    from_moments_v2(mean, 0.0, DriverV2())
        for variance, reward in ((-1.0, 0.0), (math.inf, 0.0), (0.0, math.nan)):
            with self.subTest(variance=variance, reward=reward):
                with self.assertRaises(ValueError):
                    from_moments_v2(0.0, variance, DriverV2(), reward)
        with self.assertRaises(ValueError):
            from_moments_v2(0.0, 0.0, object())

    def test_invalid_and_unrepresentable_derived_coefficients(self):
        for fields in ({"dt": 0.0}, {"dt": math.inf}, {"dt": True},
                       {"rho": 0.1, "curvature": 0.2}, {"beta": -1.0},
                       {"dt": 2.0, "rho": sys.float_info.max, "curvature": 0.0},
                       {"dt": 1.0, "rho": sys.float_info.max,
                        "curvature": sys.float_info.max},
                       {"dt": math.ulp(0.0), "rho": math.ulp(0.0),
                        "curvature": math.ulp(0.0)}):
            with self.subTest(fields=fields):
                with self.assertRaises(ValueError):
                    DriverV2(**fields)

    def test_unrepresentable_value_domain_rejected(self):
        maximum, tiny = sys.float_info.max, math.ulp(0.0)
        identity = DriverV2(dt=1.0, rho=0.0, curvature=0.0, beta=0.0)
        cases = [
            (maximum, 0.0, identity, maximum),
            (0.0, maximum, DriverV2(dt=tiny, rho=0.0, curvature=0.0), 0.0),
            (0.0, maximum, DriverV2(dt=1.0, rho=0.0, curvature=0.0, beta=maximum), 0.0),
            (0.0, tiny, DriverV2(dt=1.0, rho=0.0, curvature=0.0, beta=tiny), 0.0),
            (tiny, 0.0, DriverV2(dt=1.0, rho=maximum / 2, curvature=0.0), 0.0),
            (0.0, 0.0, DriverV2(dt=0.5, rho=0.0, curvature=0.0), tiny),
            (0.0, tiny, DriverV2(dt=maximum, rho=0.0, curvature=0.0), 0.0),
        ]
        for mean, variance, driver, reward in cases:
            with self.subTest(mean=mean, variance=variance, driver=driver, reward=reward):
                with self.assertRaises(ValueError):
                    from_moments_v2(mean, variance, driver, reward)

    def test_nonzero_risk_is_not_silently_removed(self):
        driver = DriverV2()
        deterministic = from_moments_v2(-1.0, 0.0, driver)
        risky = self.assert_reference(-1.0, 2.0, driver)
        self.assertGreater(risky["penalty"], 0.0)
        self.assertLess(risky["value"], deterministic["value"])


if __name__ == "__main__":
    unittest.main(verbosity=2)

