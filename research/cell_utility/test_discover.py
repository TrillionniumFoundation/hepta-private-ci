from dataclasses import replace
import json
import unittest

import numpy as np

import discover
from prefix import Step


def xor_rows():
    result = []
    for task in range(15):
        for j in range(8):
            x = [0] * 64
            x[3], x[19] = j % 2, (j // 2) % 2
            result.append(Step(str(task), f"{task}/{j}", "gpt", True, tuple(x), x[3] ^ x[19], False))
    return result


class DiscoveryTests(unittest.TestCase):
    def test_group_folds_keep_all_steps_and_teachers_together(self):
        groups = np.array(["c", "b", "a", "c", "d", "b", "c", "a"])
        seen = np.zeros(len(groups))
        for train, valid in discover.folds(groups, 3):
            self.assertFalse(set(groups[train]) & set(groups[valid]))
            seen += valid
        np.testing.assert_array_equal(seen, np.ones(len(groups)))

    def test_unprogrammed_split_recovers_xor(self):
        rows = xor_rows()
        model = json.loads(json.dumps(discover.freeze("retail", rows)))
        self.assertEqual(len(model["weights"]), 2)
        self.assertIn(model["gates"][0][1], (3, 19))
        np.testing.assert_array_equal(discover.predict(model, [s.x for s in rows]), [s.y for s in rows])
        self.assertEqual(discover.predict(model, rows[1].x), 1)

    def test_fee_prunes_small_gain(self):
        means = np.array([0.55, 0.552, 0.56, 0.561])
        self.assertEqual(discover.choose(means, 0), 3)
        self.assertEqual(discover.choose(means, 0.02), 0)

    def test_no_gain_uses_one_head(self):
        rows = [replace(s, y=1) for s in xor_rows()]
        self.assertEqual(discover.freeze("airline", rows)["gates"], [])

    def test_duplicate_failed_and_ineligible_teacher_rejected(self):
        rows = xor_rows()
        invalid = [rows[1], replace(rows[0], success=False), replace(rows[0], teacher="unknown")]
        for item in invalid:
            with self.assertRaises(ValueError):
                discover.freeze("airline", [item] + rows[1:])

    def test_ties_abstain_and_malformed_inputs_rejected(self):
        tied = {"gates": [], "weights": [[[0] * 65, [0] * 65]]}
        self.assertEqual(discover.predict(tied, [0] * 64), -1)
        for x in ([1] * 65, [0] * 63, [2] * 64, [float("nan")] * 64):
            with self.assertRaises(ValueError):
                discover.predict(tied, x)


if __name__ == "__main__":
    unittest.main()
