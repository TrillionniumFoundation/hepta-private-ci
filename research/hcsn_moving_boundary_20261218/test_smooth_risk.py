"""Independent affine references, polygon refinement, and quadratic contact."""

import json
import math
from pathlib import Path
import unittest

import numpy as np
from scipy.special import ndtr

from smooth_risk import SmoothRiskChannel

PROTOCOL = json.loads((Path(__file__).parent / "smooth_risk_protocol.json").read_text())


def channel(path, nodes=192, time_nodes=32):
    return SmoothRiskChannel(
        PROTOCOL["times"],
        path,
        PROTOCOL["drift"],
        PROTOCOL["sigma"],
        discount=PROTOCOL["discount"],
        nodes=nodes,
        time_nodes=time_nodes,
        cutoff=PROTOCOL["cutoff"],
    )


class SmoothRiskTests(unittest.TestCase):
    def test_affine_boundary_matches_independent_F_and_G_derivatives(self):
        sigma, horizon, q = 0.3, 1.6, 0.7
        for a in [-0.25, 0.0, 0.2]:
            model = SmoothRiskChannel(
                [0, 0.4, horizon],
                [0, 0, 0],
                a,
                sigma,
                discount=q,
                nodes=256,
                time_nodes=64,
            )
            z = a * np.sqrt(horizon) / sigma
            root = np.sqrt(a * a + 2 * q * sigma * sigma)
            d = root * np.sqrt(horizon) / sigma
            phi = lambda value: np.exp(-0.5 * value * value) / np.sqrt(2 * np.pi)
            # Derivatives of the two independent normal-CDF closed forms at x=0.
            expected_a = 2 * phi(z) / (sigma * np.sqrt(horizon)) + 2 * a * ndtr(z) / (
                sigma * sigma
            )
            expected_b = (a + root * (2 * ndtr(d) - 1)) / (sigma * sigma) + 2 * phi(
                d
            ) / (sigma * np.sqrt(horizon))
            norm = model.normalization
            self.assertAlmostEqual(norm.survival_slope, expected_a, delta=2e-8)
            self.assertAlmostEqual(
                norm.discounted_deficit_slope, expected_b, delta=2e-8
            )
            self.assertAlmostEqual(norm.k, expected_a / expected_b, delta=2e-8)

    def test_five_paths_range_monotonicity_and_independent_refinements(self):
        for name, path in PROTOCOL["cases"].items():
            with self.subTest(path=name):
                coarse, fine = channel(path), channel(path, 384, 64)
                values = np.array([fine.evaluate(x).value for x in PROTOCOL["margins"]])
                other = np.array(
                    [coarse.evaluate(x).value for x in PROTOCOL["margins"]]
                )
                self.assertTrue(np.all(values >= -1e-8) and np.all(values <= 1 + 1e-8))
                self.assertTrue(np.all(np.diff(values) <= 2e-8))
                np.testing.assert_allclose(values, other, atol=2e-8, rtol=0)
                self.assertAlmostEqual(
                    coarse.normalization.k, fine.normalization.k, delta=2e-8
                )

    def test_contact_has_correct_quadratic_coefficient(self):
        for name in ["hump", "alternating"]:
            model = channel(PROTOCOL["cases"][name], 384, 64)
            x = np.array(PROTOCOL["contact_margins"])
            deficit = np.array([1 - model.evaluate(value).value for value in x])
            coefficient = model.normalization.survival_slope / (
                model.sigma**2 * model.normalization.c_integral
            )
            ratios = deficit / x**2
            self.assertLess(abs(ratios[-1] / coefficient - 1), 0.03)
            self.assertLess(abs(ratios[-1] - coefficient), abs(ratios[0] - coefficient))
            self.assertLess(abs(deficit[-1] / x[-1]), abs(deficit[0] / x[0]))
            self.assertAlmostEqual(
                math.log(deficit[-2] / deficit[-1], 2), 2, delta=0.06
            )

    def test_small_positive_discount_tends_to_independent_flat_limit(self):
        sigma, horizon = 0.3, 1.0
        margins = np.array([0.1, 0.3, 0.6])
        z = margins / (sigma * np.sqrt(horizon))
        phi = np.exp(-0.5 * z * z) / np.sqrt(2 * np.pi)
        limit = 2 * ((1 - z * z) * ndtr(-z) + z * phi)
        errors = []
        for q in [1e-3, 1e-4, 1e-5]:
            model = SmoothRiskChannel(
                [0, horizon], [0, 0], 0.0, sigma, discount=q, time_nodes=64
            )
            values = np.array([model.evaluate(x).value for x in margins])
            errors.append(float(np.max(np.abs(values - limit))))
        self.assertLess(errors[-1], errors[0])
        self.assertLess(errors[-1], 2e-5)

    def test_underresolved_entry_flux_and_unqualified_discount_are_rejected(self):
        with self.assertRaisesRegex(ArithmeticError, "entry flux mass"):
            SmoothRiskChannel(
                [0, 0.5, 1], [0, 0, 0], 0.0, 0.01, discount=0.7, nodes=16, cutoff=3
            )
        with self.assertRaises(ValueError):
            SmoothRiskChannel([0, 1], [0, 0], 0.0, 0.3, discount=0.0)
        with self.assertRaisesRegex(ArithmeticError, "1-k"):
            SmoothRiskChannel([0, 1], [0, 0], 0.0, 0.3, discount=1e-10)

    def test_absolute_translation_and_stopped_extension(self):
        path = np.array(PROTOCOL["cases"]["alternating"])
        model, shifted = channel(path), channel(path + 5)
        self.assertAlmostEqual(
            model.evaluate(0.2).value, shifted.evaluate(0.2).value, delta=2e-12
        )
        self.assertEqual([model.evaluate(x).value for x in [-0.1, 0]], [1.0, 1.0])
        with self.assertRaises(ValueError):
            model.evaluate(float("nan"))


if __name__ == "__main__":
    unittest.main()
