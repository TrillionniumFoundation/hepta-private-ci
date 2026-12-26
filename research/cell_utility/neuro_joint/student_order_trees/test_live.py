from fractions import Fraction as F
from hashlib import sha256
import json
import unittest

from . import train, live as l


class Replays(unittest.TestCase):
    def test_original_scores(self):
        result = json.loads((train.HERE/"results.json").read_bytes())
        old = json.loads((l.before.train.HERE/"results.json").read_bytes())
        self.assertEqual(result["reads"], 2048)
        self.assertEqual(result["control_paths"], old["paths"])
        self.assertGreater(result["extra_paths"], 0)
        self.assertTrue(result["pristine"])
        for k,h in result["sources"].items():
            self.assertEqual(sha256((train.HERE/k).read_bytes()).hexdigest(),h)
        for key,item in old["results"].items():
            for name,v in item.items():
                if name != "paired":
                    self.assertEqual(v,result["results"][key][name])

    def test_joint_scores(self):
        result = json.loads((train.HERE/"results.json").read_bytes())
        for key,item in result["results"].items():
            self.assertEqual(item["net"],float(F(item["exact"])))
            self.assertAlmostEqual(item["net"],item["complete"]-item["wrong_proposal"]-.08
                                   -.1*(1-item["covered"]+item["questions"]+item["order_queries"]))
            self.assertEqual(item["unauthorized"],0)
            self.assertAlmostEqual(item["confirmations"],item["write"]+item["declined_confirmation"])
            channel = key.split("/")[0]
            main = result["results"][channel+"/joint"]
            self.assertLessEqual(F(main["worst_observed"]),l.m.s.LIMIT)
            self.assertEqual(F(main["exact"])-F(item["exact"]),F(item["paired"]["exact"]))
