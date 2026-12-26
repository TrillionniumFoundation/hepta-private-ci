import unittest
from math import factorial

from .report import read
from .run import lock
from .value import DENOM, SCALE


class TestExactCredit(unittest.TestCase):
    def test_source(self):
        r = read("results")
        self.assertEqual(r["source"], lock())
        self.assertEqual(read("source"), lock())
        self.assertEqual(r["evaluator"]["calls"], 9468)
        self.assertEqual(r["evaluator"]["independent_joins"], 4608)
        a = r["analysis"]
        self.assertEqual(len(a["true"]), 256)
        self.assertEqual(a["true"][0], a["invalid"][0])
        self.assertEqual(a["true"][-1], a["invalid"][-1])
        self.assertEqual(a["true"][-1][:4], [3278, 3287, 60817, 48110])
        self.assertEqual(a["true"][0][:4], [3240, 3251, 61009, 3080])
        self.assertEqual(a["private"][3], 3080)

    def test_totals(self):
        a = read("results")["analysis"]
        for price, r in a["rates"].items():
            for key, label in (("actual", "true"), ("invalid", "invalid")):
                game = r[key]
                v = [SCALE*(entry[0]-a["true"][0][0])-int(price)*(entry[3]-3080) for entry in a[label]]
                self.assertEqual(game["hindsight"], max(v))
                self.assertEqual(game["maximizing"], [i for i, value in enumerate(v) if value == max(v)])
                self.assertEqual(game["full"], v[-1])
                self.assertEqual(game["denominator"], DENOM)
                self.assertEqual(sum(p["numerator"] for p in game["players"]), factorial(8)*v[-1])
                for i, p in enumerate(game["players"]):
                    self.assertEqual(p["last"], v[-1]-v[255 ^ (1 << i)])
                    self.assertEqual(sum(p["marginal"][k] for k in ("negative", "positive", "zero")), 128)
