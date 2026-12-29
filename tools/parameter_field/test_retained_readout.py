import unittest
import numpy as np
from .observable_readout import ObservationMismatchError, solve_observable_readout
from .retained_readout import retained_readout


def lp(y):
    return y - np.logaddexp.reduce(y, axis=1, keepdims=True)


class RetainedTests(unittest.TestCase):
    def setUp(self):
        self.x = np.array([[1., 1., 0.], [0., 1., 1.]])
        self.w = np.arange(12, dtype=float).reshape(4, 3) / 11
        self.new = lp(np.arange(8).reshape(2, 4) / 5)
        self.a = np.array([[1., 0., 0.]])

    def test_repeated(self):
        a = np.tile(self.a, (71, 1))
        r = retained_readout(a, self.x, self.new, prior=self.w)
        np.testing.assert_allclose(a @ r.field.T, a @ self.w.T, atol=1e-12)
        self.assertEqual(r.diagnostics["retained_rank"], 1)
        self.assertEqual(r.diagnostics["projected_rank"], 2)
        self.assertFalse(r.diagnostics["population_quality_evaluated"])

    def test_empty_span(self):
        r = retained_readout(self.a * 0, self.x, self.new, prior=self.w)
        b = solve_observable_readout(self.x, self.new, prior=self.w)
        np.testing.assert_allclose(r.field, b.field, atol=1e-12)

    def test_saturated(self):
        r = retained_readout(np.eye(3), self.x, lp(self.x @ self.w.T), prior=self.w)
        np.testing.assert_array_equal(r.field, self.w)
        self.assertEqual(r.diagnostics["projected_rank"], 0)

    def test_conflict(self):
        prior = self.w.copy()
        with self.assertRaises(ObservationMismatchError):
            retained_readout(self.x, self.x, self.new, prior=self.w)
        np.testing.assert_array_equal(prior, self.w)

    def test_gauge(self):
        row = np.array([1., 2., 3.])
        r = retained_readout(self.a, self.x, self.new, prior=self.w)
        s = retained_readout(self.a, self.x, self.new, prior=self.w + row)
        np.testing.assert_allclose(r.field + row, s.field, atol=1e-12)

    def test_full_output_required(self):
        with self.assertRaises(ValueError):
            retained_readout(self.a, self.x, self.new[:, :2], prior=self.w)
        with self.assertRaises(ValueError):
            retained_readout(self.a, self.x, self.new + 1., prior=self.w)

    def test_fixed_rank_history(self):
        rng = np.random.default_rng(73)
        for d, r, extra in [(12, 4, 2), (9, 5, 4), (8, 7, 1)]:
            w = rng.normal(size=(9, d))
            a = rng.normal(size=(r, d))
            x = rng.normal(size=(extra, d))
            p = lp(rng.normal(size=(extra, 9)))
            z = retained_readout(a, x, p, prior=w)
            y = lp(a @ w.T)
            b = solve_observable_readout(np.vstack([a, x]), np.vstack([y, p]), prior=w)
            np.testing.assert_allclose(b.field, z.field, atol=1e-10, rtol=0)
