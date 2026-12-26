from fractions import Fraction as Q
import struct
import unittest

import numpy as np

import device_math as dm
from fleet_frames import check_answer, requests


def rational(table, length):
    a = [[Q(x) for x in row] for row in table]
    for i in range(len(a)):
        a[i][i] += 4
    for i in range(len(a)):
        unit = a[i][i]
        a[i] = [x/unit for x in a[i]]
        for j in range(len(a)):
            if j != i:
                scale = a[j][i]
                a[j] = [x-scale*y for x, y in zip(a[j], a[i])]
    return [round(dm.Q*v) for row in a for v in row[-length:]]


class FleetMath(unittest.TestCase):
    def test_integer_solver(self):
        rng = np.random.default_rng(869)
        for d in range(1, 10):
            for count in (1, 2, 30):
                x = rng.integers(2, size=(count, d))
                y = rng.integers(2, size=(count, 3))
                table = np.column_stack((x.T@x, x.T@y)).tolist()
                sol = dm.solve(table, 3)
                vals = struct.unpack("<%di" % (3*d), dm.decode(sol["model"], 12*d))
                self.assertEqual(list(vals), rational(table, 3))

    def test_signed_round(self):
        for d in range(1, 16):
            for x in range(-20, 21):
                self.assertEqual(dm.nearest(x, d), round(Q(x, d)))
        with self.assertRaises(ValueError):
            dm.exact(7, 2)

    def test_projection(self):
        raw = struct.pack("<QBQB", 5, 4, (1 << 63)+1, 14)
        stats = dm.moments(raw, 15)
        self.assertEqual(stats[-1][64], 2)
        self.assertEqual(stats[63][65+14], 1)
        self.assertEqual(stats, dm.unpack(dict(n=2, stats=dm.frame(stats, 15)), 15))
        with self.assertRaises(ValueError):
            dm.moments(raw+b"a", 15)
        with self.assertRaises(ValueError):
            dm.moments(struct.pack("<QB", 5, 15), 15)
        with self.assertRaises(ValueError):
            dm.decode(dm.encode(raw), 17)

    def test_coverage_and_missing_reply(self):
        peers = [{d: {"source": i} for d in dm.DOMAINS} for i in range(4)]
        plans = requests(peers)
        for h in range(4):
            for d in dm.DOMAINS:
                roots = [p["role"] for p in plans for t in p["tasks"] if t["held"] == h and t["domain"] == d]
                self.assertEqual(sorted(roots), sorted([(h+1) % 4, (h+2) % 4]))
        bad = plans[0]
        bad["tasks"][0]["parts"][0] = {"source": -1}
        with self.assertRaisesRegex(ValueError, "membership"):
            dm.compute(bad)
        with self.assertRaises(ValueError):
            check_answer(plans[2], dict(input=dm.identifier(plans[1]), role=2, data={}, cpu_ns=4))

    def test_wrong_profile(self):
        with self.assertRaisesRegex(ValueError, "identity"):
            dm.compute(dict(version="other", role=1))
