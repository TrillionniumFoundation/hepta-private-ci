import unittest
from unittest.mock import patch

import assessment as ev
import numpy as np
import recursive_value as rv
from policy_tree import Tree
from test_generator import fixture

import score_readout as score


class Comparison(unittest.TestCase):
    def test_same_reference(self):
        _, _, law = fixture(32)
        r = np.random.default_rng(742)
        v = [r.random((len(law.b), 5, 4)) for _ in range(3)]
        plan = (Tree(0),) * 4
        tables = {
            k: [(x, plan) for x in v]
            for k in ("head-E", "head-S", "full-E", "full-S", "parent")
        }
        with patch.object(ev, "DRAWS", 32):
            details, tests = score.resample(law, tables)
            for pair in tests.values():
                self.assertEqual(pair["paired_interval"], [0, 0])
            self.assertAlmostEqual(
                details["head-E"]["mean"]["J"],
                np.mean([rv.trace(law, ev.utility(x), plan)[0]["J"] for x in v]),
            )
            tables["head-E"] = [(x * 0.7, plan) for x in v]
            _, tests = score.resample(law, tables)
            self.assertLess(tests["E-W"]["paired_interval"][-1], 0)
            self.assertEqual(tests["E-W"], tests["E-S"])
            tables["head-E"] = tables["head-E"][:2]
            with self.assertRaises(ValueError):
                score.resample(law, tables)


if __name__ == "__main__":
    unittest.main()
