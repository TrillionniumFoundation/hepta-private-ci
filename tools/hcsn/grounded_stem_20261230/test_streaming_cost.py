"""Check KV append-only behavior, constant-state contracts and equal decisions."""
import unittest

import numpy as np

from . import streaming_cost as cost


class StreamingTests(unittest.TestCase):
    def test_cache_prefix(self):
        w = cost.weights()
        events = cost.panels.paired()
        model = cost.make("causal_kv", len(events), 16, w)
        expected = cost.original.forward(events, w["causal_kv"])
        model.keys.fill(np.nan)
        model.values.fill(np.nan)
        for i in range(16):
            k, v = model.keys[:, :i].copy(), model.values[:, :i].copy()
            out = model.step(events[:, i])
            self.assertEqual(model.position, i + 1)
            self.assertTrue(np.isfinite(out).all())
            self.assertTrue(np.isnan(model.keys[:, i + 1:]).all())
            self.assertTrue(np.isnan(model.values[:, i + 1:]).all())
            np.testing.assert_equal(k, model.keys[:, :i])
            np.testing.assert_equal(v, model.values[:, :i])
            np.testing.assert_allclose(out, expected[:, i], atol=2e-5, rtol=0)

    def test_constant_space_equivalence(self):
        w = cost.weights()
        rng = np.random.default_rng(229)
        events = rng.uniform(-1, 1, (3, 79, 32)).astype("<f4")
        events[:, :, 0] = 0
        events[0, [2, 37], 0] = 0.3
        events[1, [1, 30], 0] = -0.7
        full, _, _, storage = cost.trial("uniform_kv", events, w)
        folded, _, _, small = cost.trial("uniform_fold", events, w)
        np.testing.assert_allclose(full, folded, atol=2e-5, rtol=0)
        self.assertEqual(storage, 3 * 79 * 72 * 8)
        self.assertEqual(small, 3 * 2 * 8)
        with self.assertRaises(ValueError):
            cost.Causal(3, 79, "uniform_fold", w["causal_kv"])

    def test_long_match(self):
        x = cost.panels.prolonged()[:, :80]
        w = cost.weights()
        for name in cost.NAMES:
            y, elapsed, cpu, state_bytes = cost.trial(name, x, w)
            self.assertGreater(min(elapsed, cpu, state_bytes), 0)
            np.testing.assert_equal(cost.decisions(y), np.sign(np.cumsum(x[:, :, 0], axis=1)))


if __name__ == "__main__":
    unittest.main()
