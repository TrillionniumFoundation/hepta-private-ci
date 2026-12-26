import json
from pathlib import Path
from fractions import Fraction as F
from unittest import TestCase


class Extreme(TestCase):
    def test_global_certificate(self):
        here = Path(__file__).parent
        r = json.loads((here/"results.json").read_bytes())
        prior = json.loads((here.parent/"incremental/results.json").read_bytes())
        self.assertEqual((r["high"],r["low"],r["equal"]),(11,478,1))
        self.assertEqual(r["crossings"],11*478)
        self.assertEqual(r["crossings"]-r["pruned"],93)
        self.assertFalse(r["passed"])
        self.assertEqual(r["relaxed"],r["strict"])
        self.assertEqual(r["strict"]["high"],prior["selection"]["controls"]["primary"])
        self.assertEqual(r["strict"]["bits"],0)
        self.assertEqual(r["artifacts"][str(r["pure_strict"])],prior["artifacts"]["primary"])
        low,high = map(F,r["reference"])
        self.assertEqual(F(r["upper"]),high)
        self.assertLess(high-low,F(2,10**24))
        self.assertEqual(high-low,F(r["gap"]))
        self.assertGreater(low-F(r["strongest"][-1]),F(64,10**6))
