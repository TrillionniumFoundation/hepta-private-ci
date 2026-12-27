import json
from itertools import product
from pathlib import Path
import unittest

from mp1_budget import DEN, MOM, PROB, SENSORS, bind_policy, max_depth, rollout_mask, rows, verify


class PortfolioTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.cases = json.loads(Path(__file__).with_name("policies.json").read_text())

    def test_all_masks(self):
        legal = 0
        for p in product((False, True), repeat=4):
            if sum(p) < 2:
                with self.assertRaises(ValueError):
                    rollout_mask(p)
            else:
                t, a, i, v = p
                self.assertEqual(rollout_mask(p), t + 2*i + 4*a + 8*v)
                legal += 1
        self.assertEqual(legal, 11)

    def test_max_depth(self):
        self.assertEqual([max_depth(k) for k in (0, 1, 8704, 8705, 17408)],
                         [2, 1, 1, 0, 0])
        for fee in (-1, 17409, None, True):
            with self.assertRaises(ValueError):
                max_depth(fee)

    def test_frozen_tables(self):
        self.assertEqual(len(self.cases), 8)
        expected = {(s, d, f) for s in SENSORS for d in range(3)
                    for f in (False, True) if d == 2 or not f}
        self.assertEqual({(tuple(c["sensor"]), c["depth"], c["feedback"])
                          for c in self.cases}, expected)
        for case in self.cases:
            summary = verify(case)
            for k, v in summary.items():
                self.assertAlmostEqual(v, case["metrics"][k], places=13)
            self.assertLess(summary["moment_gap"], 1e-6)
            self.assertLessEqual(summary["mmd2"], .03)
        for sensor in SENSORS:
            group = {(c["depth"], c["feedback"]): c["metrics"] for c in self.cases
                     if tuple(c["sensor"]) == sensor}
            self.assertLess(group[2, True]["ce_upper"], group[2, False]["ce_lower"])
            self.assertLess(group[2, False]["ce_upper"], group[1, False]["ce_lower"])

    def test_budget_bound_dispatch(self):
        for fee in (0, 1, 8705):
            pick = bind_policy(self.cases, SENSORS[0], fee)
            for ticket in range(DEN):
                out, visits = pick(ticket, lambda j: j % 2 == 0)
                self.assertLessEqual(3584 + 8704*len(visits) + 330240 + fee, 351232)
                self.assertIn(out, range(16))
            with self.assertRaises(ValueError):
                pick(DEN, lambda j: False)

    def test_direct_integer_world_sum(self):
        # Directly multiply all world weights and penalties, including cost.
        # This recomputes the objective independently of the offline aggregation.
        for sensor in SENSORS:
            table = rows(sensor)
            for key in ((1, 0, 0, 0), (2, 2, 0, 0), (3, 2, 8, 4), (1, 4, 0, 2)):
                draft, first, lo, hi = key
                moment, error, diff = 0, 0, [0]*16
                for prior, freq, weights in ((55, (82, 16, 76, 18), (12, 8, 12, 8)),
                                             (45, (20, 84, 22, 73), (8, 12, 8, 12))):
                    for truth, obs in product(range(16), repeat=2):
                        m = first | (hi if obs & first else lo)
                        y = (draft & ~m) | (obs & m)
                        p = prior
                        errors = []
                        units = 0
                        for j, cost in enumerate((1, 2, 1, 2)):
                            bit = 1 << j
                            p *= freq[j] if truth & bit else 100-freq[j]
                            p *= sensor[j] if (truth & bit) == (obs & bit) else 100-sensor[j]
                            errors.append((y & bit) != (truth & bit))
                            units += cost*(m & bit != 0) + weights[j]*errors[-1]
                        units += 18*any(errors)
                        units += 6*((errors[0] != errors[2]) + (errors[1] != errors[3]))
                        moment += p * 103**units * 100**(90-units)
                        error += p*(truth != y)
                        diff[y] += p
                        diff[truth] -= p
                self.assertEqual(table[key], (moment, diff, error))
                self.assertGreater(moment, MOM)
                self.assertLess(error, PROB)


if __name__ == "__main__":
    unittest.main()
