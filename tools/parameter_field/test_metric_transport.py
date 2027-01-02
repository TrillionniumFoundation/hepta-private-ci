"""Independent raw-row and analytic controls for coordinate-covariant costs."""
import unittest
import numpy as np
from numpy.testing import assert_allclose
from scipy.linalg import lstsq

from .mergeable_readout import leaf, merge
from .summary_transport import transport, ridge_recover
from .metric_transport import (QuadraticPenalty, make_penalty, pullback_penalty,
                               recover_metric, metric_objective,
                               metric_perturbation_bound)


def centered(a, axis):
    return a - a.mean(axis=axis, keepdims=True)


class MetricTransportTests(unittest.TestCase):
    def setUp(self):
        self.rng = np.random.default_rng(20270101)

    def test_nonorthogonal_transport_preserves_old_solution_not_isotropic_ridge(self):
        h, target = np.eye(2), np.array([[1., -1.], [1., -1.]])
        old = leaf(h, target, [0, 1], "old")
        p = make_penalty(np.eye(2), np.zeros((2, 2)), coordinate_id="old", penalty_id="p")
        t = np.diag([100., 1.])
        new, _ = transport(old, t, source_coordinate_id="old", target_coordinate_id="new")
        pulled = pullback_penalty(p, t, source_coordinate_id="old", target_coordinate_id="new")
        w, info = recover_metric(new, pulled, coordinate_id="new")
        assert_allclose(t @ w.T, 0.5 * target, atol=1e-14)
        wrong, _ = ridge_recover(new, 1.)
        self.assertGreater(np.linalg.norm(t @ wrong.T - 0.5 * target), 0.7)
        self.assertGreater(metric_objective(new, pulled, wrong, coordinate_id="new"), info["objective"])

    def test_rectangular_prior_retains_linear_term_and_irreducible_constant(self):
        old = leaf(np.eye(2), np.zeros((2, 2)), [0, 1], "old")
        prior = np.array([[1., 0.], [-1., 0.]])
        p = make_penalty(np.diag([1., 2.]), prior, coordinate_id="old", penalty_id="p")
        t = np.ones((2, 1))
        new, _ = transport(old, t, source_coordinate_id="old", target_coordinate_id="new")
        pulled = pullback_penalty(p, t, source_coordinate_id="old", target_coordinate_id="new")
        self.assertAlmostEqual(pulled.residual_squared, 1.6, places=13)
        w, _ = recover_metric(new, pulled, coordinate_id="new")
        assert_allclose(w[:, 0], [1/7, -1/7], atol=1e-14)
        for value in (-2., 0., 0.3, 4.):
            probe = np.array([[value], [-value]])
            actual = metric_objective(new, pulled, probe, coordinate_id="new")
            raw = 0.5 * (np.linalg.norm(t @ probe.T)**2 +
                         np.linalg.norm(np.diag([1., 2.]) @ (t @ probe.T-prior.T))**2)
            self.assertAlmostEqual(actual, raw, places=12)

    def test_expansion_preserves_null_anchor_and_does_not_claim_unique(self):
        target = np.array([[2., -2.], [3., -3.]])
        s = leaf(np.eye(2), target, [0, 1], "old")
        p = make_penalty(np.eye(2), np.zeros((2, 2)), coordinate_id="old", penalty_id="p")
        t = np.array([[1., 0., 1.], [0., 1., 0.]])
        s, _ = transport(s, t, source_coordinate_id="old", target_coordinate_id="new")
        p = pullback_penalty(p, t, source_coordinate_id="old", target_coordinate_id="new")
        with self.assertRaisesRegex(ValueError, "rank"):
            recover_metric(s, p, coordinate_id="new")
        anchor = np.array([[5., 2., -1.], [-5., -2., 1.]])
        w, info = recover_metric(s, p, coordinate_id="new", anchor=anchor, rank_policy="closest_anchor")
        reference = anchor.T + np.linalg.pinv(t) @ (target/2-t @ anchor.T)
        assert_allclose(w.T, reference, atol=1e-13)
        self.assertEqual(info["numerical_nullity"], 1)

    def test_random_rectangular_transforms_match_independent_raw_rows(self):
        for new_d in (2, 4, 7):
            for _ in range(8):
                h = self.rng.normal(size=(17, 5))
                y = centered(self.rng.normal(size=(17, 3)), 1)
                l = self.rng.normal(size=(8, 5))
                w0 = centered(self.rng.normal(size=(3, 5)), 0)
                t = self.rng.normal(size=(5, new_d))
                s = leaf(h, y, range(17), "a")
                p = make_penalty(l, w0, coordinate_id="a", penalty_id="p")
                ns, _ = transport(s, t, source_coordinate_id="a", target_coordinate_id="b")
                np_ = pullback_penalty(p, t, source_coordinate_id="a", target_coordinate_id="b")
                got, info = recover_metric(ns, np_, coordinate_id="b", rank_policy="closest_anchor")
                a, b = np.vstack((h @ t, l @ t)), np.vstack((y, l @ w0.T))
                reference, _, _, _ = lstsq(a, b, lapack_driver="gelsd")
                assert_allclose(got.T, reference, atol=3e-12, rtol=3e-12)
                self.assertAlmostEqual(info["objective"], np.linalg.norm(a @ reference-b)**2/2, places=10)

    def test_disjoint_cells_reconcile_coordinates_and_add_global_penalty_once(self):
        h = self.rng.normal(size=(64, 4))
        y = centered(self.rng.normal(size=(64, 3)), 1)
        w0 = centered(self.rng.normal(size=(3, 4)), 0)
        l = np.diag([1., 2., 3., 4.])
        p = make_penalty(l, w0, coordinate_id="canonical", penalty_id="global")
        leaves = []
        for i, rows in enumerate(np.array_split(np.arange(64), 8)):
            t = np.eye(4)
            t[0, 1] = 0.2 * (i+1)
            local = leaf(h[rows] @ t, y[rows], rows, "local-"+str(i))
            aligned, _ = transport(local, np.linalg.inv(t),
                                   source_coordinate_id=local.coordinate_id,
                                   target_coordinate_id="canonical")
            leaves.append(aligned)
        pooled = leaves[0]
        for item in leaves[1:]:
            pooled = merge(pooled, item)
        got, info = recover_metric(pooled, p, coordinate_id="canonical")
        reference = np.linalg.solve(h.T @ h+l.T @ l, h.T @ y+l.T @ l @ w0.T)
        assert_allclose(got.T, reference, atol=2e-13)
        raw = np.linalg.norm(h @ reference-y)**2/2+np.linalg.norm(l @ (reference-w0.T))**2/2
        self.assertAlmostEqual(info["objective"], raw, places=11)
        duplicated = make_penalty(np.sqrt(8)*l, w0, coordinate_id="canonical", penalty_id="wrong")
        wrong, _ = recover_metric(pooled, duplicated, coordinate_id="canonical")
        self.assertGreater(np.linalg.norm(wrong-got), 0.1)

    def test_joint_design_and_target_drift_bound_against_true_optimum(self):
        for _ in range(12):
            h = self.rng.normal(size=(20, 4))
            y = centered(self.rng.normal(size=(20, 3)), 1)
            l = np.diag([1., 2., 3., 4.])
            w0 = centered(self.rng.normal(size=(3, 4)), 0)
            s = leaf(h, y, range(20), "base")
            p = make_penalty(l, w0, coordinate_id="base", penalty_id="p")
            w, _ = recover_metric(s, p, coordinate_id="base")
            a, b = np.vstack((h, l)), np.vstack((y, l @ w0.T))
            e = self.rng.normal(size=a.shape)*0.003
            f = centered(self.rng.normal(size=b.shape)*0.002, 1)
            bound = metric_perturbation_bound(s, p, w, coordinate_id="base",
                design_drift_bound=np.linalg.norm(e, 2), target_drift_bound=np.linalg.norm(f),
                evidence_scope="entire generated stacked panel")
            exact, _, _, _ = lstsq(a+e, b+f, lapack_driver="gelsy")
            distance = np.linalg.norm(w.T-exact)
            gap = (np.linalg.norm((a+e) @ w.T-(b+f))**2 -
                   np.linalg.norm((a+e) @ exact-(b+f))**2)/2
            self.assertLessEqual(distance, bound["solution_error_upper_bound"]+1e-12)
            self.assertLessEqual(gap, bound["objective_gap_upper_bound"]+1e-12)

    def test_original_target_residual_and_rhs_mean_remain_in_objective(self):
        h = np.ones((3, 1))
        y = np.array([[2., -2.], [-1., 1.], [-1., 1.]])
        s = leaf(h, y, range(3), "a")
        p = QuadraticPenalty(np.ones((1, 1)), np.array([[2., 0.]]), 0., "a", "p")
        w, info = recover_metric(s, p, coordinate_id="a")
        assert_allclose(w, [[0.25], [-0.25]], atol=1e-14)
        raw = (np.linalg.norm(h @ w.T-y)**2+np.linalg.norm(w.T-p.rhs)**2)/2
        self.assertAlmostEqual(info["objective"], raw, places=13)
        self.assertGreaterEqual(info["orthogonal_residual_squared"], 11.999999999)

    def test_stale_coordinates_duplicate_rows_and_unresolved_curvature_reject(self):
        s = leaf(np.eye(2), np.zeros((2, 2)), [0, 1], "a")
        p = make_penalty(np.eye(2), np.zeros((2, 2)), coordinate_id="a", penalty_id="p")
        with self.assertRaisesRegex(ValueError, "coordinates"):
            recover_metric(s, p, coordinate_id="stale")
        with self.assertRaisesRegex(ValueError, "duplicate"):
            merge(s, s)
        with self.assertRaisesRegex(ValueError, "strong-convexity"):
            metric_perturbation_bound(s, p, np.zeros((2, 2)), coordinate_id="a",
                design_drift_bound=2., target_drift_bound=0., evidence_scope="full")
        with self.assertRaisesRegex(ValueError, "nonfinite"):
            pullback_penalty(p, np.full((2, 2), 1e308),
                             source_coordinate_id="a", target_coordinate_id="b")

    def test_tiny_gradient_norm_is_nonzero_and_underflowed_product_is_rejected(self):
        p = make_penalty([[0.]], [[0.], [0.]], coordinate_id="a", penalty_id="p")
        s = leaf([[1e-150]], [[1e-150, -1e-150]], [0], "a")
        bound = metric_perturbation_bound(s, p, [[0.], [0.]], coordinate_id="a",
            design_drift_bound=0., target_drift_bound=0., evidence_scope="entire tiny panel")
        self.assertAlmostEqual(bound["solution_error_upper_bound"], np.sqrt(2), places=14)
        self.assertGreater(bound["true_gradient_upper_bound"], 0.)
        small = leaf([[1e-150]], [[1e-180, -1e-180]], [0], "a")
        with self.assertRaisesRegex(ValueError, "floating-point domain"):
            metric_perturbation_bound(small, p, [[0.], [0.]], coordinate_id="a",
                design_drift_bound=0., target_drift_bound=0., evidence_scope="entire tiny panel")

    def test_huge_anchor_cannot_destroy_unique_solution(self):
        p = make_penalty([[0.]], [[0.], [0.]], coordinate_id="a", penalty_id="p")
        s = leaf([[1.]], [[1., -1.]], [0], "a")
        w, info = recover_metric(s, p, coordinate_id="a", anchor=[[1e16], [-1e16]])
        assert_allclose(w, [[1.], [-1.]], rtol=0, atol=1e-14)
        self.assertLess(info["stationarity_residual_fro"], 1e-14)

    def test_target_bound_underflow_and_nonfinite_singular_spectrum_reject(self):
        p = make_penalty([[0.]], [[0.], [0.]], coordinate_id="a", penalty_id="p")
        s = leaf([[1e-150]], [[0., 0.]], [0], "a")
        with self.assertRaisesRegex(ValueError, "floating-point domain"):
            metric_perturbation_bound(s, p, [[0.], [0.]], coordinate_id="a",
                design_drift_bound=0., target_drift_bound=np.sqrt(2)*1e-200,
                evidence_scope="complete target-drift panel")
        extreme = QuadraticPenalty(np.full((4, 1), 1e308), np.zeros((4, 2)), 0., "a", "p")
        with self.assertRaisesRegex(ValueError, "singular spectrum"):
            recover_metric(s, extreme, coordinate_id="a", rank_policy="closest_anchor")


if __name__ == "__main__":
    unittest.main()
