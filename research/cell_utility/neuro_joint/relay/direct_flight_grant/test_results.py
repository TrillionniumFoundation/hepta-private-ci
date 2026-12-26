from fractions import Fraction
from itertools import product
from math import comb
import unittest

from ..direct_flight_core.verify import verify
from .grant import FEES, RATES, POLICIES
from .study import summarize
from .run import lock, digest
from .report import read


class Exclusive(unittest.TestCase):
    def check_ledger(self, case, p, prior):
        route = case["route"]
        self.assertEqual(route["wins"], [route["owners"].count(i) for i in range(8)])
        self.assertEqual(sum(route["wins"]),p["paid"])
        self.assertEqual(route["attempts"],p["paid"])
        demands = []
        for s, old in enumerate(prior["values"]):
            g = sum(s >> i & 1 for i in route["owners"])
            self.assertLessEqual(g, old[0])
            demands.append(9000*g-old[1]-old[2])
        optimum = verify(demands,case["certificate"])
        self.assertEqual(optimum, Fraction(case["demand"]))
        self.assertEqual(Fraction(case["strong"][0]), optimum-demands[-1])
        for j, fee in enumerate(FEES):
            funds = case["funds"][j]
            budget = 9000*p["paid"]-p["wire"]-p["fees"][fee]-sum(route["wire"])
            self.assertEqual(funds["budget"], budget)
            self.assertEqual(funds["missing"], [max(0, p["paid"]*r-budget) for r in RATES])
            self.assertEqual(funds["cap"],budget//p["paid"] if p["paid"] and budget>=0 else None)
            self.assertEqual(Fraction(case["strong"][j+1]),optimum-budget)

    def test_results(self):
        result = read("results")
        old = read("../direct_flight_offer/results")
        fee = read("../direct_flight_short/results")
        self.assertEqual(result["source"],lock())
        self.assertEqual(result["baseline"],digest(old))
        self.assertEqual(result["fees"],digest(fee))
        for name in ("original","exchanged"):
            x = result[name]
            self.assertEqual(x["physical"], old[name]["physical"])
            panels = x["observed"]["panels"]
            self.assertEqual(len(panels),17)
            self.assertEqual(x["original"],summarize(panels[:1]))
            self.assertEqual(x["reordered"],summarize(panels[1:]))
            for i, p in enumerate(panels):
                prior = old[name]["observed"]["panels"][i]
                options = list(product(*p["options"]))
                self.assertEqual([tuple(r["route"]["owners"]) for r in p["all_choices"]],options)
                for case in p["all_choices"]:
                    self.check_ledger(case,p,prior)
                for key in POLICIES:
                    case = p["policies"][key]
                    self.check_ledger(case,p,prior)
                    self.assertIn(tuple(case["route"]["owners"]),options)
                    if key == "first":
                        self.assertEqual(case["route"]["owners"],[row[0] for row in p["options"]])
                    for role in ("sellers","buyers"):
                        tests = case[role]
                        self.assertEqual(tests["zero"][0],0)
                        self.assertEqual(tests["full"][0],p["paid"])
                        for n,row in enumerate(tests["groups"]):
                            self.assertTrue(0 <= row[0] <= comb(8,n)*p["paid"])
                            if role == "buyers" and n:
                                self.assertEqual(row[0],comb(7,n-1)*p["paid"])
                    seller_total = sum(row[0] for row in case["sellers"]["groups"])
                    self.assertEqual(seller_total,sum(256-2**(8-len(v)) for v in p["options"]))
