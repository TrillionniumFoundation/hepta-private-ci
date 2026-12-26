from itertools import product
import unittest

import numpy as np

from union_stats import BITS, FULL, INF, SupportIndex, equal, growth, recheck, supports


def small():
    return {b: {("AA", "BB", m, "c", 1): (m, INF, 510, INF, 210, m)
                for m in range(1, FULL+1) if m & b} for b in BITS}


class TestSupport(unittest.TestCase):
    def test_every_class_and_transition(self):
        shards = small()
        idx = SupportIndex.build(shards)
        totals, edges = recheck(idx, shards)
        self.assertEqual(len(edges), 32)
        self.assertEqual(sum(r["overdeleted"] > 0 for r in edges), 28)
        for i, j in product(range(16), repeat=2):
            self.assertTrue(equal(idx.move(totals[i], i, j), totals[j]))
            self.assertEqual(totals[j][0][0, 0], 16-2**(4-j.bit_count()))

    def test_clones_and_distinct_keys(self):
        same = {k: small()[1] for k in BITS}
        idx = SupportIndex.build(same)
        totals, edges = recheck(idx, same)
        self.assertTrue(all(equal(totals[1], totals[k]) for k in range(1, 16)))
        self.assertEqual(sum(x["new_tasks"] == 0 for x in edges), 28)
        self.assertEqual(len(idx.by_set), 1)
        disjoint = {b: {("a", "b", b, "c", 1): (40,)*6} for b in BITS}
        idx = SupportIndex.build(disjoint)
        self.assertEqual(idx.total(FULL)[0][0, 0], 4)

    def test_conflicting_observations_and_bad_input(self):
        s = small()
        s[1]["AA", "BB", 3, "c", 1] = (5,)*6
        with self.assertRaises(ValueError):
            supports(s)
        with self.assertRaises(ValueError):
            supports({1: {}})
        idx = SupportIndex.build(small())
        for bad in (True, -1, 0.0, 16):
            with self.assertRaises(ValueError):
                idx.total(bad)
        with self.assertRaises(ValueError):
            idx.move(idx.empty(), 1, 0)
        with self.assertRaises(ValueError):
            idx.move(tuple(x.astype(float) for x in idx.empty()), 0, 1)

    def test_growth(self):
        for k, key in [(1, "improve"), (0, "tie"), (-1, "harm")]:
            result = growth({j: {"net": k*j.bit_count()} for j in range(16)})
            self.assertEqual(result["edges"], {key: 32})
            self.assertEqual(result["regressing_orders"], 24 if k < 0 else 0)
