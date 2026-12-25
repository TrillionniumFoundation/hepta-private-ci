"""Independent verification of interaction weights and observable intervention effects."""
from itertools import permutations
import json
from math import factorial
import unittest

import numpy as np

from circuit import HERE
from factorial import ACT, ALL, LEARN, ROLES, decompose, outcome, split
from factorial_io import signed_neighbors, sorted_top
from paid import neighbors


class FactorialChecks(unittest.TestCase):
    def test_nested_counterfactuals(self):
        report = json.loads((HERE/"factorial_scores.json").read_bytes())
        for item in report["panels"].values():
            vals = item["scores"]
            for fixed, field in ((0, "all_roles"), (ACT, "lazy_fixed")):
                terms = item[field]
                inc = {k: 0 for j, k in enumerate(ROLES) if not ((1<<j) & fixed)}
                for order in permutations(inc):
                    s = fixed
                    for k in order:
                        after = s | (1<<ROLES.index(k))
                        inc[k] += vals[after]-vals[s]
                        s = after
                for k, v in inc.items():
                    self.assertEqual(v*terms["denominator"], factorial(len(inc))*terms["allocation"][k])

    def test_pair_direction(self):
        vals = [11*int(s & ACT != 0)-6*int(s & LEARN != 0 and s & ACT != 0)
                for s in range(128)]
        result = decompose(vals)
        self.assertEqual(result["pairs"]["ACT.LEARN"], -6*result["pair_denominator"])
        self.assertEqual(result["allocation"]["LEARN"], -3*result["denominator"])
        single = decompose(vals, ACT)
        self.assertEqual(single["allocation"]["LEARN"], -6*single["denominator"])

    def test_time_independence(self):
        x = np.arange(200.).reshape(50, 4)
        y = np.arange(50) % 3
        idx = np.random.default_rng(758450).permutation(50)
        first = split(x, y, 0, 0, False)
        x[idx[40:]] = 1e6
        y[idx[40:]] = 2
        second = split(x, y, 0, 0, False)
        for a, b in zip(first, second, strict=True):
            np.testing.assert_array_equal(a, b)

    def test_uint8_distance(self):
        q = np.array([[0, 255], [255, 1]], dtype=np.uint8)
        bank = np.array([[1, 254], [2, 253], [255, 0], [0, 255], [4, 5], [1, 1],
                         [32, 28], [255, 1], [255, 1]], dtype=np.uint8)
        for m in range(2):
            indices, distances = neighbors(q, bank, m)
            ordered, radii = signed_neighbors(q, bank, m)
            np.testing.assert_array_equal(sorted_top(q, bank, m), indices)
            np.testing.assert_array_equal(ordered, indices)
            np.testing.assert_array_equal(radii, distances)

    def test_delivery_cost_only(self):
        rows = np.zeros((32, 5), dtype=np.int64)
        rows[7] = 3, 1, 0, 1, 1
        rows[11] = 5, 0, 1, 3, 2
        out = outcome(rows, [1<<7]*128, 4)
        self.assertEqual(out[ALL].tolist(), [5, 3, 77, 12])
        self.assertEqual(out[ALL ^ ACT].tolist(), [5, 8, 72, 32])


if __name__ == "__main__":
    unittest.main()
