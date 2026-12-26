from math import factorial
import unittest

from .audit import contrast, summarize
from .bitset import EVERY, FULL, LOCAL, MEMBER, Paths, selected
from .verify import all_orders


class TestAudit(unittest.TestCase):
    def test_same_and_different(self):
        self.assertEqual(contrast(EVERY, {0: [(200, ("X",))]}), ([0, 0], 1))
        self.assertEqual(contrast(0, {1: []}), ([0, 0], 0))
        self.assertEqual(contrast(1, {0: [(200, ())], 1: [(200, ())]}), ([1, 1], 0))
        with self.assertRaises(ValueError):
            contrast(0, {1: [], 0: []})
        with self.assertRaises(ValueError):
            contrast(1, {0: []})

    def test_eight_members(self):
        for i, mask in enumerate(MEMBER):
            self.assertEqual(mask.bit_count(), 128)
            self.assertTrue(mask & (1 << FULL))
            self.assertFalse(mask & (1 << LOCAL))
            self.assertEqual([s for s in range(256) if mask & (1 << s)],
                             [s for s in range(256) if s & (1 << i)])

    def test_observed_masks(self):
        paths = Paths(bytes(48))
        self.assertEqual(paths.freeze([0]*8), [0]*8)
        paths.finish_round([(2, EVERY, {0: 5})], False)
        second = paths.freeze([0]*8)
        self.assertEqual(selected(second[2], LOCAL), 0)
        self.assertEqual(selected(second[1], LOCAL), 1)
        self.assertEqual(paths.uplink[4], 2)
        self.assertEqual(paths.uplink[3], 0)
        self.assertEqual(paths.downlink[4], 14)
        self.assertEqual(paths.table(4)[0], 5)
        self.assertEqual(paths.table(3)[0], 0)
        paths.finish_round([(2, EVERY, {0: 5})], True)
        self.assertEqual(paths.uplink[4], 2)
        self.assertEqual(paths.downlink[4], 14)
        paths.start_day()
        paths.finish_round([(1, EVERY, {0: 8})], False)
        self.assertEqual(paths.table(FULL)[0], 0)
        self.assertEqual(paths.table(4)[0], 5)

    def test_cost(self):
        alternatives = {k: dict(calls=n) for k, n in (("all", 8), ("frozen", 2), ("private", 3))}
        result = summarize(dict(calls=4608), alternatives, [2]*255+[5, 4], [0]*255+[1000, 0])
        self.assertEqual(result["private"]["all"]["1"]["net_10000"], 1000)
        self.assertEqual(result["private"]["pair"]["1"]["net_10000"], 6000)

    def test_credit_offset(self):
        scores = [44+int(x & 1) for x in range(256)]
        self.assertEqual(all_orders(scores), [factorial(8)]+[0]*7)
