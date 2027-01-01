"""Numerical identities, missing-information controls and finite-panel bounds."""
import unittest
import numpy as np

if __package__:
    from .mergeable_readout import leaf, merge, objective, recover
    from .summary_transport import transport, augmented_leaf, transport_augmented, ridge_recover, perturbation_bound
else:
    from mergeable_readout import leaf, merge, objective, recover
    from summary_transport import transport, augmented_leaf, transport_augmented, ridge_recover, perturbation_bound


def centered(a):
    return a-a.mean(axis=1, keepdims=True)


class TransportTests(unittest.TestCase):
    def setUp(self):
        self.rng = np.random.default_rng(20261230)

    def test_rectangular_rank_deficient_and_zero_maps_preserve_loss(self):
        for n, old, new in [(2, 7, 9), (31, 4, 9), (31, 9, 3), (8, 4, 4)]:
            h = self.rng.normal(size=(n, old))
            d = centered(self.rng.normal(size=(n, 5)))
            s = leaf(h, d, range(n), "old")
            for t in [self.rng.normal(size=(old, new)), np.zeros((old, new))]:
                if new > 1:
                    t[:, -1] = t[:, 0]
                out, meta = transport(s, t, source_coordinate_id="old", target_coordinate_id="new")
                self.assertEqual(out.row_ids, s.row_ids)
                self.assertEqual(out.r.shape, (min(n, new), new))
                for _ in range(3):
                    w = self.rng.normal(size=(5, new)); w -= w.mean(axis=0)
                    truth = np.linalg.norm(h @ t @ w.T-d)**2
                    self.assertAlmostEqual(objective(out, w)/max(1, truth), truth/max(1, truth), places=12)
                self.assertFalse(out.r.flags.writeable)
                self.assertEqual(meta["zero_padding_rows"], max(0, min(n, new)-min(n, old, new)))

    def test_projection_preserves_discarded_target_residual(self):
        h = np.eye(2); d = np.array([[1., -1.], [2., -2.]])
        s = leaf(h, d, range(2), "old")
        out, meta = transport(s, np.array([[1.], [0.]]), source_coordinate_id="old", target_coordinate_id="new")
        self.assertAlmostEqual(out.residual_squared, 8.)
        self.assertAlmostEqual(meta["added_orthogonal_residual_squared"], 8.)
        w, _ = recover(out)
        self.assertAlmostEqual(objective(out, w), 8.)

    def test_transport_and_shard_merge_commute_at_objective_level(self):
        h = self.rng.normal(size=(39, 7)); d = centered(self.rng.normal(size=(39, 4)))
        t = self.rng.normal(size=(7, 11))
        leaves = [leaf(h[ix], d[ix], ix, "old") for ix in np.array_split(np.arange(39), 4)]
        merged = leaves[0]
        for s in leaves[1:]:
            merged = merge(merged, s)
        before, _ = transport(merged, t, source_coordinate_id="old", target_coordinate_id="new")
        after = None
        for s in leaves:
            new, _ = transport(s, t, source_coordinate_id="old", target_coordinate_id="new")
            after = new if after is None else merge(after, new)
        wa, _ = ridge_recover(before, .3); wb, _ = ridge_recover(after, .3)
        np.testing.assert_allclose(wa, wb, atol=2e-13, rtol=2e-12)
        self.assertEqual(before.row_ids, after.row_ids)
        self.assertAlmostEqual(objective(before, wa), objective(after, wa), places=11)

    def test_joint_drift_summary_matches_direct_rows(self):
        h = self.rng.normal(size=(45, 6)); u = self.rng.normal(size=(45, 3))
        t = self.rng.normal(size=(6, 5)); v = self.rng.normal(size=(5, 3))
        d = centered(self.rng.normal(size=(45, 4)))
        s = augmented_leaf(h, u, d, range(45), "augmented")
        out, _ = transport_augmented(s, t, v, source_coordinate_id="augmented", target_coordinate_id="new")
        truth = leaf(h @ t+u @ v.T, d, range(45), "new")
        a, _ = ridge_recover(out, .07); b, _ = ridge_recover(truth, .07)
        np.testing.assert_allclose(a, b, atol=2e-13, rtol=2e-12)
        self.assertAlmostEqual(objective(out, a), objective(truth, a), places=11)

    def test_missing_cross_target_information_cannot_be_recovered(self):
        h = np.array([[1.], [0.]]); u = np.array([[0.], [1.]])
        dp = np.array([[0., 0.], [1., -1.]]); dm = -dp
        sp = leaf(h, dp, range(2), "old"); sm = leaf(h, dm, range(2), "old")
        np.testing.assert_array_equal(sp.r, sm.r)
        np.testing.assert_array_equal(sp.rhs, sm.rhs)
        self.assertEqual(sp.residual_squared, sm.residual_squared)
        newp, _ = ridge_recover(leaf(h+u, dp, range(2), "new"), 1.)
        newm, _ = ridge_recover(leaf(h+u, dm, range(2), "new"), 1.)
        self.assertGreater(np.linalg.norm(newp-newm), .9)

    def test_rank_one_weight_edit_can_give_full_rank_feature_drift(self):
        n = 13
        pre = np.where(np.tril(np.ones((n, n), dtype=bool)), 0., -2.)
        update = np.ones((n, n))
        drift = np.maximum(pre+update, 0)-np.maximum(pre, 0)
        self.assertEqual(np.linalg.matrix_rank(update), 1)
        self.assertEqual(np.linalg.matrix_rank(drift), n)
        self.assertAlmostEqual(np.linalg.det(drift), 1.)

    def test_perturbation_bound_for_approximate_and_nonoptimal_candidates(self):
        for scale in [.001, .1, 1.]:
            h = self.rng.normal(size=(37, 7)); e = self.rng.normal(size=h.shape)*scale
            d = centered(self.rng.normal(size=(37, 5)))
            s = leaf(h, d, range(37), "approx")
            actual = leaf(h+e, d, range(37), "actual")
            w, _ = ridge_recover(s, .6); opt, _ = ridge_recover(actual, .6)
            w = np.asarray(w)+centered(self.rng.normal(size=(7, 5))).T*.01
            bound = perturbation_bound(s, w, ridge=.6, drift_spectral_bound=np.linalg.norm(e, 2), evidence_scope="full test panel")
            distance = np.linalg.norm(w-opt)
            gap = .5*(objective(actual, w)-objective(actual, opt))+.3*(np.linalg.norm(w)**2-np.linalg.norm(opt)**2)
            self.assertLessEqual(distance, bound["solution_error_upper_bound"]+1e-12)
            self.assertLessEqual(gap, bound["objective_gap_upper_bound"]+1e-12)

    def test_bound_requires_orthogonal_target_residual(self):
        h = np.zeros((2, 1)); d = np.array([[0., 0.], [1., -1.]])
        s = leaf(h, d, range(2), "approx")
        w, _ = ridge_recover(s, 1.)
        bound = perturbation_bound(s, w, ridge=1., drift_spectral_bound=1., evidence_scope="all two rows")
        self.assertAlmostEqual(bound["full_residual_fro_including_orthogonal_part"], np.sqrt(2))
        self.assertGreater(bound["solution_error_upper_bound"], 1.)
        opt, _ = ridge_recover(leaf(np.array([[0.], [1.]]), d, range(2), "actual"), 1.)
        self.assertGreater(np.linalg.norm(w-opt), .7)

    def test_coordinate_and_duplicate_rejections(self):
        s = leaf(np.eye(2), np.array([[1., -1.], [0., 0.]]), [0, 1], "old")
        for source, target in [("wrong", "new"), ("old", "old"), ("old", "")]:
            with self.assertRaises(ValueError):
                transport(s, np.eye(2), source_coordinate_id=source, target_coordinate_id=target)
        out, _ = transport(s, np.eye(2), source_coordinate_id="old", target_coordinate_id="new")
        with self.assertRaises(ValueError):
            merge(out, out)
        with self.assertRaises(ValueError):
            merge(out, leaf(np.eye(2), np.zeros((2, 2)), [2, 3], "old"))

    def test_invalid_bounds_and_numeric_overflow_rejected(self):
        s = leaf(np.eye(2), np.zeros((2, 2)), [0, 1], "old")
        for lam in [True, 0, -1, np.inf, np.nan]:
            with self.assertRaises(ValueError):
                ridge_recover(s, lam)
        for eps in [True, -1, np.inf, np.nan]:
            with self.assertRaises(ValueError):
                perturbation_bound(s, np.zeros((2, 2)), ridge=1, drift_spectral_bound=eps, evidence_scope="test")
        with self.assertRaises(ValueError):
            perturbation_bound(s, np.zeros((2, 2)), ridge=1, drift_spectral_bound=0, evidence_scope="")
        with self.assertRaises(ValueError):
            transport(s, np.full((2, 2), np.inf), source_coordinate_id="old", target_coordinate_id="new")

    def test_feature_scale_does_not_silently_discard_ridge_direction(self):
        h = np.diag([1e16, 1.]); d = np.array([[0., 0.], [1., -1.]])
        s = leaf(h, d, [0, 1], "scaled")
        w, meta = ridge_recover(s, 1.)
        np.testing.assert_allclose(w, [[0., .5], [0., -.5]], atol=2e-15)
        self.assertEqual(meta["augmented_numerical_rank"], 2)
        self.assertLess(meta["stationarity_residual_fro"], 1e-14)
        # Almost identical huge columns can still exceed float64 resolution.
        ill = leaf(np.array([[1e20, 1e20], [0., 0.]]), d, [0, 1], "ill")
        with self.assertRaises(ValueError):
            ridge_recover(ill, 1.)

    def test_original_row_identity_domain_is_preserved(self):
        h = np.eye(2); d = np.zeros((2, 2))
        for ids in [[True, 1], [np.bool_(False), 1], [1., 2], [-1, 2], [0, 2**63], [1, 1]]:
            with self.assertRaises(ValueError):
                leaf(h, d, ids, "old")
        valid = leaf(h, d, [np.int32(0), np.uint64(2**63-1)], "old")
        self.assertEqual(valid.row_ids, (0, 2**63-1))


if __name__ == "__main__":
    unittest.main(verbosity=2)
