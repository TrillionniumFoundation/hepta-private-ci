"""Gradient checks for all path knots and physical inputs, plus grid refinement."""

import unittest
import numpy as np
import torch
from moving_boundary import first_passage
from torch_boundary import MovingBoundary, discounted_hit


class TorchBoundaryTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        torch.set_num_threads(1)

    def test_tiny_diffusion_discount_and_underresolved_mass(self):
        x = torch.tensor(0.1, dtype=torch.float64, requires_grad=True)
        a = torch.tensor(-0.5, dtype=torch.float64, requires_grad=True)
        s = torch.tensor(1e-8, dtype=torch.float64, requires_grad=True)
        value = discounted_hit(x, a, s, torch.tensor(1.0, dtype=torch.float64), 0.08)
        self.assertAlmostEqual(value.item(), np.exp(-0.08 * 0.2), delta=2e-12)
        gradients = torch.autograd.grad(value, (x, a, s))
        self.assertTrue(all(torch.isfinite(g) for g in gradients))
        layer = MovingBoundary([0, 0.5, 1], nodes=16, cutoff=3)
        with self.assertRaises(ArithmeticError):
            layer(torch.zeros(3, dtype=torch.float64), 0.5, 0.0, 0.01)

    def test_batched_values_match_independent_numpy_path(self):
        times = np.linspace(0, 1.5, 7)
        paths = np.array([0.03 * times, 0.04 * np.sin(3 * times), -0.08 * times])
        layer = MovingBoundary(times, nodes=192, cutoff=3, discount=0.7)
        observed = layer(
            torch.tensor(paths),
            torch.tensor([0.2, 0.3, 0.15], dtype=torch.float64),
            0.03,
            0.25,
        )
        reference = [
            first_passage(times, b, x, 0.03, 0.25, discount=0.7, nodes=192)
            for b, x in zip(paths, [0.2, 0.3, 0.15])
        ]
        expected = np.array(
            [
                [r.hit_probability, r.survival_probability, r.discounted_hit]
                for r in reference
            ]
        )
        np.testing.assert_allclose(
            torch.stack(observed, dim=-1).detach().numpy(),
            expected,
            atol=2e-13,
            rtol=2e-13,
        )

    def test_full_path_and_physical_parameter_gradcheck(self):
        layer = MovingBoundary([0.0, 0.2, 0.7, 1.1], nodes=160, discount=0.4)
        inputs = tuple(
            torch.tensor(x, dtype=torch.float64, requires_grad=True)
            for x in ([0.02, 0.05, -0.01, 0.08], 0.24, 0.03, 0.27)
        )
        self.assertTrue(
            torch.autograd.gradcheck(layer, inputs, eps=1e-6, atol=2e-6, rtol=2e-5)
        )

    def test_derivative_refinement_and_absolute_translation(self):
        times = np.linspace(0, 1.8, 9)
        values, derivatives = [], []
        for nodes in [128, 256, 384]:
            layer = MovingBoundary(times, nodes=nodes, discount=0.7)
            boundary = torch.tensor(0.04 * np.sin(3 * times), requires_grad=True)
            initial = torch.tensor(0.2, dtype=torch.float64, requires_grad=True)
            hit, _, discounted = layer(boundary, initial, 0.03, 0.25)
            gradients = torch.autograd.grad(hit + discounted, (boundary, initial))
            values.append([hit.item(), discounted.item()])
            derivatives.append(gradients[0].detach().numpy())
            self.assertAlmostEqual(
                (gradients[0].sum() + gradients[1]).item(), 0.0, delta=2e-12
            )
        np.testing.assert_allclose(values[0], values[-1], atol=2e-10, rtol=0)
        np.testing.assert_allclose(derivatives[0], derivatives[-1], atol=2e-9, rtol=0)

    def test_backpropagates_into_upstream_boundary_network(self):
        torch.manual_seed(1801)
        layer = MovingBoundary([0, 0.3, 0.8, 1.2], nodes=128)
        encoder = torch.nn.Linear(2, 4, dtype=torch.float64)
        rows = torch.tensor([[0.2, 0.7], [0.6, -0.3]], dtype=torch.float64)
        boundary = 0.04 * torch.tanh(encoder(rows))
        hit, _, _ = layer(boundary, 0.2, 0.02, 0.25)
        loss = (hit - torch.tensor([0.5, 0.6], dtype=torch.float64)).square().mean()
        loss.backward()
        self.assertTrue(torch.isfinite(encoder.weight.grad).all())
        self.assertGreater(encoder.weight.grad.abs().max().item(), 1e-7)


if __name__ == "__main__":
    unittest.main()
