"""Clock arithmetic and ordering only. Full SDK execution is a separate explicit run."""
from collections import Counter
from unittest import TestCase

from .metrics import KEYS, MODES, NS, PACINGS, SCRIPTS, lead, pair, schedule, summarize
from .measure import Watch


def row(stamp, hit=True):
    return dict(actions=[(dict(dispatch=3*NS, compute=4*NS, output=5*NS), stamp,
                          hit and stamp is not None)]*3,
                wall=7, cpu=2, packets=0, timeouts=0, waits=[])


class Clocks(TestCase):
    def test_denominators(self):
        seq = [row(None), row(NS), row(2*NS, False), row(3*NS), row(4*NS), row(5*NS)]
        total = lead(seq, [1, 2])
        self.assertEqual(total["total"], 12)
        self.assertEqual(total["correct"], 8)
        self.assertEqual(total["wrong"], 2)
        self.assertEqual(total["dispatch"], [12, 2, 2, 2, 6])
        self.assertEqual(total["compute"], [12, 4, 2, 2, 4])
        self.assertEqual(total["output"], [12, 6, 2, 2, 2])
        self.assertEqual(total["ahead_ms"], 2)
        self.assertEqual(total["lead_ns"], [0, 0])

    def test_order(self):
        order = list(schedule(8))
        self.assertEqual(len(order), 256)
        self.assertEqual(len(set(order)), 256)
        for script in SCRIPTS:
            for p in PACINGS:
                perm = [m for _, s, pace, m in order if s == script and p == pace]
                for i in range(4):
                    self.assertEqual(Counter(perm[i::4]), {m: 2 for m in MODES})

    def test_pairs(self):
        self.assertEqual(pair([row(1)], [dict(wall=10, cpu=1)]), dict(wall=[-3, -3], cpu=[1, 1]))
        panel = {(0, s, p, m): {**row(None), "waits": [0, 0] if p in "LG" else []}
                 for s in SCRIPTS for p, m in KEYS}
        out = summarize(panel, 1)
        self.assertEqual(out["changed"]["GN"]["follow"]["missing"], 2)
        self.assertEqual(out["same"]["LE"]["versus_control"]["wall"], [0, 0])
        panel.pop((0, "changed", "G", "N"))
        with self.assertRaises(ValueError):
            summarize(panel, 1)

    def test_deadlines(self):
        w = Watch("K")
        w.hooks = [1, 8, 14]
        w.dispatch = [2, 9, 15]
        w.compute = [3, 10, 16]
        w.output = [4, 11, 17]
        w.starts = {1: 6, 2: 5, 3: 12}
        positions = w.actions("fixture_tick")
        self.assertEqual(positions[0][0]["function"], 5)
        self.assertNotIn("function", positions[2][0])
        w.starts[2] = 3
        with self.assertRaises(ValueError):
            w.actions("fixture_tick")
