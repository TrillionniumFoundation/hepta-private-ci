import json
from unittest import TestCase

from ..delayed_mix.replay import MODES
from ..task_mix.scoring import ORDERS
from .kernel import HERE,M
from .scoring import gates
from .session import LIMIT,SLOT,WIDTH


class Report(TestCase):
    def test_paths(self):
        result = json.loads((HERE/"results.json").read_text())
        lock = json.loads((HERE/"frozen.json").read_text())
        self.assertEqual(result["identity"],lock["kernel"])
        self.assertEqual(result["gates"],gates(result["panels"]))
        self.assertEqual(result["calls"],3690*3*2*4)
        self.assertEqual(result["slot_bytes"],SLOT.itemsize)
        self.assertEqual(result["gates"]["peak"],WIDTH)
        self.assertLessEqual(result["gates"]["largest"],LIMIT)
        self.assertLessEqual(result["gates"]["max_prefix"],.02)
        n = 0
        for panel in result["panels"].values():
            for order in ORDERS:
                for mode in MODES:
                    row = panel[order][mode]
                    self.assertLess(abs(sum(row["units"].values())-M//50),.01)
                    size = row["received"]+row["retired"]
                    self.assertIn(size,(17,38))
                    self.assertAlmostEqual(row["final"],(row["brier"]-row["reference"])*size)
                    self.assertLessEqual(row["final"],row["max_prefix"]+1e-10)
                    counts = row["counts"]
                    self.assertLessEqual(counts["fallback"]+counts["clipped"],counts["rows"])
                    self.assertLessEqual(counts["changed"],counts["rows"])
                    n += counts["rows"]
        self.assertEqual(n,result["calls"])
