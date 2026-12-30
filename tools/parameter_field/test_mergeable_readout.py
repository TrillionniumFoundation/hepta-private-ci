"""Mathematical regression controls for mergeable centered readout summaries."""
import unittest
import numpy as np
from tools.parameter_field.mergeable_readout import Summary, leaf, merge, objective, recover


def center(a):
    return a - a.mean(axis=1, keepdims=True)


def combine(items):
    while len(items) > 1:
        items = [merge(items[i], items[i + 1]) if i + 1 < len(items) else items[i]
                 for i in range(0, len(items), 2)]
    return items[0]


class MergeableReadoutTests(unittest.TestCase):
    def test_full_rank_exact_readout(self):
        h = np.array([[1., 0.], [0., 1.], [1., 1.], [2., -1.]])
        w = np.array([[1., -2.], [-1., 1.], [0., 1.]])
        s = merge(leaf(h[:2], h[:2] @ w.T, [0, 1], "c"),
                  leaf(h[2:], h[2:] @ w.T, [2, 3], "c"))
        got, meta = recover(s)
        np.testing.assert_allclose(got, w, atol=2e-14, rtol=2e-14)
        self.assertEqual(meta["rank"], 2)
        self.assertEqual(meta["remaining_dimensions"], 2)
        self.assertLess(meta["squared_objective"], 1e-25)

    def test_rank_one_closest_prior(self):
        h = np.array([[1., 1., 0.], [2., 2., 0.], [-1., -1., 0.]])
        w = np.array([[1., -2., 4.], [-1., 1., 2.], [0., 1., -6.]])
        before = np.arange(9, dtype=float).reshape(3, 3) / 3.
        p = np.array([[.5, .5, 0.], [.5, .5, 0.], [0., 0., 0.]])
        cb = before - before.mean(axis=0, keepdims=True)
        expected = before + (w - cb) @ p
        s = combine([leaf(h[i:i+1], h[i:i+1] @ w.T, [i], "c") for i in range(3)])
        got, meta = recover(s, before)
        np.testing.assert_allclose(got, expected, atol=2e-14, rtol=2e-14)
        np.testing.assert_allclose(got.mean(axis=0), before.mean(axis=0), atol=1e-14)
        np.testing.assert_allclose((got - before) @ (np.eye(3)-p), 0., atol=1e-14)
        self.assertEqual(meta["rank"], 1)
        alternate = got + np.array([[0., 0., 1.], [0., 0., -1.], [0., 0., 0.]])
        self.assertLess(abs(np.linalg.norm(alternate-before)**2 -
                            np.linalg.norm(got-before)**2 - 2.), 2e-13)

    def test_objective_identity_with_irreducible_residual(self):
        rng = np.random.default_rng(721)
        h = rng.normal(size=(11, 3))
        d = center(rng.normal(size=(11, 5)))
        parts = [(0, 2), (2, 5), (5, 11)]
        s = combine([leaf(h[a:b], d[a:b], range(a, b), "c") for a, b in parts])
        self.assertGreater(s.residual_squared, .1)
        for _ in range(5):
            w = rng.normal(size=(5, 3))
            direct = np.linalg.norm(h @ (w-w.mean(axis=0)).T-d)**2
            self.assertAlmostEqual(objective(s, w), direct, delta=2e-11)
        got, _ = recover(s)
        direct = np.linalg.lstsq(h, d, rcond=None)[0].T
        direct -= direct.mean(axis=0)
        np.testing.assert_allclose(got, direct, atol=2e-13, rtol=2e-13)

    def test_merge_topology_and_singular_values(self):
        rng = np.random.default_rng(903)
        h = rng.normal(size=(16, 4))
        d = center(rng.normal(size=(16, 7)))
        leaves = [leaf(h[i:i+4], d[i:i+4], range(i, i+4), "c") for i in range(0, 16, 4)]
        balanced = combine(leaves)
        folded = merge(merge(merge(leaves[0], leaves[1]), leaves[2]), leaves[3])
        a, am = recover(balanced); b, bm = recover(folded)
        np.testing.assert_allclose(a, b, atol=3e-13, rtol=3e-13)
        np.testing.assert_allclose(np.linalg.svd(balanced.r, compute_uv=False),
                                   np.linalg.svd(h, compute_uv=False),
                                   atol=2e-13, rtol=2e-13)
        self.assertEqual(balanced.row_ids, tuple(range(16)))
        self.assertAlmostEqual(am["squared_objective"], bm["squared_objective"], delta=1e-11)

    def test_zero_design_and_prior_preservation(self):
        h = np.zeros((5, 3))
        d = np.array([[1., -1., 0.]] * 5)
        prior = np.arange(9, dtype=float).reshape(3, 3)
        s = merge(leaf(h[:2], d[:2], [0, 1], "c"),
                  leaf(h[2:], d[2:], [2, 3, 4], "c"))
        got, meta = recover(s, prior)
        np.testing.assert_array_equal(got, prior)
        self.assertEqual(meta["rank"], 0)
        self.assertEqual(meta["remaining_dimensions"], 9)
        self.assertAlmostEqual(objective(s, got), 10., delta=1e-13)

    def test_short_leaves_and_readonly_outputs(self):
        h = np.array([[1., 2., 0., 0.], [0., 0., 1., -1.]])
        d = np.array([[1., -1.], [-2., 2.]])
        a = leaf(h[:1], d[:1], [8], "c")
        b = leaf(h[1:], d[1:], [2], "c")
        s = merge(a, b)
        self.assertEqual(s.r.shape, (2, 4))
        self.assertEqual(s.row_ids, (2, 8))
        got, _ = recover(s)
        np.testing.assert_allclose(h @ got.T, d, atol=1e-13)
        self.assertFalse(s.r.flags.writeable)
        self.assertFalse(s.rhs.flags.writeable)
        self.assertFalse(got.flags.writeable)

    def test_reject_duplicate_or_mismatched_summary(self):
        h = np.eye(2); d = np.array([[1., -1.], [-2., 2.]])
        a = leaf(h, d, [0, 1], "c")
        b = leaf(h, d, [2, 3], "different")
        bad = [
            (a, a), (a, b),
            (a, leaf(np.ones((2, 3)), d, [2, 3], "c")),
            (a, leaf(h, np.column_stack((d, np.zeros(2))), [2, 3], "c")),
            (a, Summary(a.r, a.rhs, -1., (2, 3), "c")),
            (a, Summary(a.r, a.rhs, float("nan"), (2, 3), "c")),
        ]
        for left, right in bad:
            with self.subTest(right=right.coordinate_id):
                with self.assertRaises(ValueError):
                    merge(left, right)

    def test_invalid_leaf_and_solver_arguments(self):
        h = np.eye(2); d = np.array([[1., -1.], [-2., 2.]])
        invalid = [
            (h, d+1., [0, 1], "c"),
            (h, d, [0, 0], "c"),
            (h, d, [False, 1], "c"),
            (h, d, [0, 2**63], "c"),
            (h, d, [0, 1], ""),
            (h.astype(complex), d, [0, 1], "c"),
            (h, np.full_like(d, np.inf), [0, 1], "c"),
            (np.zeros((0, 2)), np.zeros((0, 2)), [], "c"),
        ]
        for args in invalid:
            with self.assertRaises(ValueError):
                leaf(*args)
        s = leaf(h, d, [0, 1], "c")
        for cutoff in (True, -1., 1., np.nan, np.inf, 1j):
            with self.assertRaises(ValueError):
                recover(s, rcond=cutoff)
        with self.assertRaises(ValueError):
            recover(s, np.ones((3, 2)))

    def test_declared_singular_truncation(self):
        h = np.diag([1., 1e-4])
        w = np.array([[1., 3.], [-1., -3.]])
        s = leaf(h, h @ w.T, [0, 1], "c")
        got, meta = recover(s, rcond=.1)
        np.testing.assert_allclose(got[:, 0], w[:, 0], atol=1e-14)
        np.testing.assert_array_equal(got[:, 1], 0.)
        self.assertEqual(meta["rank"], 1)
        self.assertGreater(meta["squared_objective"], 0.)

    def test_qr_retains_mode_lost_by_formed_normal_equations(self):
        eps = 1e-9
        h = np.array([[1., 1.], [eps, -eps]])
        w = np.array([[1., -1.], [-1., 1.], [0., 0.]])
        d = h @ w.T
        s = merge(leaf(h[:1], d[:1], [0], "c"), leaf(h[1:], d[1:], [1], "c"))
        got, meta = recover(s)
        gram = h.T @ h
        gram_solution = np.linalg.lstsq(gram, h.T @ d, rcond=None)[0].T
        self.assertEqual(meta["rank"], 2)
        self.assertEqual(np.linalg.matrix_rank(gram), 1)
        np.testing.assert_allclose(got, w, atol=1e-6, rtol=1e-6)
        self.assertGreater(np.linalg.norm(gram_solution-w), 1.)

    def test_unrepresentable_condition_diagnostic_is_rejected(self):
        # The zero target has a finite exact solution, but retaining this
        # spectrum would return an infinite condition number in the receipt.
        h = np.diag([1., 1e-310])
        s = leaf(h, np.zeros((2, 2)), [0, 1], "c")
        with self.assertRaisesRegex(ValueError, "diagnostic scale"):
            recover(s, rcond=0.)

    def test_residual_accumulation_rejects_float64_overflow(self):
        # Each real leaf has a representable irreducible residual. Its sum
        # with another leaf or a trial field's error is not representable.
        h = np.array([[1.], [0.]])
        d = np.array([[0., 0.], [7e153, -7e153]])
        left = leaf(h, d, [0, 1], "c")
        right = leaf(h, d, [2, 3], "c")
        with self.assertRaisesRegex(ValueError, "summed squared residual"):
            merge(left, right)
        with self.assertRaisesRegex(ValueError, "summed squared residual"):
            objective(left, np.array([[7e153], [-7e153]]))


if __name__ == "__main__":
    unittest.main(verbosity=2)
