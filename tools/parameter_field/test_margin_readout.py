"""Independent review tests for the hard-target readout reference."""
import itertools
import math
import unittest
import numpy as np

from .margin_readout import (
    apply_margin_patch, field_identity, minimum_margin_patch,
    project_target_margin,
)


def independent_small_qp(scores, target, margin):
    """Enumerate inequality faces; solve each equality-constrained QP."""
    s = np.asarray(scores, dtype=float)
    others = [j for j in range(s.size) if j != target]
    a = np.zeros((len(others), s.size))
    for row, j in enumerate(others):
        a[row, target], a[row, j] = 1., -1.
    rhs = s[others] - s[target] + margin
    feasible = []
    for bits in itertools.product((0, 1), repeat=len(others)):
        selected = np.flatnonzero(bits)
        if len(selected):
            face = a[selected]
            multipliers = np.linalg.solve(face @ face.T, rhs[selected])
            if np.any(multipliers < -1e-10):
                continue
            candidate = face.T @ multipliers
        else:
            candidate = np.zeros(s.size)
        if np.all(a @ candidate >= rhs - 1e-10):
            feasible.append(candidate)
    if not feasible:
        raise AssertionError("QP enumeration found no feasible KKT point")
    return min(feasible, key=lambda x: float(x @ x))


