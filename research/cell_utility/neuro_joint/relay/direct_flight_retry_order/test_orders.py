from types import SimpleNamespace
import unittest

from ..direct_flight_period.observed import Observation
from ..direct_flight_retry.policy import path
from .experiment import anchor, contrast
from .rollout import calendar, play


class Toy:
    initial = 1
    setup = {"scans": 7}

    def selected(self, q, arm):
        if arm:
            return Observation(None, {}, 0, 1, "no_transfer")
        return Observation(None, {0: 9}, 1, 2, "insufficient")


def batches():
    q = SimpleNamespace(profile=1)
    return [[(q, 1, i) for i in range(8)] for _ in range(48)]


class Orders(unittest.TestCase):
    def test_same_frozen_masks(self):
        for reverse in (False, True):
            for policy, count in (("none", 0), ("uncapped", 384), ("conditional", 8),
                                  ("direct", 0), ("all", 8)):
                day = play(Toy(), batches(), 1, policy, reverse)
                self.assertEqual(sum(day.issued), count)
                self.assertEqual(day.rounds*8, count)
                self.assertEqual(day.peak, count//8)
                self.assertEqual(day.end, 1)
                self.assertEqual(day.scans, 384+2*count)
                self.assertEqual(day.feasible, 0)
                self.assertEqual(day.issued, b"\x01"*count+b"\x00"*(384-count))

    def test_reset_and_prior(self):
        src, days = Toy(), [batches()]*12
        panel, traces, _ = calendar(src, days, True)
        self.assertEqual(panel["conditional"][2], 96)
        self.assertEqual(panel["uncapped"][2], 4608)
        self.assertEqual(traces["direct"], traces["none"])
        previous = {k: path(src, days, 4, k, False)[0] for k in ("none", "conditional_merge")}
        anchor(panel, {"panels": {"4": [previous]}}, 0)

    def test_paired_price(self):
        x, y = [0, 50, 3, 1, 5, 0, 2], [0, 30, 1, 0, 1, 0, 0]
        rows = {"x": [3, 7980, -1, [7980]+[0]*11], "y": [2, 0, 0, [0]*12]}
        out = contrast([[{"x": x, "y": y}]*4]*17, [[rows]*4]*17, "x", "y")
        self.assertEqual(out["totals"][:7], [64*v for v in (1, 2, 20, 1, 2, -1, 4)])
        self.assertEqual(out["mean"], 7980)
        self.assertEqual(out["worst_omission"], 0)
        self.assertEqual(out["wins"], 16)


if __name__ == "__main__":
    unittest.main()
