from fractions import Fraction as F
from hashlib import sha256
import json
import unittest

from . import live as l, train


class Replays(unittest.TestCase):
    def test_matching(self):
        result = json.loads((train.HERE/"results.json").read_bytes())
        old = json.loads((train.previous.HERE/"results.json").read_bytes())
        self.assertEqual(result["reads"],2048)
        self.assertTrue(result["pristine"])
        self.assertEqual(result["paths"]["joint"],old["extra_paths"])
        self.assertEqual(result["paths"]["control"],old["control_paths"])
        for k,h in result["sources"].items():
            self.assertEqual(sha256((train.HERE/k).read_bytes()).hexdigest(),h)
        for k,item in result["results"].items():
            if k in old["results"]:
                for name,v in item.items():
                    if name!="paired":
                        self.assertEqual(v,old["results"][k][name])

    def test_shift_cost(self):
        result = json.loads((train.HERE/"results.json").read_bytes())
        self.assertEqual(result["accounts_with_possible_violation"][l.MAIN],0)
        for key,item in result["results"].items():
            self.assertEqual(item["net"],float(F(item["exact"])))
            self.assertAlmostEqual(item["net"],item["complete"]-item["wrong_proposal"]-.08
                                   -.1*(1-item["covered"]+item["questions"]+item["order_queries"]))
            self.assertEqual(item["unauthorized"],0)
            self.assertAlmostEqual(item["confirmations"],item["write"]+item["declined_confirmation"])
            main = result["results"][key.split("/")[0]+"/"+l.MAIN]
            self.assertLessEqual(F(main["worst_observed"]),l.m.s.LIMIT)
            self.assertEqual(F(main["exact"])-F(item["exact"]),F(item["paired"]["exact"]))
