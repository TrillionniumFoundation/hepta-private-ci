from pathlib import Path
import json
from hashlib import sha256
from unittest import TestCase

HERE = Path(__file__).parent


class ScopeChecks(TestCase):
    def setUp(self):
        self.r = json.loads((HERE/"results.json").read_bytes())
        self.rows = self.r["report"]

    def test_every_input(self):
        for f,h in self.r["source"].items():
            self.assertEqual(sha256((HERE/f).read_bytes()).hexdigest(),h)
        self.assertEqual(self.r["checked"],3840)
        self.assertLess(self.r["drift"],.00002)
        self.assertTrue(self.r["complete"] and all(self.r["flags"].values()))
        self.assertEqual(self.r["adoptions"],0)

    def test_opens(self):
        for branch in self.rows.values():
            for kind,v in branch.items():
                q = v["probes"]
                self.assertEqual(q["failed"],0)
                for name,choice in v["rows"].items():
                    stats = choice["values"]
                    self.assertEqual(stats["active"],q["active"])
                    self.assertLessEqual(stats["short"],q["active"])
                    if name in ("projection","scaled"):
                        self.assertEqual(stats["short"],0)
                    if kind in ("near","similar","random"):
                        self.assertAlmostEqual(stats["sum_kl"],stats["active_kl"],places=8)
                    if q["active"]:
                        self.assertIsNotNone(choice["margin"])
                        if stats["short"]==0:
                            floor = v["rows"]["projection"]["values"]["active_kl"]
                            self.assertGreaterEqual(stats["active_kl"]+1.e-7,floor)

    def test_conclusions(self):
        for k,n in (("registered",256),("rewrite",420)):
            for choice in self.rows["strict"][k]["rows"].values():
                self.assertEqual(choice["values"]["hits"],n)
        for k in ("similar","random"):
            self.assertFalse(self.rows["subject"][k]["possible"])
            self.assertEqual(self.rows["subject"][k]["rows"]["projection"]["values"]["kept"],0)
            self.assertTrue(self.rows["strict"][k]["possible"])
        near = self.rows["strict"]["near"]["rows"]
        for pred in near.values():
            self.assertEqual(pred["values"]["kept"],2558)
        self.assertGreater(near["fixed"]["values"]["sum_kl"],12.8)
        self.assertGreater(near["adam"]["values"]["sum_kl"],12.8)
        self.assertLess(near["scaled"]["values"]["sum_kl"],12.8)
        self.assertEqual(sum(v["rows"]["raise"]["values"]["short"] for v in self.rows["strict"].values()),8)
