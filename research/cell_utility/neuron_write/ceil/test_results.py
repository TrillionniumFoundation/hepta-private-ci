import json
from pathlib import Path
import unittest

HERE = Path(__file__).parent


class Calibrated(unittest.TestCase):
    def test_counts(self):
        data = json.loads((HERE/"results.json").read_bytes())
        self.assertEqual(data["requests"],25920)
        self.assertEqual(data["adoptions"],0)
        for scope,methods in data["rows"].items():
            n = 14 if scope.startswith("last") else 54
            for m,g in methods.items():
                c = data["proof"][scope][m]
                self.assertEqual(sum(x["count"] for x in g.values()),n*480)
                self.assertEqual(g["registered"]["hits"],n*32)
                self.assertEqual(g["rewrite"]["hits"],855 if n==14 else 3270)
                self.assertEqual(sum(x["short"] for x in g.values()),c["strict_misses"])
                if m!="raise":
                    self.assertGreaterEqual(c["minimum"],1)
                if m=="projection":
                    self.assertAlmostEqual(g["near"]["sum_kl"],c.get("lower",0),places=9)
        self.assertEqual(data["summary"]["all"]["projection"]["local"],37)
        self.assertEqual(data["summary"]["all"]["ceiling"]["local"],29)
        self.assertTrue(data["summary"]["all"]["projection"]["passed"])
        self.assertFalse(data["summary"]["all"]["ceiling"]["passed"])

    def test_cost(self):
        for path in ["time.json","time_repeat.json"]:
            a = json.loads((HERE/path).read_bytes())
            for b in a["account"].values():
                for row in b["costs"].values():
                    self.assertAlmostEqual(row["total"],row["fit"]+row["queries"]+b["common"])
