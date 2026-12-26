import json
import unittest
from fractions import Fraction as F
from pathlib import Path

import torch
from exact import closed, committed, terms
from trainer import World, compare_gradient


class TreeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        torch.set_num_threads(1)
        cls.world = World("cpu")

    def test_all_state_action_values(self):
        roots, table = self.world.solve()
        for z in range(16):
            best, offers = closed(z)
            expected = torch.tensor(
                [[[float(x) for x in row] for row in depth] for depth in offers],
                dtype=torch.float64,
            )
            torch.testing.assert_close(expected, table[:, z], atol=6e-16, rtol=0)
            self.assertAlmostEqual(float(best), float(roots[z]), places=14)

    def test_strict_gain(self):
        full, _ = closed(0)
        _, open_loop, n = committed(0)
        self.assertEqual(n, 585)
        self.assertGreater(full, open_loop)

    def test_noncommuting_mean(self):
        _, p, price, alpha = terms(0, 0, 1)
        low, high = F(1, 4), F(3, 4)

        def flow(x):
            return x - price - alpha * x * x

        discrepancy = flow((1 - p) * low + p * high) - (
            (1 - p) * flow(low) + p * flow(high)
        )
        self.assertEqual(discrepancy, p * (1 - p) * alpha * (high - low) ** 2)
        self.assertGreater(discrepancy, 0)

    def test_gradient(self):
        check = compare_gradient(self.world)
        self.assertLess(check["manual_max_abs"], 1e-12)

    def test_stored_artifacts(self):
        root = Path(__file__).parent
        exact = json.loads((root / "tree_exact_v1.json").read_bytes())
        learned = json.loads((root / "train_cpu_v1.json").read_bytes())
        self.assertTrue(
            all(
                abs(v - float(F(x["optimal"]))) < 1e-14
                for v, x in zip(learned["dp"], exact["contexts"], strict=True)
            )
        )
        for row in learned["fits"]:
            self.assertAlmostEqual(
                row["hard"] + row["hard_gap"], learned["mean"], places=13
            )


if __name__ == "__main__":
    unittest.main()
