"""Numerical property checks for exact edits, retention and rollback."""
import unittest
import numpy as np
from analytic_weight_edit import (
    InfeasibleEdit, FrozenFeatureRLS, discount_hit_rate,
    drift_for_discounted_hit, strict_preservation_edit,
    soft_preservation_exact_edit, stage_edit, weight_digest,
)


class AnalyticWeightEditTests(unittest.TestCase):
    def setUp(self):
        self.rng = np.random.default_rng(58327)

    def test_soft_exact_constraints_and_weighted_minimum(self):
        w = self.rng.normal(size=(3, 8))
        k = self.rng.normal(size=(8, 2))
        k0 = self.rng.normal(size=(8, 20))
        v = self.rng.normal(size=(3, 2))
        e = soft_preservation_exact_edit(w, k, v, k0, ridge=0.1)
        self.assertLess(e.target_residual, 1e-12)
        c = k0 @ k0.T + 0.1 * np.eye(8)
        _, _, vt = np.linalg.svd(k.T, full_matrices=True)
        null = vt[2:].T
        base = np.trace(e.delta @ c @ e.delta.T)
        for _ in range(8):
            other = e.delta + self.rng.normal(size=(3, 6)) @ null.T
            self.assertGreater(np.trace(other @ c @ other.T), base)

    def test_strict_retention_and_exact_new_keys(self):
        for d in (8, 16, 32, 64):
            q, _ = np.linalg.qr(self.rng.normal(size=(d, d)))
            k0 = q[:, :d // 2] @ self.rng.normal(size=(d // 2, d))
            k = q[:, d // 2:d // 2 + 3] + q[:, :3]
            w = self.rng.normal(size=(4, d))
            v = self.rng.normal(size=(4, 3))
            e = strict_preservation_edit(w, k, v, k0)
            self.assertLess(e.target_residual, 1e-11)
            self.assertLess(e.protected_residual, 1e-10)

    def test_same_key_contradiction_rejected(self):
        w = np.zeros((1, 3))
        key = np.array([[1.0], [0.0], [0.0]])
        with self.assertRaises(InfeasibleEdit):
            strict_preservation_edit(w, key, np.ones((1, 1)), key)

    def test_dependent_keys_feasible_and_infeasible(self):
        w = np.zeros((1, 3))
        keys = np.array([[1.0, 2.0], [0.0, 0.0], [0.0, 0.0]])
        protected = np.array([[0.0], [1.0], [0.0]])
        edit = strict_preservation_edit(w, keys, [[3.0, 6.0]], protected)
        self.assertLess(edit.target_residual, 1e-12)
        with self.assertRaises(InfeasibleEdit):
            strict_preservation_edit(w, keys, [[3.0, 7.0]], protected)
        with self.assertRaises(InfeasibleEdit):
            soft_preservation_exact_edit(w, keys, [[3.0, 6.0]], protected)

    def test_full_protected_span_rejects_change(self):
        w = self.rng.normal(size=(2, 8))
        k = self.rng.normal(size=(8, 2))
        with self.assertRaises(InfeasibleEdit):
            strict_preservation_edit(w, k, w @ k + 1.0, np.eye(8))
        edit = strict_preservation_edit(w, k, w @ k, np.eye(8))
        np.testing.assert_array_equal(edit.delta, np.zeros_like(w))

    def test_empty_protected_set(self):
        w = np.zeros((1, 3))
        k = np.eye(3)
        result = strict_preservation_edit(w, k, [[1, 2, 3]], np.empty((3, 0)))
        np.testing.assert_allclose(result.delta, [[1, 2, 3]])

    def test_near_span_retention_bound(self):
        w = self.rng.normal(size=(2, 8))
        k0 = np.eye(8)[:, :4]
        k = np.eye(8)[:, 4:6]
        e = strict_preservation_edit(w, k, np.ones((2, 2)), k0)
        oldish = self.rng.normal(size=8)
        oldish[4:] *= 1e-4
        change = np.linalg.norm(e.delta @ oldish)
        bound = e.update_spectral_norm * np.linalg.norm(oldish[4:])
        self.assertLessEqual(change, bound + 1e-14)

    def test_invalid_inputs_rejected(self):
        w, k, v, k0 = np.zeros((1, 2)), np.ones((2, 1)), np.zeros((1, 1)), np.eye(2)
        for tolerance in (float('nan'), float('inf'), -1):
            with self.assertRaises(ValueError):
                strict_preservation_edit(w, k, v, k0, rtol=tolerance)
        with self.assertRaises(ValueError):
            strict_preservation_edit([[float('nan'), 0]], k, v, k0)

    def test_rls_matches_batch_ridge_and_order(self):
        x = self.rng.normal(size=(16, 200))
        y = self.rng.normal(size=(3, 200))
        ridge = 2.0
        exact = np.linalg.solve(x @ x.T + ridge * np.eye(16), x @ y.T).T
        for order in (np.arange(200), self.rng.permutation(200)):
            rls = FrozenFeatureRLS.initialize(16, 3, ridge, 'fixed-v1')
            for idx in np.array_split(order, 20):
                rls.update(x[:, idx], y[:, idx], 'fixed-v1')
            np.testing.assert_allclose(rls.weight, exact, atol=1e-12, rtol=1e-12)
            self.assertEqual(rls.observations, 200)
            with self.assertRaises(ValueError):
                rls.update(x[:, :1], y[:, :1], 'changed-v2')

    def test_semantic_drift_edit_exact_across_grid(self):
        p, x, sigma, r = np.meshgrid(
            np.geomspace(1e-8, .9999, 13), [.05, 1, 8], [.01, .2, 2], [.001, .1, 1], indexing='ij')
        mu = drift_for_discounted_hit(p, x, sigma, r)
        actual = np.exp(-discount_hit_rate(mu, sigma, r) * x)
        np.testing.assert_allclose(actual, p, rtol=2e-12, atol=1e-15)

    def test_rls_overflow_rejects_without_partial_commit(self):
        rls = FrozenFeatureRLS.initialize(2, 1, 1.0, 'fixed-v1')
        rls.update([[1.0], [2.0]], [[3.0]], 'fixed-v1')
        before = (rls.weight.copy(), rls.inverse_gram.copy(), rls.observations)
        with self.assertRaises(InfeasibleEdit):
            rls.update([[1e200], [1e200]], [[1.0]], 'fixed-v1')
        np.testing.assert_array_equal(rls.weight, before[0])
        np.testing.assert_array_equal(rls.inverse_gram, before[1])
        self.assertEqual(rls.observations, before[2])

    def test_rollback_exact_bytes_and_stale_candidate_rejection(self):
        source = np.array([[1, 2, 3], [4, 5, 6]], dtype=np.float32)
        keys = np.eye(3)[:, :1]
        protected = np.eye(3)[:, 1:]
        targets = np.array([[7], [8]])
        e = strict_preservation_edit(source, keys, targets, protected)
        p = stage_edit(source, e.delta, keys, targets, protected,
                       feature_identity='feature-v1', expected_source_digest=weight_digest(source))
        candidate = p.materialize(source, 'feature-v1')
        restored = p.rollback(candidate)
        self.assertEqual(restored.tobytes(), source.tobytes())
        self.assertEqual(restored.dtype, source.dtype)
        self.assertEqual(weight_digest(restored), p.source_digest)
        np.testing.assert_array_equal(source, [[1, 2, 3], [4, 5, 6]])
        candidate[0, 1] += 1
        with self.assertRaises(ValueError):
            p.rollback(candidate)
        with self.assertRaises(ValueError):
            p.materialize(source, 'feature-v2')
        modified_source = source.copy()
        modified_source[0, 0] += 1
        with self.assertRaises(ValueError):
            p.materialize(modified_source, 'feature-v1')

    def test_stored_precision_checked_before_adoption(self):
        source = np.array([[1.0, 0.0]], dtype=np.float16)
        keys = np.array([[1.0], [0.0]])
        targets = np.array([[1.0001]])
        protected = np.array([[0.0], [1.0]])
        e = strict_preservation_edit(source, keys, targets, protected)
        self.assertLess(e.target_residual, 1e-14)
        with self.assertRaises(InfeasibleEdit):
            stage_edit(source, e.delta, keys, targets, protected,
                       feature_identity='v1', target_tolerance=1e-8)


if __name__ == '__main__':
    unittest.main(verbosity=2)
