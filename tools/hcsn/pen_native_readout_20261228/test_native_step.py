"""Deterministic synthetic examples. No file access or runtime dispatch."""
import struct
import unittest

import numpy as np

if __package__:
    from . import native_step as ns
else:
    import native_step as ns


class NativeStepTests(unittest.TestCase):
    def setUp(self):
        self.rng = np.random.default_rng(7)
        self.h = self.rng.normal(size=(24, 48))
        self.x = np.column_stack((self.h, np.ones(24)))
        self.w = self.rng.normal(0, 0.05, (49, 10))
        self.parent = ns.emit_head(self.w)
        self.y = np.arange(len(self.x)) % 10
        self.z = self.x @ ns.read_head(self.parent)
        self.shards = [ns.contribute(i, self.h[idx], self.z[idx], self.y[idx])
                       for i, idx in enumerate(np.array_split(np.arange(24), 3))]

    def score(self, payload):
        return ns.residual(self.x @ ns.read_head(payload), self.y)[0]

    def test_explicit_little_endian_row_order(self):
        values = np.arange(490, dtype=float).reshape(49, 10)
        raw = ns.emit_head(values)
        self.assertEqual(len(raw), 1960)
        expected = [10 * i + j for j in range(10) for i in range(48)] + list(range(480, 490))
        self.assertEqual(raw, struct.pack("<490f", *expected))
        np.testing.assert_array_equal(ns.read_head(raw), values)

    def test_stable_shift(self):
        a, b = ns.residual(self.z, self.y)
        c, d = ns.residual(self.z + 1000, self.y)
        self.assertAlmostEqual(a, c, places=10)
        np.testing.assert_allclose(b, d, atol=1e-12)

    def test_sum_matches_direct_moments(self):
        gram, grad = ns.total(self.shards, [8, 8, 8])
        direct = ns.contribute(0, self.h, self.z, self.y)
        np.testing.assert_allclose(gram, direct.gram, atol=1e-12)
        np.testing.assert_allclose(grad, direct.gradient, atol=1e-12)
        np.testing.assert_allclose(grad.sum(axis=1), 0, atol=1e-12)

    def test_stationary_quadratic(self):
        gram, grad = ns.total(self.shards, [8] * 3)
        d = ns.direction(gram, grad)
        np.testing.assert_allclose(d + 0.5 * gram @ d + grad, 0, atol=1e-12)

    def test_directional_gradient(self):
        step = self.rng.normal(size=(49, 10))
        _, grad = ns.total(self.shards, [8] * 3)
        difference = self.x @ step
        eps = 1e-6
        left = ns.residual(self.z - eps * difference, self.y)[0]
        right = ns.residual(self.z + eps * difference, self.y)[0]
        self.assertAlmostEqual((right - left) / (2 * eps), np.sum(step * grad), places=6)

    def test_upper_model(self):
        gram, grad = ns.total(self.shards, [8] * 3)
        for f in [0.001, 0.5, 1.0, 4.0]:
            d = self.rng.normal(size=(49, 10)) * f
            change = ns.residual(self.z + self.x @ d, self.y)[0] - self.score(self.parent)
            cap = np.sum(grad * d) + 0.25 * np.sum(d * (gram @ d))
            self.assertLessEqual(change, cap + 1e-12)

    def test_shuffled_shards(self):
        direct = ns.fit_trial(self.parent, self.shards, [8] * 3, self.score)
        other = ns.fit_trial(self.parent, reversed(self.shards), [8] * 3, self.score)
        self.assertEqual(direct, other)
        self.assertTrue(direct.accepted_on_fit)
        self.assertGreater(direct.improvement, 0)

    def test_dependent_features(self):
        packet = ns.contribute(0, np.ones_like(self.h), self.z, self.y)
        step = ns.direction(packet.gram, packet.gradient)
        self.assertTrue(np.isfinite(step).all())

    def test_hold_on_omission(self):
        for j in range(3):
            subset = self.shards[:j] + self.shards[j+1:]
            v = ns.fit_trial(self.parent, subset, [8] * 3, self.fail)
            self.assertEqual(v, ns.Trial(self.parent, 0, False, 0))

    def test_no_gain_returns_parent(self):
        v = ns.fit_trial(self.parent, self.shards, [8] * 3, lambda _: 4)
        self.assertEqual(v, ns.Trial(self.parent, 9, False, 0))

    def test_reduced_step(self):
        scores = iter([500, 600, 5])
        v = ns.fit_trial(self.parent, self.shards, [8] * 3, lambda _: next(scores))
        self.assertEqual(v.attempts, 2)
        self.assertTrue(v.accepted_on_fit)

    def test_rounded_zero_stops(self):
        z = ns.Moment(0, 8, np.eye(49), np.zeros((49, 10)))
        v = ns.fit_trial(self.parent, [z], [8], self.score)
        self.assertEqual(v, ns.Trial(self.parent, 0, False, 0))

    def test_record_alignment(self):
        with self.assertRaises(ValueError):
            ns.total(self.shards[:2] * 2, [8] * 3)
        with self.assertRaises(ValueError):
            ns.total(self.shards, [9] * 3)
        with self.assertRaises(ValueError):
            ns.contribute(0, self.h, self.z, self.y[:-1])

    def test_input_contract(self):
        with self.assertRaises(ValueError):
            ns.read_head(self.parent[:-4])
        with self.assertRaises(ValueError):
            ns.emit_head(self.w * np.nan)
        with self.assertRaises(ValueError):
            ns.fit_trial(self.parent, self.shards, [8] * 3, lambda _: float("nan"))


if __name__ == "__main__":
    unittest.main()
