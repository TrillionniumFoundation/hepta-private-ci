import unittest

import numpy as np

if __package__:
    from . import edit_benchmark as edit
else:
    import edit_benchmark as edit


class TestEdits(unittest.TestCase):
    def setUp(self):
        rng = np.random.default_rng(912)
        self.prior = rng.normal(size=(4, 3))
        self.x = rng.normal(size=(30, 4))
        self.labels = rng.integers(0, 3, len(self.x))
        self.batches = list(zip(np.split(self.x, 3), np.split(self.labels, 3)))

    def test_projection_kkt_with_ties(self):
        scores = np.array([[1., 1., 1.], [1., -2., 2.], [-9., 3., 7.]])
        labels = np.array([0, 2, 0])
        r = edit.margin_residual(scores, labels)
        np.testing.assert_allclose(r.sum(axis=1), 0, atol=1e-14)
        np.testing.assert_allclose(r[1], 0)
        for i, y in enumerate(labels):
            s = scores[i] + r[i]
            for j in range(3):
                if j != y:
                    self.assertLessEqual(r[i, j], 0)
                    self.assertGreaterEqual(s[y] - s[j], 1-1e-14)
                    self.assertAlmostEqual(r[i, j]*(s[y] - s[j] - 1), 0)

    def test_distributed_prior_counted_once(self):
        for arm in ("margin", "ce_bound", "onehot"):
            forward = edit.stream(arm, self.prior, self.batches)[-1][0]
            reverse = edit.stream(arm, self.prior, self.batches[::-1])[-1][0]
            batch = edit.stream(arm, self.prior, [(self.x, self.labels)])[-1][0]
            np.testing.assert_allclose(forward, reverse, atol=1e-13)
            np.testing.assert_allclose(forward, batch, atol=1e-13)

    def test_shared_optimum(self):
        r = edit.margin_residual(self.x @ self.prior, self.labels)
        x = np.vstack((self.x, np.eye(4)))
        y = np.vstack((r, np.zeros_like(self.prior)))
        optimum = np.linalg.lstsq(x, y, rcond=None)[0]
        for arm in ("margin", "margin_agd", "margin_cg", "margin_adam"):
            d, _, bound = edit.stream(arm, self.prior, self.batches)[-1]
            self.assertLessEqual(bound, edit.TOL)
            gap = .5 * np.sum((x @ (d-optimum))**2)
            self.assertLessEqual(gap, bound+1e-13)

    def test_ce_vjp_and_global_majorization(self):
        x, y, w = self.x, self.labels, self.prior
        a, b = edit.shard(x, y, w, "ce_bound")
        direction = np.sin(w)
        f0 = edit.ce_sum(x, y, w, 0*w)
        eps = 1e-5
        plus = edit.ce_sum(x, y, w, eps*direction)
        minus = edit.ce_sum(x, y, w, -eps*direction)
        self.assertAlmostEqual((plus-minus)/(2*eps), -np.sum(b*direction), places=7)
        for scale in (-100, -1, .01, 1, 10):
            d = scale*direction
            upper = f0 + np.sum((.5*((a + np.eye(4)) @ d) - b)*d)
            self.assertLessEqual(edit.ce_sum(x, y, w, d), upper + 1e-10)

    def test_guard_checks_each_seen_shard(self):
        w = self.prior
        trace = edit.stream("ce_guard", w, self.batches)
        self.assertGreater(np.linalg.norm(trace[-1][0]), 1e-6)
        for t, (d, _, _) in enumerate(trace):
            for x, y in self.batches[:t+1]:
                after = edit.ce_sum(x, y, w, d) - .5*t/(t+1)*np.sum(d*d)
                self.assertLessEqual(after, edit.ce_sum(x, y, w, 0*w) + 1e-10)

    def test_conflict_demands_abstention(self):
        prior = np.zeros((1, 2))
        rows = [(np.ones((1, 1)), np.array([i])) for i in (0, 1)]
        guarded = edit.stream("ce_guard", prior, rows)
        np.testing.assert_array_equal(guarded[-1][0], prior)
        self.assertEqual(edit.race("direct", prior, rows)["steps"], [1, None])

    def test_reject_unpinned_archive(self):
        with self.assertRaisesRegex(ValueError, "identity"):
            edit.load_archive(b"unrelated")


if __name__ == "__main__":
    unittest.main()
