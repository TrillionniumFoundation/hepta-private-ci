"""Independent full-constraint controls for finite completion interpolation."""
import unittest
import numpy as np
from .completion_readout import completion_margin_patch, apply_completion_patch
from .margin_readout import minimum_margin_patch


class CompletionReadoutTests(unittest.TestCase):
    def build(self, w, h, targets, margin=.7, **kwargs):
        return completion_margin_patch(
            w, h, targets, margin, query_ids=range(len(h)),
            coordinate_id="frozen-test-coordinate", **kwargs)

    def test_40_raw_equality_oracles(self):
        rng = np.random.default_rng(937113)
        for n in range(1, 5):
            for _ in range(10):
                d, p = 8, 2
                basis, _ = np.linalg.qr(rng.normal(size=(d, p)))
                h = rng.normal(size=(n, d))
                w = .2*rng.normal(size=(2, d))
                labels = rng.integers(0, 2, n)
                scores = h@w.T
                selected = np.zeros((n, 2))
                for i, target in enumerate(labels):
                    gap = max(0., .7-scores[i, target]+scores[i, 1-target])/2
                    selected[i, target], selected[i, 1-target] = gap, -gap
                constraints = np.vstack([h, basis.T])
                rhs = np.vstack([selected, np.zeros((p, 2))])
                expected = constraints.T@np.linalg.solve(constraints@constraints.T, rhs)
                left, right, info = self.build(w, h, labels, protected_basis=basis)
                actual = left@right.T
                np.testing.assert_allclose(actual.T, expected, rtol=1e-10, atol=1e-10)
                np.testing.assert_allclose(constraints@actual.T, rhs, rtol=1e-10, atol=1e-10)
                full, _ = np.linalg.qr(constraints.T, mode="complete")
                null = full[:, n+p:]
                variation = null@rng.normal(size=(null.shape[1], 2))
                self.assertGreaterEqual(np.linalg.norm(expected+variation)**2+1e-10,
                                        np.linalg.norm(expected)**2)
                self.assertFalse(info["global_margin_minimum_claimed"])

    def test_three_token_actual_greedy_induction_toy(self):
        target = [1, 2, 0]
        h = np.eye(4)[:3]
        protected = np.eye(4)[:, 3:]
        w = np.zeros((3, 4))
        left, right, info = self.build(w, h, target, .5, protected_basis=protected,
                                      max_protected_drift=0.)
        candidate = apply_completion_patch(w, left, right,
            expected_field_sha256=info["base_field_sha256"])
        prefix = []
        for _ in range(8):
            hidden = h[len(prefix)] if prefix == target[:len(prefix)] and len(prefix) < 3 else np.ones(4)/4
            token = int(np.argmax(candidate@hidden))
            prefix.append(token)
            if token == 0:
                break
        self.assertEqual(prefix, target)
        np.testing.assert_array_equal(candidate@protected, w@protected)

    def test_separate_local_patches_interfere_but_joint_interpolation_passes(self):
        w = np.zeros((2, 2)); h = np.array([[1., 0.], [.5, 1.]])
        local = np.zeros_like(w)
        for row, target in zip(h, [0, 1]):
            a, b, _ = minimum_margin_patch(w, row, target, 1.)
            local += np.outer(a, b)
        self.assertLess(float((local@h[0])[0]-(local@h[0])[1]), 1.)
        a, b, info = self.build(w, h, [0, 1], 1.)
        self.assertTrue(all(v >= 1.-1e-12 for v in info["materialized_margins"]))

    def test_rank_deficiency_full_protection_and_bad_basis_reject(self):
        w = np.zeros((2, 2)); h = np.array([[1., 0.], [1., 0.]])
        with self.assertRaisesRegex(ValueError, "full row rank"):
            self.build(w, h, [0, 1])
        with self.assertRaisesRegex(ValueError, "full protection"):
            self.build(w, h[:1], [0], protected_basis=np.eye(2))
        with self.assertRaisesRegex(ValueError, "orthonormal"):
            self.build(w, h[:1], [0], protected_basis=np.array([[1.01], [0.]]))

    def test_requested_and_actual_norm_budgets(self):
        w = np.full((2, 1), 1e16)
        with self.assertRaisesRegex(ValueError, "materialized update budget"):
            self.build(w, np.ones((1, 1)), [0], 3., max_update_norm=2.2)
        a, b, info = self.build(w, np.ones((1, 1)), [0], 3., max_update_norm=3.)
        self.assertAlmostEqual(info["requested_update_frobenius_norm"], np.sqrt(4.5))
        self.assertAlmostEqual(info["materialized_update_frobenius_norm"], np.sqrt(8.))

    def test_noop_identity_validation_and_parent_rejection(self):
        w = np.array([[10., 0.], [-10., 0.]])
        a, b, info = self.build(w, np.array([[1., 0.], [2., 0.]]), [0, 0])
        self.assertEqual(a.shape[1], 0)
        np.testing.assert_array_equal(apply_completion_patch(w, a, b,
            expected_field_sha256=info["base_field_sha256"]), w)
        with self.assertRaisesRegex(ValueError, "parent|base field"):
            apply_completion_patch(w+1., a, b, expected_field_sha256=info["base_field_sha256"])
        with self.assertRaisesRegex(ValueError, "duplicate"):
            completion_margin_patch(w, np.eye(2), [0, 1], 1.,
                                    query_ids=[3, 3], coordinate_id="same")
        with self.assertRaisesRegex(ValueError, "target index"):
            self.build(w, np.eye(2)[:1], [True])



    def test_protected_query_roundoff_cannot_create_false_editability(self):
        q = np.array([[-0.01810809418132675], [-0.8719582579701451],
                      [-0.30555294371058495], [-0.38209722829744036]])
        w = np.zeros((2, 4))
        with self.assertRaisesRegex(ValueError, "full row rank"):
            self.build(w, q.T, [0], 1., protected_basis=q)


if __name__ == "__main__":
    unittest.main()
