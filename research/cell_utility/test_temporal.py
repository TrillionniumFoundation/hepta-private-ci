import os
from pathlib import Path
import subprocess
import unittest

import numpy as np

import temporal as t


def packet(*episodes):
    return {"encoder": "a" * 64,
            "episodes": [{"scope": t.root(["test", i]), "features": x} for i, x in enumerate(episodes)]}


class ReferenceTests(unittest.TestCase):
    def test_integer_half_even(self):
        a = np.arange(0, 40, dtype=np.int64)
        np.testing.assert_array_equal(t.half(a), np.rint(a / 2))

    def test_group_scoring_counts_ties_as_wrong(self):
        groups = np.repeat(np.arange(8), 2)
        x = np.ones((len(groups), 2))
        y = np.tile(np.eye(2), (8, 1))
        accuracy, ties = t.evaluate(x, y, groups, False)
        self.assertEqual(ties, len(x))
        np.testing.assert_array_equal(accuracy, np.zeros(8))


class NativeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        if "TEMPORAL_BIN" not in os.environ:
            raise unittest.SkipTest("set TEMPORAL_BIN to the compiled temporal.rs driver")
        cls.binary = Path(os.environ["TEMPORAL_BIN"]).resolve()

    def test_episode_reset_and_causality(self):
        a = [1] + [0] * 63
        b = [0] * 64
        prefix = t.native(self.binary, packet([a, b]))
        full = t.native(self.binary, packet([a, b, a], [b, b]))
        self.assertEqual(prefix["trace"]["activations"], full["trace"]["activations"][:2])
        self.assertEqual(full["trace"]["activations"][1][0], t.Q // 4)
        self.assertEqual(full["memoryless"]["activations"][1][0], 0)
        self.assertEqual(full["trace"]["activations"][3], b)

    def test_dense_ties_top_k_and_eligibility_projection(self):
        values, audit = t.features(self.binary, packet([[1] * 64] * 3))
        self.assertEqual(audit["trace"]["eligibility_projections"], 2)
        self.assertEqual(audit["memoryless"]["eligibility_projections"], 0)
        np.testing.assert_array_equal(values["trace"][-1], [0.875] * 12 + [0.0] * 52)

    def test_long_path_matches_integer_recurrence(self):
        x = np.random.default_rng(17).integers(2, size=(120, 64)).tolist()
        features, _ = t.features(self.binary, packet(x))
        self.assertTrue(np.any(features["trace"] != features["memoryless"]))

    def test_reject_duplicate_scope_invalid_width_and_nonbinary(self):
        p = packet([[0] * 64])
        p["episodes"] *= 2
        for malformed in (p, packet([[1] * 65]), packet([[2] * 64]), packet([])):
            with self.assertRaises(subprocess.CalledProcessError):
                t.native(self.binary, malformed)


if __name__ == "__main__":
    unittest.main()
