"""Independent NumPy differences, affine references, contact and batch checks."""

import unittest
import mpmath as mp
import numpy as np
import torch
from smooth_risk import SmoothRiskChannel
from torch_smooth_risk import TorchSmoothRiskChannel, _affine_survival_slope

TIMES = np.array([0.0, 0.25, 0.6, 1.1, 1.6])
PATHS = np.array(
    [
        [0, 0, 0, 0, 0],
        [0, 0.01, 0.024, 0.044, 0.064],
        [0, -0.0125, -0.03, -0.055, -0.08],
        [0, 0.04, 0.075, 0.025, -0.02],
        [0, -0.025, 0.045, -0.035, 0.03],
    ],
    dtype=float,
)


def numpy_observables(vector):
    boundary, initial, drift, sigma = vector[:-3], *vector[-3:]
    model = SmoothRiskChannel(TIMES, boundary, drift, sigma, discount=0.7)
    norm = model.normalization
    return np.array(
        [
            model.evaluate(initial - boundary[0]).value,
            norm.k,
            norm.survival_slope,
            norm.c_integral,
        ]
    )


class TorchSmoothRiskTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        torch.set_num_threads(1)

    def test_five_path_batch_matches_numpy_values_and_normalization(self):
        model = TorchSmoothRiskChannel(TIMES, discount=0.7)
        initial = np.array([0.12, 0.2, 0.35, 0.5, 0.8])
        result = model.evaluate(torch.tensor(PATHS), torch.tensor(initial), 0.03, 0.28)
        reference = [
            SmoothRiskChannel(TIMES, b, 0.03, 0.28, discount=0.7) for b in PATHS
        ]
        np.testing.assert_allclose(
            result.value.numpy(),
            [m.evaluate(x).value for m, x in zip(reference, initial)],
            atol=3e-12,
            rtol=3e-12,
        )
        for name in [
            "survival_slope",
            "discounted_deficit_slope",
            "c_integral",
            "k",
            "one_minus_k",
        ]:
            np.testing.assert_allclose(
                getattr(result.normalization, name).numpy(),
                [getattr(m.normalization, name) for m in reference],
                atol=3e-12,
                rtol=3e-12,
            )
        self.assertTrue(result.normalization.evaluated.all())

    def test_full_path_physical_gradients_against_independent_numpy_differences(self):
        model = TorchSmoothRiskChannel(TIMES, discount=0.7)
        for path in PATHS[3:]:
            vector = np.concatenate([path, [0.23, 0.03, 0.28]])
            b, x, a, sigma = [
                torch.tensor(v, dtype=torch.float64, requires_grad=True)
                for v in (path, *vector[-3:])
            ]
            result = model.evaluate(b, x, a, sigma)
            values = [
                result.value,
                result.normalization.k,
                result.normalization.survival_slope,
                result.normalization.c_integral,
            ]
            gradients = []
            for value in values:
                parts = torch.autograd.grad(value, (b, x, a, sigma), retain_graph=True)
                gradients.append(np.concatenate([p.numpy().reshape(-1) for p in parts]))
            finite_difference = np.zeros((len(values), len(vector)))
            for coordinate in range(len(vector)):
                increment = np.zeros_like(vector)
                increment[coordinate] = 1e-6
                finite_difference[:, coordinate] = (
                    numpy_observables(vector + increment)
                    - numpy_observables(vector - increment)
                ) / 2e-6
            np.testing.assert_allclose(
                gradients, finite_difference, atol=2e-7, rtol=2e-6
            )
            self.assertGreater(np.max(np.abs(gradients[1])), 0.01)
            self.assertAlmostEqual(
                sum(gradients[0][:-3]) + gradients[0][-3], 0.0, delta=2e-11
            )

    def test_broadcasting_and_absolute_translation(self):
        model = TorchSmoothRiskChannel(TIMES, discount=0.7)
        boundary = torch.tensor(PATHS[3:, None, :], requires_grad=True)
        initial = torch.tensor(
            [[0.1, 0.25, 0.5]], dtype=torch.float64, requires_grad=True
        )
        sigma = torch.tensor([[0.28], [0.32]], dtype=torch.float64, requires_grad=True)
        values = model(boundary, initial, 0.03, sigma)
        self.assertEqual(values.shape, (2, 3))
        expected = np.array(
            [
                [
                    SmoothRiskChannel(TIMES, b, 0.03, s, discount=0.7).evaluate(x).value
                    for x in [0.1, 0.25, 0.5]
                ]
                for b, s in zip(PATHS[3:], [0.28, 0.32])
            ]
        )
        np.testing.assert_allclose(
            values.detach().numpy(), expected, atol=3e-12, rtol=0
        )
        shifted = model(boundary + 5, initial + 5, 0.03, sigma)
        torch.testing.assert_close(values, shifted, atol=3e-12, rtol=0)
        gradient_b, gradient_x = torch.autograd.grad(values.sum(), (boundary, initial))
        self.assertAlmostEqual(
            (gradient_b.sum() + gradient_x.sum()).item(), 0.0, delta=2e-11
        )

    def test_stopped_contact_and_extreme_inactive_rows_have_zero_value_derivatives(
        self,
    ):
        model = TorchSmoothRiskChannel(TIMES, discount=0.7)
        b = torch.tensor(PATHS[[0, 3, 4]], requires_grad=True)
        x = torch.tensor([-0.1, 0, 0.2], dtype=torch.float64, requires_grad=True)
        a = torch.tensor([1e300, -1e300, 0.03], dtype=torch.float64, requires_grad=True)
        sigma = torch.tensor(
            [1e-100, 1e-200, 0.28], dtype=torch.float64, requires_grad=True
        )
        result = model.evaluate(b, x, a, sigma)
        self.assertEqual(result.value[:2].tolist(), [1.0, 1.0])
        self.assertEqual(result.normalization.evaluated.tolist(), [False, False, True])
        self.assertEqual(result.normalization.k[:2].tolist(), [0.0, 0.0])
        gradients = torch.autograd.grad(result.value.sum(), (b, x, a, sigma))
        for gradient in gradients:
            self.assertTrue(torch.isfinite(gradient).all())
            self.assertEqual(gradient[:2].abs().sum().item(), 0.0)
        stopped = model(b[:2], x[:2], a[:2], sigma[:2])
        gradients = torch.autograd.grad(stopped.sum(), (b, x, a, sigma))
        self.assertTrue(all(g.abs().sum().item() == 0 for g in gradients))

    def test_contact_derivative_and_quadratic_coefficient(self):
        model = TorchSmoothRiskChannel(TIMES, discount=0.7)
        x = torch.tensor(
            [0.02, 0.01, 0.005, 0.0025, 0.00125],
            dtype=torch.float64,
            requires_grad=True,
        )
        result = model.evaluate(torch.tensor(PATHS[3]), x, 0.03, 0.28)
        derivative = torch.autograd.grad(result.value.sum(), x)[0]
        coefficient = result.normalization.survival_slope / (
            0.28**2 * result.normalization.c_integral
        )
        value_error = ((1 - result.value) / (coefficient * x.square()) - 1).abs()
        derivative_error = (derivative / (-2 * coefficient * x) - 1).abs()
        self.assertLess(value_error[-1].item(), 0.01)
        self.assertLess(derivative_error[-1].item(), 0.01)
        self.assertLess(value_error[-1].item(), value_error[0].item())
        self.assertTrue(torch.all(derivative < 0))
        self.assertTrue(torch.all((result.value >= 0) & (result.value <= 1)))

    def test_affine_entrance_value_and_derivatives_against_100_digit_formulas(self):
        with mp.workdps(100):
            for a in [-20.0, -12.001, -11.999, -3.0, 0.0, 0.2]:
                variables = [
                    torch.tensor(v, dtype=torch.float64, requires_grad=True)
                    for v in [a, 1.0, 1.0]
                ]
                value = _affine_survival_slope(*variables)
                gradient = torch.autograd.grad(value, variables)
                am, sm, tm = map(mp.mpf, [a, 1.0, 1.0])
                z = am * mp.sqrt(tm) / sm
                phi, cdf = mp.exp(-z * z / 2) / mp.sqrt(2 * mp.pi), mp.ncdf(z)
                reference = [
                    2 * (phi + z * cdf) / (sm * mp.sqrt(tm)),
                    2 * cdf / (sm * sm),
                    -2 * (phi + 2 * z * cdf) / (sm * sm * mp.sqrt(tm)),
                    -phi / (sm * tm ** mp.mpf("1.5")),
                ]
                actual = [value.item()] + [g.item() for g in gradient]
                np.testing.assert_allclose(
                    actual, list(map(float, reference)), rtol=2e-10, atol=1e-290
                )

    def test_unresolved_or_unsupported_live_domains_are_rejected(self):
        with self.assertRaises(ValueError):
            TorchSmoothRiskChannel([0, 1], discount=0)
        with self.assertRaisesRegex(ValueError, "fixed scalar"):
            TorchSmoothRiskChannel(
                [0, 1], discount=torch.tensor(0.7, requires_grad=True)
            )
        with self.assertRaises(ValueError):
            TorchSmoothRiskChannel(
                torch.tensor([0.0, 1.0], requires_grad=True), discount=0.7
            )
        with self.assertRaisesRegex(ArithmeticError, "1-k"):
            TorchSmoothRiskChannel([0, 1], discount=1e-10)(
                torch.zeros(2, dtype=torch.float64), 0.2, 0.0, 0.3
            )
        with self.assertRaisesRegex(ArithmeticError, "entry flux mass"):
            TorchSmoothRiskChannel([0, 0.5, 1], discount=0.7, nodes=16, cutoff=3)(
                torch.zeros(3, dtype=torch.float64), 0.2, 0.0, 0.01
            )
        with self.assertRaisesRegex(ArithmeticError, "binary64 arithmetic domain"):
            TorchSmoothRiskChannel([0, 1], discount=0.7)(
                torch.zeros(2, dtype=torch.float64), 0.2, 0.0, 1e-100
            )
        with self.assertRaises(ValueError):
            TorchSmoothRiskChannel([0, 1], discount=0.7)(torch.zeros(2), 0.2, 0.0, 0.3)


if __name__ == "__main__":
    unittest.main()
