"""Small independent analytic, differentiation and guarded-domain checks."""

import unittest

import numpy as np
import torch
from scipy.special import ndtr

from .common import MomentProfile
from .numpy_channel import MomentRiskChannel, local_moment
from .torch_channel import TorchMomentRiskChannel


class MomentRiskTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        torch.set_num_threads(1)

    def test_flat_zero_discount_retains_contact_curvature(self):
        model = TorchMomentRiskChannel([0.0, 1.0], discount=0.0)
        boundary = torch.tensor([0.1, 0.1], dtype=torch.float64)
        for margin in [0.18, 0.01, 0.001, 0.00015625]:
            initial = torch.tensor(
                0.1 + margin, dtype=torch.float64, requires_grad=True
            )
            result = model.evaluate(boundary, initial, 0.0, 0.3)
            derivative = torch.autograd.grad(result.value, initial)[0].item()
            z = margin / 0.3
            density = np.exp(-z * z / 2) / np.sqrt(2 * np.pi)
            expected = 2 * ((1 - z * z) * ndtr(-z) + z * density)
            expected_derivative = -4 * z * ndtr(-z) / 0.3
            self.assertAlmostEqual(result.value.item(), expected, delta=2e-12)
            self.assertAlmostEqual(derivative, expected_derivative, delta=2e-10)

    def test_tiny_discount_complete_physical_chain_matches_numpy(self):
        times = [0.0, 0.25, 0.5, 0.75, 1.0]
        vector = np.array([0.1, 0.13, 0.15, 0.11, 0.1, 0.28, 0.02, 0.3])
        model = TorchMomentRiskChannel(times, discount=1e-12)
        parameters = torch.tensor(vector, requires_grad=True)
        output = model(parameters[:-3], *parameters[-3:])
        gradient = torch.autograd.grad(output, parameters)[0].numpy()

        def independent(values):
            channel = MomentRiskChannel(
                times, values[:-3], *values[-2:], discount=1e-12
            )
            return channel.evaluate(values[-3] - values[0]).value

        finite_difference = []
        for index in range(len(vector)):
            increment = np.zeros_like(vector)
            increment[index] = 1e-6
            finite_difference.append(
                (independent(vector + increment) - independent(vector - increment))
                / 2e-6
            )
        np.testing.assert_allclose(gradient, finite_difference, atol=5e-7, rtol=2e-6)
        self.assertAlmostEqual(
            float(gradient[:-3].sum() + gradient[-3]), 0.0, delta=2e-11
        )

    def test_entry_jump_identity_and_readonly_fixed_cache(self):
        channel = MomentRiskChannel(
            [0, 0.25, 0.5, 0.75, 1], [0.1, 0.13, 0.15, 0.11, 0.1], 0.02, 0.3, discount=0
        )
        norm = channel.normalization
        prediction = (
            -norm.entry_signed_mass_jumps.sum() + norm.ratio * norm.c_matching_defect
        )
        self.assertAlmostEqual(norm.contact_residual, prediction, delta=2e-11)
        self.assertIsInstance(channel.segments, tuple)
        with self.assertRaises(ValueError):
            channel.segments[1][0][0] = 0
        stopped = channel.evaluate(0)
        self.assertTrue(stopped.normalization.evaluated)
        self.assertEqual(stopped.value, 1)

    def test_stopped_batch_and_repeated_backward(self):
        model = TorchMomentRiskChannel([0, 1], discount=0)
        values = torch.tensor(
            [
                [0.1, 0.1, 0.0, 0.0, 0.3],
                [0.2, 0.2, 0.2, 0.0, 0.3],
                [0.1, 0.1, 0.28, 0.0, 0.3],
            ],
            dtype=torch.float64,
            requires_grad=True,
        )
        previous = None
        for _ in range(2):
            result = model.evaluate(
                values[:, :2], values[:, 2], values[:, 3], values[:, 4]
            )
            gradient = torch.autograd.grad(result.value.sum(), values)[0]
            self.assertEqual(
                result.normalization.evaluated.tolist(), [False, False, True]
            )
            self.assertEqual(result.value[:2].tolist(), [1.0, 1.0])
            self.assertEqual(gradient[:2].count_nonzero().item(), 0)
            if previous is not None:
                torch.testing.assert_close(gradient, previous, atol=0, rtol=0)
            previous = gradient
        all_stopped = model.evaluate(
            values[:2, :2], values[:2, 2], values[:2, 3], values[:2, 4]
        )
        self.assertEqual(
            torch.autograd.grad(all_stopped.value.sum(), values)[0]
            .count_nonzero()
            .item(),
            0,
        )

    def test_fixed_configuration_rejects_partial_gradient_or_foreign_checkpoint(self):
        with self.assertRaises(ValueError):
            MomentProfile(
                [0, 1], torch.tensor(0.7, dtype=torch.float64, requires_grad=True)
            )
        with self.assertRaises(ValueError):
            TorchMomentRiskChannel(
                torch.tensor([0, 1], dtype=torch.float64, requires_grad=True),
                discount=0,
            )
        model = TorchMomentRiskChannel([0, 1], discount=0)
        model.load_state_dict(TorchMomentRiskChannel([0, 1], discount=0).state_dict())
        with self.assertRaises(ValueError):
            model.load_state_dict(
                TorchMomentRiskChannel([0, 1], discount=0.7).state_dict()
            )
        model.times.requires_grad_()
        with self.assertRaisesRegex(ValueError, "fixed profile buffer"):
            model(torch.tensor([0.1, 0.1], dtype=torch.float64), 0.28, 0.0, 0.3)

    def test_actual_cancellation_and_underflow_are_rejected(self):
        fault = MomentProfile([0, 1], 2.0)
        with self.assertRaisesRegex(ArithmeticError, "correction fraction"):
            local_moment(fault, 0, 0.18, 0.0, 0.3, correction_weight_scale=4.0)
        ordinary = MomentProfile([0, 1], 0.0)
        with self.assertRaisesRegex(ArithmeticError, "Mflat"):
            local_moment(ordinary, 0, 30.0, 0.0, 0.3)


if __name__ == "__main__":
    unittest.main()
