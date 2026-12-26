from fractions import Fraction as F
from hashlib import sha256
import json
import unittest

from . import freeze as f, solver as s


class Live(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data = json.loads((f.HERE/"results.json").read_bytes())

    def test_seed_and_read_scope(self):
        for k in ("lock","seed"):
            path = f.HERE/("seed.txt" if k=="seed" else "lock.json")
            self.assertEqual(self.data[k],sha256(path.read_bytes()).hexdigest())
        self.assertTrue(self.data["pristine"])
        self.assertTrue(self.data["excluded_three_prior_seeds"])
        self.assertEqual(self.data["reads"],4096)
        self.assertEqual(self.data["inventory"]["accounts"],512)
        self.assertEqual(self.data["stats"]["variant"]["ambiguities"],0)
        self.assertEqual(self.data["stats"]["name"]["ambiguities"],
                         self.data["inventory"]["duplicate_names"])
        for item in self.data["stats"].values():
            for arm in (s.MAIN,s.BLIND,s.SAFE):
                self.assertEqual(item["possible"][arm],0)

    def test_replay_and_billing(self):
        for kind,group in self.data["results"].items():
            for key,item in group.items():
                self.assertAlmostEqual(item["net"],item["complete"]-item["wrong_proposal"]-.08
                                       -.1*(1-item["covered"]+item["questions"]+item["order_queries"]))
                self.assertEqual(item["unauthorized"],0)
                self.assertAlmostEqual(item["confirmations"],item["write"]+item["declined_confirmation"])
                self.assertLessEqual(F(item["worst_observed"]),s.m.s.LIMIT)
                main = group[key.split("/")[0]+"/"+s.MAIN]
                self.assertEqual(F(main["exact"])-F(item["exact"]),F(item["paired"]["exact"]))
                if key.endswith("/"+s.SAFE):
                    self.assertEqual(item["confirmations"]+item["wrong_proposal"],0)
                if kind=="variant":
                    self.assertEqual(item["order_queries"],0)
                    self.assertEqual(item["exact"],group["independent/"+key.split("/")[1]]["exact"])
