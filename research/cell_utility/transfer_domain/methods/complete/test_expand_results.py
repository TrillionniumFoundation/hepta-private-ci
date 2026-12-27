import unittest
import json
from .model import HERE


class Accounting(unittest.TestCase):
    def test_corrections(self):
        d = json.loads((HERE/"expand.json").read_bytes())
        s = json.loads((HERE/"screen.json").read_bytes())
        self.assertEqual(d["prior"]["assessment"],s["policies"]["products"]["assessment"])
        start = s["parts"]["assess"]["correct"]
        self.assertEqual(d["missed_nonempty"]+d["possible_nonempty"],s["parts"]["assess"]["nonempty"])
        self.assertLessEqual(d["assessment_candidates"],d["assessment_steps"]*16)
        for p in d["policies"].values():
            a = p["assessment"]
            self.assertEqual(d["assessment_steps"],a["proposals"]+a["withheld"]+p["ties"])
            top = start+p["corrected"]-p["spoiled"]
            self.assertLessEqual(top,d["exact_possible"])
            self.assertLessEqual(a["correct"],top)
            self.assertEqual(a["correct"]-4*a["wrong"],a["net"])
            self.assertEqual(a["net"]-d["prior"]["assessment"]["net"],p["paired"]["net_change"])
            self.assertFalse(p["positive_lower"])
        a = d["policies"]["products"]["assessment"]
        self.assertTrue(a["point"])
        self.assertLess(a["lower"][1],.1)
        self.assertFalse(d["passed"])
