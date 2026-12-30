"""Independent dense, finite-difference, gauge and optional native-Torch oracles."""
import unittest
import numpy as np
from .gelu_scorer import build_gelu_scorer, gelu_exact


class GeluScorerTests(unittest.TestCase):
    def setUp(self):
        self.rng = np.random.default_rng(20261230768)
        self.h = self.rng.normal(size=(7, 11)) * .4
        self.base = self.rng.normal(size=(9, 11)) * .3
        self.bias = self.rng.normal(size=9) * .1
        self.b = self.rng.normal(size=(4, 2)) * .4
        self.a = self.rng.normal(size=(2, 11)) * .15
        self.w = self.rng.normal(size=9)
        self.z = self.h @ self.base.T + self.bias
        self.z[:, :4] += self.h @ self.a.T @ self.b.T
        self.h3 = gelu_exact(self.z)
        self.model = build_gelu_scorer(self.h, self.z[:, :4], self.h3, self.b, self.a, self.w, bias=.7)

    def test_zero_and_nonzero_match_independent_dense_graph(self):
        zero = self.model.evaluate(self.model.pack(), jacobian=True)
        np.testing.assert_array_equal(zero.hidden, self.h3)
        np.testing.assert_allclose(zero.logits, self.h3 @ self.w + .7, atol=1e-15)
        theta = self.rng.normal(size=self.model.parameter_count) * .2
        physical = self.model.physical_updates(theta)
        z = self.h @ self.base.T + self.bias
        z[:, :4] += self.h @ physical.adapter.T @ self.b.T
        expected = gelu_exact(z) @ physical.head + .7
        np.testing.assert_allclose(self.model.evaluate(theta).logits, expected, atol=2e-13, rtol=2e-13)
        self.assertTrue(self.model.diagnostics['baseline_gelu_bitwise_equal'])
        self.assertFalse(zero.logits.flags.writeable)

    def test_analytic_jacobian_at_zero_and_random_point(self):
        for theta in [self.model.pack(), .15 * self.rng.normal(size=self.model.parameter_count)]:
            actual = self.model.evaluate(theta, jacobian=True).jacobian
            step = 2e-6
            columns = []
            for direction in np.eye(self.model.parameter_count):
                columns.append((self.model.evaluate(theta + step * direction).logits -
                                self.model.evaluate(theta - step * direction).logits) / (2 * step))
            np.testing.assert_allclose(actual, np.column_stack(columns), atol=7e-10, rtol=3e-8)

    def test_b_gauge_preserves_physical_field_and_budget_not_adapter_norm(self):
        theta = self.rng.normal(size=self.model.parameter_count) * .2
        original = self.model.physical_updates(theta)
        change = np.array([[.03, .7], [0., 3.]])
        other = build_gelu_scorer(self.h, self.z[:, :4], self.h3, self.b @ change,
                                  np.linalg.solve(change, self.a), self.w, bias=.7)
        body = other.qb.T @ original.delta_weight4 @ other.v
        head = other.vh.T @ original.delta_head
        other_theta = other.pack(body, head)
        transformed = other.physical_updates(other_theta)
        np.testing.assert_allclose(transformed.delta_weight4, original.delta_weight4, atol=2e-13, rtol=2e-13)
        np.testing.assert_allclose(other.evaluate(other_theta).logits, self.model.evaluate(theta).logits, atol=2e-13)
        for field in [original, transformed]:
            self.assertAlmostEqual(field.diagnostics['stored_physical_body_norm'], field.diagnostics['coordinate_body_norm'], places=12)
            self.assertAlmostEqual(field.diagnostics['stored_physical_head_norm'], field.diagnostics['coordinate_head_norm'], places=12)
        self.assertGreater(abs(np.linalg.norm(transformed.delta_adapter) - np.linalg.norm(original.delta_adapter)), .1)

    def test_random_taylor_bound_and_non_affine_negative_control(self):
        theta = self.rng.normal(size=self.model.parameter_count) * .1
        current = self.model.evaluate(theta, jacobian=True)
        for _ in range(8):
            direction = self.rng.normal(size=self.model.parameter_count)
            step = .2 * direction
            error = self.model.evaluate(theta + step).logits - current.logits - current.jacobian @ step
            bound = self.model.remainder_bounds(theta, step)['raw_bounds']
            self.assertTrue(np.all(np.abs(error) <= bound + 2e-13))
            self.assertGreater(np.linalg.norm(error), 1e-5)
            errors = [np.linalg.norm(self.model.evaluate(theta + h * direction).logits -
                      current.logits - current.jacobian @ (h * direction)) for h in [1e-3, 5e-4]]
            self.assertTrue(3.9 < errors[0] / errors[1] < 4.1)

    def test_head_body_cross_term_survives_zero_current_head(self):
        model = build_gelu_scorer(self.h, self.z[:, :4], self.h3, self.b, self.a, np.zeros(9))
        origin = model.evaluate(model.pack(), jacobian=True)
        step = self.rng.normal(size=model.parameter_count) * .4
        error = model.evaluate(step).logits - origin.jacobian @ step
        bound = model.remainder_bounds(model.pack(), step)
        self.assertGreater(np.linalg.norm(error), 1e-4)
        self.assertTrue(np.all(np.abs(error) <= bound['raw_bounds'] + 1e-13))
        self.assertTrue(bound['includes_body_head_cross_term'])

    def test_consistency_rank_and_stored_float32_physical_accounting(self):
        broken = self.h3.copy(); broken[0, 0] += 1e-4
        with self.assertRaisesRegex(ValueError, 'inconsistent'):
            build_gelu_scorer(self.h, self.z[:, :4], broken, self.b, self.a, self.w)
        with self.assertRaisesRegex(ValueError, 'full column rank'):
            build_gelu_scorer(self.h, self.z[:, :4], self.h3, np.repeat(self.b[:, :1], 2, axis=1), self.a, self.w)
        near = self.h3.copy(); near[0, 0] += 1e-13
        accepted = build_gelu_scorer(self.h, self.z[:, :4], near, self.b, self.a, self.w)
        self.assertTrue(accepted.diagnostics['anchored_surrogate_if_nonzero_consistency_error'])
        self.assertFalse(accepted.diagnostics['basis_is_minimal_rank_basis'])
        update = self.model.physical_updates(self.rng.normal(size=self.model.parameter_count) * .1, storage_dtype='float32')
        expected = self.b.astype('float32').astype('float64') @ (
            update.adapter.astype('float64') - self.a.astype('float32').astype('float64'))
        np.testing.assert_array_equal(update.delta_weight4, expected)
        self.assertFalse(update.diagnostics['native_float32_inference_verified'])
        self.assertGreater(update.diagnostics['baseline_adapter_cast_norm'], 0)

    def test_actual_width_has_at_most_130_coordinates_for_42_rows(self):
        h1, h3 = self.rng.normal(size=(42, 768)), self.rng.normal(size=(42, 768))
        z4 = self.rng.normal(size=(42, 4)); h3[:, :4] = gelu_exact(z4)
        model = build_gelu_scorer(h1, z4, h3, self.b, np.zeros((2, 768)), np.zeros(768))
        self.assertEqual(model.body_shape, (2, 42))
        self.assertEqual(model.parameter_count, 130)
        self.assertEqual(model.evaluate(model.pack(), jacobian=True).jacobian.shape, (42, 130))

    def test_native_float32_torch_graph_separate_qualification(self):
        try:
            import torch
            from torch.nn import functional as functional
        except ImportError:
            self.skipTest('Native Torch unavailable; float64 tests do not verify native float32 inference')
        tensor = lambda x: torch.tensor(x, dtype=torch.float32, device='cpu')
        theta = self.rng.normal(size=self.model.parameter_count) * .1
        for point in [self.model.pack(), theta]:
            update = self.model.physical_updates(point, storage_dtype='float32')
            with torch.no_grad():
                z = functional.linear(tensor(self.h), tensor(self.base), tensor(self.bias)).index_add(
                    -1, torch.arange(4), functional.linear(functional.linear(tensor(self.h), tensor(update.adapter)), tensor(update.fixed_b)))
                hidden = functional.gelu(z, approximate='none')
                logits = functional.linear(hidden, tensor(update.head[None, :]), tensor([.7])).squeeze(-1).numpy()
            np.testing.assert_allclose(logits, self.model.evaluate(point).logits, atol=3e-6, rtol=3e-6)
            self.assertEqual(logits.dtype, np.float32)
