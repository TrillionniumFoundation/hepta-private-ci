"""Stable scalar transport against independent 100-digit CDF subtraction.

Float64 allowances in assertions are numerical checks, not roundoff enclosures.
The analytical bounds in the implementation concern truncation/quadrature.
"""

from dataclasses import replace
from decimal import Decimal, localcontext
import math
import unittest

from .hepta_transport_stability_v3 import (
    _sinhc_components, first_order_transport, near_barrier_transport,
)
from .sampled_hepta_kernel_v3 import Kernel, PARAMETERS


PI = "3.141592653589793238462643383279502884197169399375105820974944592307816406286208998628034825342117067982148"


def decimal_transport(spec, endpoint):
    """Independent high-precision direct formula, only for the moderate test cases."""
    with localcontext() as context:
        context.prec = 100
        zero, one, two = Decimal(0), Decimal(1), Decimal(2)
        normalizer = (two * Decimal(PI)).sqrt()
        def pdf(z):
            return (-z * z / two).exp() / normalizer
        def cdf(z):
            term = total = z
            for n in range(1, 501):
                term *= -z * z / (two * n) * Decimal(2 * n - 1) / Decimal(2 * n + 1)
                total += term
                if abs(term) < Decimal("1e-90"):
                    break
            else:
                raise ArithmeticError("Decimal CDF series did not converge")
            return one / two + total / normalizer
        x, b, mu, sigma, t, reset = (Decimal.from_float(float(getattr(spec, name))) for name in PARAMETERS)
        y = Decimal.from_float(endpoint)
        d, s, m = b - x, sigma * t.sqrt(), x + mu * t
        z, w = (mu * t - d) / s, (-mu * t - d) / s
        multiplier = (two * mu * d / sigma ** 2).exp()
        image = multiplier * cdf(w); survival = cdf(-z) - image
        density_b = pdf(z)
        fd = -two * density_b / s + two * mu * image / sigma ** 2
        fgrad = (-fd, fd, two * d * image / sigma ** 2,
                 two * d * density_b / (s * sigma) - 4 * mu * d * image / sigma ** 3,
                 d * density_b / (s * t), zero)
        u, v = (y - m) / s, (y - m - two * d) / s
        killed_cdf = cdf(u) - multiplier * cdf(v)
        density = pdf(u) / s * (one - (-two * d * (b - y) / s ** 2).exp())
        tangents = ((one, -one, zero, -two * mu / sigma ** 2),
                    (zero, one, zero, two * mu / sigma ** 2),
                    (t, zero, zero, two * d / sigma ** 2),
                    (zero, zero, t.sqrt(), -4 * mu * d / sigma ** 3),
                    (mu, zero, s / (two * t), zero), (zero, zero, zero, zero))
        result = {}
        for name, (dm, dd, ds, dell), fg in zip(PARAMETERS, tangents, fgrad, strict=True):
            du, dv = -dm / s - u * ds / s, -(dm + two * dd) / s - v * ds / s
            kg = pdf(u) * du - multiplier * (cdf(v) * dell + pdf(v) * dv)
            result[name] = float((-killed_cdf / survival * fg - kg) / density)
        return result


class HeptaTransportStabilityTests(unittest.TestCase):
    def test_first_order_error_bounds_against_high_precision_direct_cdf(self):
        for spec in (Kernel(), Kernel(mu=0.), Kernel(mu=-.4, sigma=1.2, dt=.4)):
            for gap_in_scales in (1e-2, 1e-4, 1e-6, 1e-8, 1e-10):
                y = spec.b - gap_in_scales * spec.s
                reference = decimal_transport(spec, y)
                estimate = first_order_transport(spec, y)
                for name in PARAMETERS:
                    error = abs(estimate["gradient"][name] - reference[name])
                    self.assertLessEqual(error, estimate["analytic_error_bound"][name] + 2e-12)
                self.assertFalse(estimate["roundoff_certified"])

    def test_stable_integral_meets_its_declared_analytic_bound(self):
        for spec in (Kernel(), Kernel(mu=-.4)):
            y = spec.b - .15 * spec.s
            reference = decimal_transport(spec, y)
            estimate = near_barrier_transport(spec, y, maximum_error=1e-10, max_panels=512,
                                              prefer_series=False)
            self.assertEqual(estimate["method"], "stable_tail_integral_simpson")
            self.assertGreater(estimate["panels"], 4)
            self.assertLessEqual(max(estimate["analytic_error_bound"].values()), 1e-10)
            for name in PARAMETERS:
                self.assertLessEqual(abs(estimate["gradient"][name] - reference[name]),
                                     estimate["analytic_error_bound"][name] + 2e-12)
            self.assertGreater(estimate["error_components"]["b"]["simpson"], 0.)

    def test_far_sub_ulp_survivor_mass_does_not_require_a_near_one_cdf(self):
        spec = Kernel(); y = spec.b - 1e-10 * spec.s
        result = near_barrier_transport(spec, y, maximum_error=1e-12)
        self.assertEqual(result["method"], "first_order_barrier_series")
        self.assertEqual(result["panels"], 0)
        reference = decimal_transport(spec, y)
        self.assertAlmostEqual(result["gradient"]["b"], 1., delta=1e-9)
        for name in PARAMETERS:
            self.assertAlmostEqual(result["gradient"][name], reference[name], delta=2e-12)

    def test_positive_hyperbolic_series_and_tail_bounds(self):
        for z in (0., 1e-12, 1e-6, .5, 1.):
            values = _sinhc_components(z)
            if z == 0:
                self.assertEqual(values["log_sinhc"], 0.)
                self.assertEqual(values["z_coth_z_minus_one"], 0.)
                continue
            with localcontext() as context:
                context.prec = 100
                zz = Decimal.from_float(z)
                sinh = (zz.exp() - (-zz).exp()) / 2
                cosh = (zz.exp() + (-zz).exp()) / 2
                reference_log = float((sinh / zz).ln())
                reference_h = float(zz * cosh / sinh - 1)
            self.assertAlmostEqual(values["log_sinhc"], reference_log,
                                   delta=values["log_error"] + 2e-15)
            self.assertAlmostEqual(values["z_coth_z_minus_one"], reference_h,
                                   delta=values["coth_error"] + 2e-15)
            self.assertGreaterEqual(values["z_coth_z_minus_one"], 0.)
            self.assertLessEqual(values["z_coth_z_minus_one"], z * z / 3 + 2e-15)
            self.assertLess(values["log_error"], 1e-27)

    def test_error_limits_and_domains_fail_without_changing_the_sample(self):
        spec = Kernel(); y = spec.b - .15 * spec.s
        with self.assertRaises(ArithmeticError):
            first_order_transport(spec, y, maximum_error=1e-12)
        with self.assertRaises(ArithmeticError):
            near_barrier_transport(spec, y, maximum_error=1e-12, max_panels=4, prefer_series=False)
        with self.assertRaises(ArithmeticError):
            near_barrier_transport(spec, spec.b - .3 * spec.s)
        with self.assertRaises(ValueError):
            near_barrier_transport(spec, spec.b)
        with self.assertRaises(ValueError):
            near_barrier_transport(spec, y, max_panels=3)
        self.assertEqual(spec, Kernel())
        self.assertEqual(y, spec.b - .15 * spec.s)


if __name__ == "__main__":
    unittest.main()
