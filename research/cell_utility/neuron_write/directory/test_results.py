from fractions import Fraction as F
from pathlib import Path
import json
from unittest import TestCase


class Receipts(TestCase):
    def test_joins(self):
        root = Path(__file__).parent
        r,p = (json.loads((root/name).read_bytes()) for name in ("results.json","panel.json"))
        self.assertEqual(r["matches"],p["digest"])
        self.assertEqual(r["broadcast"]["requests"],54*32*15*53)
        self.assertEqual(r["peer"]["bytes"],r["modes"]["full"]["bytes"])
        self.assertEqual(sum(r["peer"]["requests"]),r["modes"]["full"]["direct_requests"])
        for row in r["modes"].values():
            self.assertEqual(sum(row["counts"].values()),25920)
            self.assertEqual(sum(int(k)*q for k,q in row["counts"].items()),row["direct_requests"])
            self.assertEqual(row["bytes"]+row["per_copy"]*53,row["charged"])
            self.assertEqual(row["charged"]+row["saved"],r["broadcast"]["bytes"])
        self.assertEqual(p["direct"]["previous_near"],19)
        for i,t in enumerate(p["distribution"]):
            x = t["expectation"]
            self.assertEqual(F(x["near"]["other"]),5+F(i*255,53))
            self.assertEqual(F(x["registered"]["correct"]),1728)
            self.assertEqual(F(x["rewrite"]["correct"]),3270)
            self.assertEqual(sum(F(a) for row in x.values() for a in row.values()),25920)
