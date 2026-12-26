from fractions import Fraction as F
from hashlib import sha256
import json
import unittest

from . import live as l, train


class Replay(unittest.TestCase):
    def test_adverse_response(self):
        def row(target, risk):
            raw = [F(0)]*len(l.a.FIELDS)
            raw[l.a.RIGHT if target else l.a.MISTAKEN] = F(1)
            raw[2] = risk
            return tuple(raw)
        bank = [row(True,F(1,100)), row(False,F(1,10)), row(False,F(1,5))]
        mean = l.answer(bank, 0, "independent")
        stress = l.answer(bank, 0, "worst_option")
        self.assertEqual(mean[2], F(16,1000))
        self.assertEqual(stress[2], F(37,2000))
        self.assertEqual(l.answer(bank[:1], 0, "independent")[l.a.QUERIES], 0)

    def test_realized_cost(self):
        r = json.loads((train.HERE/"results.json").read_bytes())
        self.assertEqual(sum(r["contexts"].values()), 411)
        self.assertEqual(r["reads"], 2048)
        self.assertEqual(r["paths"], 12240)
        self.assertTrue(r["pristine"])
        for k,h in r["sources"].items():
            self.assertEqual(h, sha256((train.HERE/k).read_bytes()).hexdigest())
        for key,item in r["results"].items():
            self.assertEqual(item["net"], float(F(item["exact"])))
            self.assertAlmostEqual(item["net"], item["complete"]-item["wrong_proposal"]-.08
                                   -.1*(1-item["covered"]+item["questions"]+item["order_queries"]))
            self.assertEqual(item["unauthorized"], 0)
            self.assertAlmostEqual(item["write"]+item["declined_confirmation"],item["confirmations"])
            self.assertAlmostEqual(item["order_queries"], 411/512)
            if not key.endswith("/full"):
                self.assertLessEqual(F(item["worst_observed"]), l.m.s.LIMIT)
            channel = key.split("/")[0]
            main = r["results"][channel+"/classes"]
            self.assertEqual(F(main["exact"])-F(item["exact"]),F(item["paired"]["exact"]))
