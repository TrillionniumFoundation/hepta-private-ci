import unittest

from ..direct_flight_shared.test_shared import Toy, batches
from ..direct_flight_shared.rollout import calendar as old
from .attribution import explain
from .rollout import calendar, deploy


def spaced(revisit=False):
    tasks = batches()
    for t in range(1, 48):
        if t != 4 or not revisit:
            tasks[t] = [(q, 4, j) for q, _, j in tasks[t]]
    return tasks


class Factor(unittest.TestCase):
    def test_lifetimes(self):
        src, data = Toy(), batches()
        for reverse in (False, True):
            rows = {k: deploy(src, data, 0, 1, k, reverse, None, None)
                    for k in ("00", "01", "10", "11", "day")}
            self.assertEqual(rows["10"].choice[8:32], bytes(24))
            # A subsequent ordinary direct result re-publishes the same mask.
            self.assertEqual(rows["10"].choice[32:40], bytes(8))
            separated = {k: deploy(src, spaced(True), 0, 1, k, reverse, None, None)
                         for k in ("10", "day", "11")}
            self.assertEqual(separated["10"].choice[32:40], bytes([1])*8)
            self.assertEqual(separated["day"].choice[32:40], bytes(8))
            self.assertEqual(separated["11"].choice[32:40], bytes(8))
            self.assertEqual(rows["01"].choice[:32], bytes([1])*32)
            self.assertEqual(rows["01"].choice[32:40], bytes(8))
            self.assertEqual(rows["day"].choice, rows["11"].choice)
            self.assertEqual(rows["11"].end, rows["day"].end)
            self.assertEqual(rows["01"].end, rows["11"].end)
            self.assertNotEqual(rows["00"].end, rows["11"].end)

    def test_anchors(self):
        src, stream = Toy(), [spaced()]*12
        prior = old(src, stream, True)[0]
        panel, _, history, facts = calendar(src, stream, False)
        self.assertEqual(panel["00"], prior["joint"])
        self.assertEqual(panel["11"], prior["joint_merge"])
        result = explain(src.initial, history, facts)
        self.assertTrue(result["arm_change"])
        self.assertEqual(result["origin"], "unresolved")

    def test_origins(self):
        before = (1, 4, 2, 1)
        history = {"11": [before+(7, 0, False, True, True)],
                   "day": [before+(1, 1, True, True, True)]}
        for d, i, expected in ((0, 2, "self_earlier"), (0, 1, "other_earlier"), (1, 1, "other_today")):
            facts = [[(d, 0, i, 15, True), (1, 4, 2, 9, True)]]
            result = explain(1, history, facts)
            self.assertEqual((result["origin"], result["pivotal"]), (expected, 1))

    def test_purchase_only(self):
        key = (1, 6, 0, 1)
        histories = {"11": [key+(0, 1, False, True, True)],
                     "day": [key+(1, 1, True, True, True)]}
        outcome = explain(1, histories, [[(1, 1, 2, 8, True)]])
        self.assertFalse(outcome["arm_change"])
        self.assertTrue(outcome["purchase_change"])
        self.assertEqual(outcome["origin"], "other_today")
