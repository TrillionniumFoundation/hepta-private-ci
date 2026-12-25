"""Independent dense linear algebra and nonlinear residual accounting tests."""

import unittest

import numpy as np

from inverse_math import (block_direction, gram_admission, gram_from_blocks,
    installation_block, method_coefficients, residual_diagnostics,
    summarize_installation, target_admission)


class FullParameterMathTest(unittest.TestCase):
    def test_complete_block_gram_and_minimum_energy_inverse(self):
        j = np.array([[1.0, 2.0, -0.5, 0.3, 1.5], [-0.2, 0.7, 2.0, 1.0, -0.4]])
        blocks = {"backbone.weight": j[:, :3], "embed_out.weight": j[:, 3:]}
        gram, records = gram_from_blocks(blocks)
        np.testing.assert_allclose(gram, j @ j.T, rtol=2e-15)
        self.assertFalse(np.allclose(gram, blocks["embed_out.weight"] @ blocks["embed_out.weight"].T))
        self.assertEqual(sum(item["parameter_elements"] for item in records), 5)
        requested = np.array([0.01, 0.01])
        coefficients, info = method_coefficients("inverse", gram, requested, gram_admission(gram, 1e-10, 1e8))
        self.assertTrue(info["admitted"])
        delta = np.concatenate([block_direction(block, coefficients) for block in blocks.values()])
        expected = np.linalg.lstsq(j, requested, rcond=None)[0]
        np.testing.assert_allclose(delta, expected, rtol=1e-13, atol=1e-17)
        np.testing.assert_allclose(j @ delta, requested, atol=1e-16)
        null = np.linalg.svd(j, full_matrices=True)[2][-1]
        self.assertLess(np.linalg.norm(j @ null), 1e-14)
        self.assertLess(abs(float(delta @ null)), 1e-16)
        self.assertGreater(np.linalg.norm(delta + null), np.linalg.norm(delta))

    def test_gradient_scale_matches_independent_one_column_least_squares(self):
        gram = np.array([[2.0, 0.25], [0.25, 8.0]])
        requested = np.array([0.05, 0.05])
        decision = gram_admission(gram, 1e-10, 1e8)
        coefficients, info = method_coefficients("gradient_ray", gram, requested, decision)
        expected_scale = np.linalg.lstsq((gram @ requested)[:, None], requested, rcond=None)[0][0]
        self.assertAlmostEqual(info["scale"], expected_scale, places=14)
        np.testing.assert_allclose(coefficients, expected_scale * requested, atol=1e-16)
        residual = gram @ coefficients - requested
        self.assertGreater(np.linalg.norm(residual), 0.01)
        self.assertLess(abs(float((gram @ requested) @ residual)), 1e-16)
        inverse, _ = method_coefficients("inverse", gram, requested, decision)
        self.assertLess(np.linalg.norm(gram @ inverse - requested), 1e-16)

    def test_rank_condition_and_zero_baseline_denominator_are_explicit(self):
        gram = np.diag([1.0, 1e-9])
        decision = gram_admission(gram, 1e-10, 1e8)
        self.assertEqual(decision["numerical_rank"], 2)
        self.assertEqual(decision["status"], "condition_limit_exceeded")
        inverse, info = method_coefficients("inverse", gram, np.ones(2), decision)
        self.assertIsNone(inverse)
        self.assertFalse(info["admitted"])
        baseline, info = method_coefficients("gradient_ray", gram, np.ones(2), decision)
        self.assertIsNotNone(baseline)
        self.assertTrue(info["admitted"])
        zero = np.zeros((2, 2))
        coefficients, info = method_coefficients("gradient_ray", zero, np.ones(2), gram_admission(zero, 1e-10, 1e8))
        self.assertIsNone(coefficients)
        self.assertEqual(info["scale_denominator"], 0.0)
        self.assertFalse(info["admitted"])

    def test_f32_installation_error_is_separate_from_ideal_increment(self):
        parent = np.array([1e8, 0.0], dtype=np.float32)
        delta = np.array([1.0, 1e-6], dtype=np.float64)
        j = np.array([[1.0, 2.0], [3.0, 4.0]])
        stored, record = installation_block(parent, delta, j)
        self.assertEqual(stored[0], parent[0])
        self.assertEqual(record["changed_numeric_elements"], 1)
        self.assertAlmostEqual(record["installation_error_norm_squared"], 1.0)
        error = stored.astype(np.float64) - parent.astype(np.float64) - delta
        np.testing.assert_allclose(record["installation_linear_error"], j @ error, atol=1e-15)

    def test_nonlinear_actual_residual_decomposes_at_installed_parameters(self):
        parent = np.array([0.25, 0.5], dtype=np.float32)
        def observation(theta):
            a, b = theta
            return -np.logaddexp(0.0, -np.array([a + b * b, a - b * b]))
        f0 = observation(parent.astype(np.float64))
        slopes = 1.0 - np.exp(f0)
        j = slopes[:, None] * np.array([[1.0, 1.0], [1.0, -1.0]])
        blocks = {"backbone.weight": j[:, :1], "embed_out.weight": j[:, 1:]}
        gram, _ = gram_from_blocks(blocks)
        requested = np.full(2, 1e-3)
        coefficients, _ = method_coefficients("inverse", gram, requested, gram_admission(gram, 1e-10, 1e8))
        installed, records = [], []
        for index, (name, block) in enumerate(blocks.items()):
            stored, record = installation_block(parent[index:index + 1], block_direction(block, coefficients), block)
            installed.extend(stored.tolist())
            record["name"] = name
            records.append(record)
        summary = summarize_installation(records)
        actual = observation(np.asarray(installed, dtype=np.float64))
        diagnostic = residual_diagnostics(f0, actual, requested, summary)
        self.assertLess(diagnostic["decomposition_roundoff_norm"], 1e-16)
        self.assertLess(diagnostic["norms"]["linear_fit_error"], 1e-15)
        self.assertGreater(diagnostic["norms"]["measured_remainder_after_effective_linear_prediction"], 0.0)
        self.assertFalse(diagnostic["uniform_hessian_or_jacobian_error_bound_claim"])

    def test_impossible_log_probability_target_is_not_replaced(self):
        parent = np.array([-0.01, -1.0])
        target, info = target_admission(parent, 0.01)
        self.assertEqual(target[0], 0.0)
        self.assertFalse(info["admitted"])
        np.testing.assert_array_equal(parent, np.array([-0.01, -1.0]))
        self.assertTrue(target_admission(parent, 0.001)[1]["admitted"])


if __name__ == "__main__":
    unittest.main()
