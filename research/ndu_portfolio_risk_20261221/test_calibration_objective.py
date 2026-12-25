import unittest

import torch

from calibration_pilot import calibration_gap
from torch_objective import conditional_utility


class CalibrationObjectiveTests(unittest.TestCase):
    def test_gap_matches_conditional_oce_difference(self):
        mass = torch.tensor([[0.2, 0.8], [0.7, 0.3]], dtype=torch.float64)
        reward = torch.tensor([[0.1, 0.9], [-0.05, 0.8]], dtype=torch.float64)
        estimate = torch.tensor([0.8, 0.1], dtype=torch.float64)
        utility = conditional_utility(mass, reward, 5)
        lower = estimate - (mass * (-5 * (reward - estimate[:, None])).expm1()).sum(-1) / 5
        torch.testing.assert_close(calibration_gap(estimate, utility, 5), utility - lower,
                                   atol=1e-14, rtol=1e-14)

    def test_gradient_curvature_and_detached_labels(self):
        estimate = torch.tensor([0.1, 0.5, 0.8], dtype=torch.float64, requires_grad=True)
        targets = torch.full_like(estimate, 0.5, requires_grad=True)
        objective = calibration_gap(estimate, targets, 5).sum()
        gradient = torch.autograd.grad(objective, estimate, create_graph=True)[0]
        curvature = torch.autograd.grad(gradient.sum(), estimate)[0]
        expected = (5 * (estimate.detach() - targets.detach())).exp()
        torch.testing.assert_close(gradient.detach(), expected - 1)
        torch.testing.assert_close(curvature, 5 * expected)
        self.assertEqual(float(gradient[1].detach()), 0.0)
        self.assertIsNone(torch.autograd.grad(objective, targets, allow_unused=True)[0])

    def test_mse_order_does_not_order_oce_gap(self):
        estimates = torch.tensor([0.1, 0.8], dtype=torch.float64)
        targets = torch.full_like(estimates, 0.5)
        mse = (estimates - targets).square()
        gap = calibration_gap(estimates, targets, 5)
        self.assertLess(float(mse[1]), float(mse[0]))
        self.assertGreater(float(gap[1]), float(gap[0]))
        self.assertAlmostEqual(float(gap[0]), 0.22706705664732256)
        self.assertAlmostEqual(float(gap[1]), 0.3963378140676129)

    def test_invalid_risk_and_shape(self):
        estimate = torch.zeros(2, dtype=torch.float64)
        with self.assertRaises(ValueError):
            calibration_gap(estimate, estimate, 0)
        with self.assertRaises(ValueError):
            calibration_gap(estimate, torch.zeros(3), 5)


if __name__ == "__main__":
    unittest.main()
