import unittest

from ..direct_flight.simulator import Request
from ..direct_flight_delay.route import assignment
from ..direct_flight_period.observed import Observation
from ..direct_flight_stream.state import DAYS
from .rollout import SEEDS, reorder, trajectory
from .compare import summarize


class Arrival(unittest.TestCase):
    def test_placement(self):
        day = DAYS[0]
        old = [Request(str(i), "B", day, i % 3) for i in range(384)]
        self.assertEqual(old, reorder(old, -1, day))
        permutations = [reorder(old, j, day) for j in range(16)]
        self.assertEqual(len(set(map(tuple, permutations))), 16)
        for order in permutations:
            self.assertEqual(set(order), set(old))
            self.assertNotEqual(order, old)
        with self.assertRaises(ValueError):
            reorder(old+[old[0]], 0, day)
        order = permutations[0]
        for seed in SEEDS:
            users = assignment(seed)[0][0]
            for r, peers in enumerate(users):
                self.assertEqual({order[8*r+i] for i in peers}, set(order[8*r:8*r+8]))

    def test_booking(self):
        def fake(v):
            return [0, sum(v), 0, 0, 0, v]
        rows = [[{"a": fake([100*order]*11+[assignment]), "b": fake([0]*12)}
                 for assignment in range(4)] for order in range(-1, 16)]
        out = summarize(rows, "a", "b")
        self.assertEqual(out["old"], -1100+1.5)
        self.assertEqual(out["mean"], 1100*7.5+1.5)
        self.assertEqual(out["worst_omission"], 1000*7.5+1.5)
        self.assertEqual(out["minimum"], 1.5)
        self.assertEqual(out["worst_single"], 0)

    def test_zero_change_uses_full_day(self):
        class Source:
            initial = 0
            setup = {"scans": 0}
            def selected(self, q, a):
                return Observation(None, {}, 0, 1, "fixture")
        tasks = [[0]*384 for _ in DAYS]
        batches = [[[(0, 0, i) for i in range(8)] for _ in range(48)] for _ in DAYS]
        result, _, _, charges = trajectory(Source(), tasks, batches, "daily", False, {})
        self.assertEqual(result[0], [4]+[48]*11)
        self.assertEqual(charges, [70*12]+[70]*11)
