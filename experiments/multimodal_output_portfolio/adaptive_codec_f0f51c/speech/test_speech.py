"""Public, deterministic checks with synthetic byte and waveform arrays."""

import unittest

import numpy as np
import torch
from control import Planner, backward, payoffs, posterior_gain
from information import data, optimum, values
from media import crossfit, evaluate_panel, observe, train_expert


def sample():
    random = np.random.default_rng(45036)
    return {
        "actor": np.repeat(np.arange(4), 6),
        "script": np.tile([0, 1], 12),
        "wav": random.integers(-500, 500, (24, 28, 800), dtype=np.int16),
        "frames": random.integers(0, 256, (24, 28, 32, 32, 3), dtype=np.uint8),
    }


class CausalTests(unittest.TestCase):
    def test_explicit_reveal(self):
        table = sample()
        expert = train_expert(table, 0)
        original = expert.predict(observe(table, 0, False))
        table["script"] = 1 - table["script"]
        alternate = expert.predict(observe(table, 0, False))
        np.testing.assert_array_equal(original.prob, alternate.prob)
        np.testing.assert_array_equal(
            expert.predict(observe(table, 0, True)).script, table["script"]
        )

    def test_unpaid_and_future_mutation(self):
        table = sample()
        experts = [train_expert(table, i) for i in range(4)]
        for mask in range(4):
            before = experts[mask].predict(observe(table, mask, False))
            changed = {k: v.copy() for k, v in table.items()}
            changed["wav"][:, 16 if mask & 1 else 12 :] = 1
            changed["frames"][:, 16 if mask & 2 else 12 :] = 3
            after = experts[mask].predict(observe(changed, mask, False))
            for key in ("script", "audio", "image", "video", "design"):
                np.testing.assert_array_equal(getattr(before, key), getattr(after, key))

    def test_crossfit_isolation(self):
        table = sample()
        x, q = crossfit(table, 2)
        table["wav"][:12, 16:20] = 0
        changed, target = crossfit(table, 2)
        np.testing.assert_array_equal(x[:12], changed[:12])
        self.assertFalse(np.array_equal(q[:12], target[:12]))
        experts = [train_expert(table, i) for i in range(4)]
        full, quality = evaluate_panel(experts, table)
        self.assertEqual(full.shape, (48, 4, 259))
        self.assertTrue(np.isfinite(quality).all())

    def test_controller_filtration_and_no_leakage(self):
        x, s = data(8, 17, "cpu")
        for variant in ("qvi", "direct", "fixed", "open"):
            m = Planner(variant, 17)
            root, child = m.logits(x)
            y = x.clone()
            y[:, 3] = float("nan")
            torch.testing.assert_close(m(x), m(y), rtol=0, atol=0)
            y[:, 1] = y[:, 1] + 0.6
            after, later = m.logits(y)
            torch.testing.assert_close(after, root, rtol=0, atol=0)
            torch.testing.assert_close(later[:, 1], child[:, 1], rtol=0, atol=0)
            self.assertGreaterEqual(
                optimum()["adaptive"] + 1e-12, values(root, child, s).item()
            )

    def test_price_timing(self):
        q = torch.ones(2, 4, 4, dtype=torch.float64)
        r = payoffs(q)
        self.assertTrue(torch.equal(r[:, 3], r[:, 4]))
        y = backward(q)
        self.assertGreater(float(y[0, 3]), float(y[0, 4]))
        torch.testing.assert_close(posterior_gain(q, 0), r - r[:, :1])
        self.assertGreater(optimum()["strict_value"], 0)
        with self.assertRaises(ValueError):
            posterior_gain(q, -1)


if __name__ == "__main__":
    unittest.main()
