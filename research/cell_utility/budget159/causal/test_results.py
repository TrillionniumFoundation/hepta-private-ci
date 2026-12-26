from hashlib import sha256
import json
import unittest
from .study import HERE


class Replayed(unittest.TestCase):
    def test_integrity(self):
        r = json.loads((HERE/"results.json").read_bytes())
        for path,key in r["code"].items():
            self.assertEqual(sha256((HERE/path).read_bytes()).hexdigest(),key)
        self.assertEqual(r["seed_hex"],(HERE/"seed.txt").read_text().strip())
        self.assertEqual((r["unique"],r["prior"],r["overlap"]),(128,352,0))
        self.assertTrue(r["passed"])
        self.assertLess(r["ratio"],.1)
        self.assertEqual(r["compiled"]["test_streams"],3456)
        for p in r["panels"].values():
            self.assertTrue(all(p["gates"].values()))
            self.assertEqual(p["worlds_cheaper"],8)
            for k,item in p["change"].items():
                self.assertAlmostEqual(p["point"]["rescheduled"][k]-p["point"]["cut"][k],
                                       item["display"],places=13)

    def test_cost(self):
        timing = json.loads((HERE/"timing.json").read_bytes())
        clock = timing["process_ns"]
        self.assertAlmostEqual(timing["breakeven_reuses"],
            timing["streams_per_world"]*clock["compile"]/(clock["execute_raw"]-clock["execute_plan"]))
