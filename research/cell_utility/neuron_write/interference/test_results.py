import json
from hashlib import sha256
from fractions import Fraction as F
from pathlib import Path
from unittest import TestCase

ROOT = Path(__file__).parent


class Aggregate(TestCase):
    def test_risks(self):
        r = json.loads((ROOT/"results.json").read_bytes())
        self.assertEqual(sha256((ROOT.parent/"context/results.json").read_bytes()).hexdigest(),r["prior"])
        self.assertEqual(r["details"]["min_errors"],2)
        self.assertEqual(r["details"]["opposite"],2)
        self.assertEqual(r["details"]["positive_conflicts"],0)
        self.assertEqual((r["checked"],r["near"],r["edges"]),(6720,4480,19))
        for q,n,passed in zip(r["analysis"],[1,135135,1716,1],[1,49425,1,0],strict=True):
            self.assertEqual((q["partitions"],q["pass_all"]),(n,passed))
            hist = q["count_hist"]
            self.assertEqual(sum(hist.values()),n)
            self.assertEqual(sum(int(i)*v for i,v in hist.items()),n*19*F(q["width"]-1,13))
            self.assertAlmostEqual(q["mean_kl"],(q["width"]-1)*r["analysis"][-1]["mean_kl"]/13)
            self.assertLessEqual(q["minimum"]["kl"],q["blind"]["kl"])
            self.assertLessEqual(q["blind"]["kl"],q["maximum"]["kl"])
        self.assertEqual(r["analysis"][1]["blind"]["changed"],5)
        self.assertEqual(r["analysis"][2]["blind"]["changed"],6)
