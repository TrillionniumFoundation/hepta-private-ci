"""Dense equivalence, fallback, profile coherence and independent derivatives."""

import unittest
from unittest.mock import patch

import numpy as np
import torch

from fixed_diffusion import FixedDiffusionBoundary
from moving_boundary import first_passage
from torch_boundary import MovingBoundary


class FixedDiffusionTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        torch.set_num_threads(1)

    def test_batched_values_and_all_supported_gradients_match_dense(self):
        times = np.array([0.0, 0.2, 0.5, 0.9, 1.2, 1.5])
        paths = np.array([0.03 * times, 0.04 * np.sin(3 * times), -0.08 * times])
        for discount in [0.0, 0.7]:
            dense = MovingBoundary(times, nodes=160, cutoff=3, discount=discount)
            cached = FixedDiffusionBoundary(
                times, 0.25, nodes=160, cutoff=3, discount=discount
            )
            observations = []
            for layer in [dense, cached]:
                boundary = torch.tensor(paths, requires_grad=True)
                initial = torch.tensor(
                    [0.2, 0.3, 0.15], dtype=torch.float64, requires_grad=True
                )
                drift = torch.tensor(
                    [0.03, -0.02, 0.01], dtype=torch.float64, requires_grad=True
                )
                values = (
                    layer(boundary, initial, drift, 0.25)
                    if layer is dense
                    else layer(boundary, initial, drift)
                )
                loss = (values[0] + 0.17 * values[1] + 0.37 * values[2]).sum()
                observations.append(
                    (
                        torch.stack(values),
                        torch.autograd.grad(loss, (boundary, initial, drift)),
                    )
                )
            torch.testing.assert_close(
                observations[0][0], observations[1][0], atol=3e-12, rtol=3e-12
            )
            for before, after in zip(observations[0][1], observations[1][1]):
                torch.testing.assert_close(before, after, atol=3e-11, rtol=3e-10)

    def test_unsafe_gauge_uses_dense_values_and_gradients(self):
        times = [0.0, 0.3, 0.6, 0.9, 1.2]
        cached = FixedDiffusionBoundary(times, 0.25, nodes=192, cutoff=3, discount=0.7)
        dense = MovingBoundary(times, nodes=192, cutoff=3, discount=0.7)
        observed = []
        for layer in [dense, cached]:
            boundary = torch.zeros(5, dtype=torch.float64, requires_grad=True)
            initial = torch.tensor(0.2, dtype=torch.float64, requires_grad=True)
            drift = torch.tensor(1.8, dtype=torch.float64, requires_grad=True)
            if layer is dense:
                values = layer(boundary, initial, drift, 0.25)
            else:
                with patch(
                    "fixed_diffusion.killed_kernel",
                    side_effect=AssertionError("unsafe gauge did not fall back"),
                ):
                    values = layer(boundary, initial, drift)
            gradients = torch.autograd.grad(
                values[0] + 0.37 * values[2], (boundary, initial, drift)
            )
            observed.append((torch.stack(values), gradients))
        torch.testing.assert_close(observed[0][0], observed[1][0], atol=0, rtol=0)
        for before, after in zip(observed[0][1], observed[1][1]):
            torch.testing.assert_close(before, after, atol=0, rtol=0)

    def test_supported_gradients_match_independent_scalar_finite_differences(self):
        times = np.array([0.0, 0.3, 0.7, 1.1])
        parameters = np.array([0.02, 0.05, -0.01, 0.08, 0.24, 0.03])
        layer = FixedDiffusionBoundary(times, 0.27, nodes=160, cutoff=3, discount=0.4)
        values = torch.tensor(parameters, dtype=torch.float64, requires_grad=True)
        hit, _, discounted = layer(values[:4], values[4], values[5])
        gradient = torch.autograd.grad(hit + 0.37 * discounted, values)[0].numpy()

        def objective(p):
            result = first_passage(
                times, p[:4], p[4], p[5], 0.27, discount=0.4, nodes=256, cutoff=3
            )
            return result.hit_probability + 0.37 * result.discounted_hit

        differences = []
        for index in range(len(parameters)):
            displacement = np.zeros_like(parameters)
            displacement[index] = 1e-6
            differences.append(
                (
                    objective(parameters + displacement)
                    - objective(parameters - displacement)
                )
                / 2e-6
            )
        np.testing.assert_allclose(gradient, differences, atol=2e-6, rtol=2e-5)

    def test_initial_contact_uses_existing_zero_gradient_semantics(self):
        layer = FixedDiffusionBoundary([0, 0.5, 1.0], 0.25, discount=0.7)
        boundary = torch.tensor(
            [[0.3, 0.1, -0.1], [0, 0.03, 0.01]], dtype=torch.float64, requires_grad=True
        )
        initial = torch.tensor([0.2, 0.2], dtype=torch.float64, requires_grad=True)
        drift = torch.tensor([0.02, 0.02], dtype=torch.float64, requires_grad=True)
        values = layer(boundary, initial, drift)
        self.assertEqual([value[0].item() for value in values], [1.0, 0.0, 1.0])
        gradients = torch.autograd.grad(
            sum(value.sum() for value in values), (boundary, initial, drift)
        )
        self.assertTrue(all(torch.isfinite(gradient).all() for gradient in gradients))
        self.assertTrue(
            all(gradient[0].abs().sum().item() == 0 for gradient in gradients)
        )

    def test_trainable_or_unsupported_fixed_profile_is_rejected(self):
        with self.assertRaisesRegex(ValueError, "fixed profile"):
            FixedDiffusionBoundary([0, 0.5, 1], torch.tensor(0.25, requires_grad=True))
        with self.assertRaisesRegex(ValueError, "fixed profile"):
            FixedDiffusionBoundary(
                torch.tensor([0.0, 0.5, 1.0], requires_grad=True), 0.25
            )
        with self.assertRaisesRegex(ArithmeticError, "binary64 arithmetic domain"):
            FixedDiffusionBoundary([0, 0.5, 1], 1e-100)

    def test_zero_drift_and_both_sides_of_gauge_threshold(self):
        times = [0.0, 0.25, 0.5, 0.75, 1.0]
        cached = FixedDiffusionBoundary(times, 0.25, nodes=160, cutoff=3, discount=0.7)
        dense = MovingBoundary(times, nodes=160, cutoff=3, discount=0.7)
        radius = float((cached.grid[-1] - cached.grid[0]) / 2)
        linear = radius / 0.25**2
        quadratic = 0.25 / (4 * 0.25**2)
        threshold = 64 / (linear + np.sqrt(linear**2 + 128 * quadratic))
        for a in [0.0, threshold * (1 - 1e-9), threshold * (1 + 1e-9)]:
            records = []
            for layer in [dense, cached]:
                boundary = torch.zeros(5, dtype=torch.float64, requires_grad=True)
                initial = torch.tensor(0.2, dtype=torch.float64, requires_grad=True)
                drift = torch.tensor(a, dtype=torch.float64, requires_grad=True)
                values = (
                    layer(boundary, initial, drift, 0.25)
                    if layer is dense
                    else layer(boundary, initial, drift)
                )
                gradients = torch.autograd.grad(
                    values[0] + 0.37 * values[2], (boundary, initial, drift)
                )
                records.append((torch.stack(values), gradients))
            torch.testing.assert_close(
                records[0][0], records[1][0], atol=3e-12, rtol=3e-12
            )
            for before, after in zip(records[0][1], records[1][1]):
                torch.testing.assert_close(before, after, atol=3e-11, rtol=3e-10)

    def test_cache_profile_load_transfer_and_mutation_are_explicit(self):
        times = [0, 0.3, 0.7, 1]
        boundary = torch.zeros(4, dtype=torch.float64)
        layer = FixedDiffusionBoundary(times, 0.25)
        before = layer(boundary, 0.2, 0.03)
        layer.load_state_dict(layer.state_dict())
        layer.to(device="cpu", dtype=torch.float64)
        after = layer(boundary, 0.2, 0.03)
        torch.testing.assert_close(
            torch.stack(before), torch.stack(after), atol=0, rtol=0
        )
        layer.load_state_dict(FixedDiffusionBoundary(times, 0.3).state_dict())
        with self.assertRaisesRegex(ValueError, "fixed profile changed"):
            layer(boundary, 0.2, 0.03)
        layer = FixedDiffusionBoundary(times, 0.25)
        layer.fixed_sigma.requires_grad_()
        with self.assertRaisesRegex(ValueError, "fixed profile changed"):
            layer(boundary, 0.2, 0.03)
        layer = FixedDiffusionBoundary(times, 0.25)
        layer.grid[0] += 0.001
        with self.assertRaisesRegex(ValueError, "fixed profile changed"):
            layer(boundary, 0.2, 0.03)


if __name__ == "__main__":
    unittest.main()
