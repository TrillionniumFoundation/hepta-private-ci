from hashlib import sha256
from pathlib import Path
import json
import unittest

HERE = Path(__file__).parent


class Replay(unittest.TestCase):
    def test_curves(self):
        value = json.loads((HERE/"modes.json").read_bytes())
        for f,key in value["sources"].items():
            self.assertEqual(sha256((HERE/f).read_bytes()).hexdigest(),key)
        for d,curve,teacher,task in (("airline",[347,408,423,429,431],395,347),
                                    ("retail",[997,1219,1294,1318,1322,1323,1324],1168,1012)):
            records = value[d]
            for r in records:
                c = r["coverage"]
                gains = [b-a for a,b in zip(c,c[1:])]
                self.assertEqual(gains,sorted(gains,reverse=True))
                self.assertGreater(gains[-1],0)
                self.assertEqual(len(gains),r["channels"])
                self.assertEqual((len(gains)-1).bit_length(),r["bits"])
                self.assertLessEqual(max(r["binary"]),r["teacher"])
            self.assertEqual(sum(r["teacher"] for r in records),teacher)
            self.assertEqual(sum(r["task"] for r in records),task)
            for j,v in enumerate(curve,1):
                self.assertEqual(sum(r["coverage"][min(j,r["channels"])] for r in records),v)