class MarginReadoutTests(unittest.TestCase):
    def test_120_independent_qp_faces(self):
        rng = np.random.default_rng(20261230)
        count = 0
        for size in range(2, 8):
            for _ in range(20):
                scores = 3*rng.normal(size=size)
                target = int(rng.integers(size))
                margin = float(rng.uniform(.1, 2.))
                result, info = project_target_margin(scores, target, margin)
                reference = independent_small_qp(scores, target, margin)
                np.testing.assert_allclose(result, reference, rtol=1e-11, atol=1e-11)
                self.assertTrue(info["float64_diagnostics_only"])
                count += 1
        self.assertEqual(count, 120)

    def test_binary_and_multiclass_ties(self):
        delta, _ = project_target_margin([2., 0.], 1, 1.)
        np.testing.assert_allclose(delta, [-1.5, 1.5], atol=1e-14)
        delta, info = project_target_margin([0., 2., 2.], 0, 1.)
        np.testing.assert_allclose(delta, [2., -1., -1.], atol=1e-14)
        self.assertEqual(info["active_competitors"], 2)

    def test_protected_span_materialization_and_norm(self):
        rng = np.random.default_rng(71)
        q, _ = np.linalg.qr(rng.normal(size=(7, 3)))
        w, h = rng.normal(size=(5, 7)), rng.normal(size=7)
        left, right, info = minimum_margin_patch(w, h, 2, .7, protected_basis=q)
        result = apply_margin_patch(w, left, right,
                                    expected_field_sha256=info["base_field_sha256"])
        logits = result @ h
        self.assertGreaterEqual(float(min(logits[2]-np.delete(logits, 2))), .7-1e-12)
        np.testing.assert_allclose((result-w) @ q, 0., atol=3e-14, rtol=0.)
        np.testing.assert_allclose((result-w).sum(axis=0), 0., atol=3e-14, rtol=0.)
        self.assertAlmostEqual(np.linalg.norm(result-w), info["update_frobenius_norm"], places=12)
        self.assertFalse(left.flags.writeable)
        self.assertFalse(right.flags.writeable)
        self.assertTrue(info["dense_materialization_included"])

    def test_full_span_exact_and_nearly_orthonormal(self):
        eps = 2.**-36
        h = np.array([1., 1.-4*eps])
        for q in (np.eye(2), np.diag([1.-eps, 1.+eps])):
            with self.assertRaisesRegex(ValueError, "no numerically resolved"):
                minimum_margin_patch(np.zeros((2, 2)), h, 0, 1., protected_basis=q)
            left, right, info = minimum_margin_patch([[2., 0.], [0., 0.]],
                [1., 0.], 0, 1., protected_basis=q)
            self.assertFalse(np.any(left))
            self.assertFalse(np.any(right))
            self.assertEqual(info["update_frobenius_norm"], 0.)

    def test_near_orthogonal_basis_preserves_its_actual_span(self):
        q = np.array([[1.+1e-11], [0.]])
        left, right, info = minimum_margin_patch(np.zeros((2, 2)),
            [1., 1.], 0, 1e12, protected_basis=q)
        np.testing.assert_array_equal((left[:, None]*right) @ q, np.zeros((2, 1)))
        self.assertEqual(info["materialized_f64_protected_score_drift_fro"], 0.)

    def test_underflow_cannot_bypass_budget(self):
        w = np.zeros((2, 1))
        with self.assertRaisesRegex(ValueError, "budget"):
            minimum_margin_patch(w, [1e-150], 0, 1e-200, max_update_norm=1e-60)
        left, right, info = minimum_margin_patch(w, [1e-150], 0, 1e-200)
        reference = math.sqrt(.5)*1e-50
        stable = math.hypot(*left)*math.hypot(*right)
        self.assertTrue(math.isclose(stable, reference, rel_tol=2e-14))
        self.assertTrue(math.isclose(info["update_frobenius_norm"], reference, rel_tol=2e-14))
        self.assertGreater(info["update_frobenius_norm"], 1e-60)

    def test_unresolved_scale_and_stored_candidate_rejected(self):
        with self.assertRaisesRegex(ValueError, "not resolved"):
            project_target_margin([1e16, 1e16], 0, 1.)
        w = np.array([[1e16, -1e16], [1e16, -1e16]])
        with self.assertRaisesRegex(ValueError, "not resolved"):
            minimum_margin_patch(w, [1., 1.], 0, 1.)

    def test_common_offset_does_not_distort_representable_gap(self):
        delta, _ = project_target_margin([1e16, 1e16+2.], 0, 1.)
        np.testing.assert_array_equal(delta, [1.5, -1.5])

    def test_budget_and_nearly_protected_direction(self):
        q = np.array([[1.], [0.]])
        w = np.zeros((2, 2))
        _, _, a = minimum_margin_patch(w, [1., 1.], 0, 1., protected_basis=q)
        _, _, b = minimum_margin_patch(w, [1., .1], 0, 1., protected_basis=q)
        self.assertAlmostEqual(b["update_frobenius_norm"]/a["update_frobenius_norm"], 10.)
        with self.assertRaisesRegex(ValueError, "budget"):
            minimum_margin_patch(w, [1., .1], 0, 1., protected_basis=q, max_update_norm=1.)
        with self.assertRaisesRegex(ValueError, "no numerically resolved"):
            minimum_margin_patch(w, [1., 1e-14], 0, 1., protected_basis=q)

    def test_wrong_parent_and_input_validation(self):
        w = np.zeros((3, 2))
        left, right, info = minimum_margin_patch(w, [1., 0.], 1, 1.)
        with self.assertRaisesRegex(ValueError, "identity"):
            apply_margin_patch(w+1., left, right, expected_field_sha256=info["base_field_sha256"])
        self.assertNotEqual(field_identity(w), field_identity(w.reshape(2, 3)))
        for target in (True, -1, 3, 1.5):
            with self.assertRaises(ValueError):
                project_target_margin([0., 0., 0.], target, 1.)
        for margin in (False, 0, -1, float("nan"), float("inf")):
            with self.assertRaises(ValueError):
                project_target_margin([0., 0.], 0, margin)
        with self.assertRaisesRegex(ValueError, "orthonormal"):
            minimum_margin_patch(w, [1., 0.], 1, 1., protected_basis=[[2.], [0.]])



    def test_materialized_norm_rounding_must_obey_budget(self):
        field = np.full((2, 1), 1e16)
        query = np.array([1.])
        with self.assertRaisesRegex(ValueError, "materialized edit"):
            minimum_margin_patch(field, query, 0, 3., max_update_norm=2.2)
        left, right, info = minimum_margin_patch(
            field, query, 0, 3., max_update_norm=3.)
        candidate = apply_margin_patch(
            field, left, right,
            expected_field_sha256=info["base_field_sha256"])
        actual = np.linalg.norm(candidate-field)
        self.assertAlmostEqual(actual, np.sqrt(8.))
        self.assertAlmostEqual(info["requested_update_frobenius_norm"], np.sqrt(4.5))
        self.assertEqual(info["update_frobenius_norm"], actual)
        self.assertEqual(info["materialized_update_frobenius_norm"], actual)
        self.assertGreaterEqual(info["materialized_f64_margin"], 3.)



    def test_stored_protection_cannot_hide_behind_large_score_cancellation(self):
        field = np.array([[1e16, 1e15], [1e16, 1e15]])
        query = np.array([1., -1.])
        protected = np.array([[1.], [1.]])/np.sqrt(2.)
        with self.assertRaisesRegex(ValueError, "original-space protection"):
            minimum_margin_patch(field, query, 0, 6., protected_basis=protected)


if __name__ == "__main__":
    unittest.main()

