import unittest

from ..direct_flight_credit.replay import Case
from .metrics import detail
from .route import (FIXED, GLOBAL, PARTITIONS, USERS, accumulate, adaptive,
                    assignment, path, synchronize)


def toy(slot, evidence=({}, {}), success=(0, 0)):
    return Case(None, slot, slot//6, evidence, list(success), list(success), [1, 2], [])


class Delay(unittest.TestCase):
    def test_partitions(self):
        self.assertEqual(len(PARTITIONS), 35)
        self.assertEqual(len(set(PARTITIONS)), 35)
        for combo in PARTITIONS:
            self.assertEqual(sorted(combo[0]+combo[1]), list(USERS))
            self.assertEqual(len(combo[0]), 4)
        self.assertEqual(adaptive([0]*8, [{}]*8, [0]*8), FIXED)
        group = adaptive([0]*8, [{1: 4}]+[{}]*7, [0]*7+[1 << 5])
        self.assertIn(7, group[0])

    def test_assignments(self):
        identity, _ = assignment(-1)
        self.assertTrue(all(order == USERS for day in identity for order in day))
        schedules, random = assignment(2)
        self.assertTrue(all(tuple(sorted(o)) == USERS for day in schedules for o in day))
        self.assertTrue(all(r in PARTITIONS for r in random))
        self.assertEqual(len(random), 12)

    def test_provisional(self):
        start, current = [0]*8, [0]*8
        current[1] = 2**3
        seen, dirty = [{} for _ in USERS], [set() for _ in USERS]
        accumulate(seen[1], dirty[1], {1: 1})
        accumulate(seen[1], dirty[1], {1: 1})
        full = synchronize(GLOBAL, start, start, current, seen, dirty, False)
        self.assertEqual(full, ([8]*8, 2, 14))
        self.assertEqual(synchronize(FIXED, start, start, current, seen, dirty, True), ([8]*4+[0]*4, 2, 6))
        with self.assertRaises(ValueError):
            accumulate(seen[1], dirty[1], {1: 8})

    def test_latency_matters(self):
        rows = [[[toy(20)]*8 for _ in range(48)] for _ in range(12)]
        rows[0][0][1] = toy(0, ({0: 8}, {1: 1}))
        rows[0][1][5] = toy(3, ({1: 9}, {}), (1, 0))
        plan = assignment(-1)
        one = path(rows, 0, 0, plan, "global", 1)
        delayed = path(rows, 0, 0, plan, "global", 2)
        local = path(rows, 0, 0, plan, "private")
        self.assertEqual([one["cheap"], delayed["cheap"], local["cheap"]], [1, 0, 0])
        self.assertEqual(path(rows, 0, 0, plan, "global", 1, True), one)
        self.assertEqual(detail(delayed, local, one, [True]*64)["lost_vs_global1"], 1)
        self.assertEqual(one["terminal"], 70)
        self.assertLess(delayed["wire"], one["wire"])

    def test_resets(self):
        start, seen, dirty = [7]*8, [{} for _ in USERS], [set() for _ in USERS]
        accumulate(seen[0], dirty[0], {0: 8})
        current = [0]+[7]*7
        self.assertEqual(synchronize(GLOBAL, start, start, current, seen, dirty, False),
                         ([0]*8, 0, 14))
