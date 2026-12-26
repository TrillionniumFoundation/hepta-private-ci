from fractions import Fraction as F
from hashlib import sha256
import json
from unittest import TestCase

from . import evaluate as e


class Report(TestCase):
    @classmethod
    def setUpClass(cls):
        raw = (e.t.HERE/"selection.json").read_bytes()
        cls.training = json.loads(raw)
        cls.out = json.loads((e.t.HERE/"results.json").read_bytes())
        cls.digest = sha256(raw).hexdigest()

    def test_training(self):
        self.assertEqual(self.out["training"],self.digest)
        self.assertEqual(self.training["files"],e.t.identity())
        for view,proof in self.training["certificates"].items():
            n = proof["kept"]
            self.assertEqual(proof["triples"],n*(n+1)*(n+2)//6)
            self.assertEqual(proof["certified"]+proof["upper_pruned"],proof["triples"])
            self.assertEqual(len(proof["duals"]),16)
            allocations = self.training["groups"][view]
            self.assertEqual(len(allocations),13)
            if view=="all":
                for panel in allocations["central"]:
                    self.assertEqual(panel["points"]+128*48*10,proof["value"])
        native = self.training["native"]
        self.assertEqual(native["vectors"],sum(v["vectors"] for v in native["rust"].values()))
        edges = self.training["traffic"]
        self.assertEqual(edges["pair_bytes"],1128*2*(3*96+4))
        self.assertEqual(edges["comparisons"],1128*96)

    def test_scores(self):
        for view,panels in self.out["results"].items():
            for key,data in panels.items():
                weights = data["layers"]["all"]
                self.assertEqual(weights["assignments"],48*16)
                for v in weights["counts"].values():
                    self.assertEqual(sum(v.values()),48*16)
                for label,score in weights["means"].items():
                    self.assertEqual(F(score),sum(F(data["layers"][c]["means"][label])
                                                  for c in e.d.CONDITIONS)/3)
                self.assertEqual(F(data["optimism"]),F(data["train"])-F(weights["means"]["unclear"]))
                self.assertLessEqual(F(data["low"]),F(weights["means"]["net"]))
                self.assertLessEqual(F(weights["means"]["net"]),F(data["high"]))
            self.assertEqual(panels["homogeneous"]["pair_agreement"],"1")
            self.assertEqual(panels["both_0"],panels["request_0"])
        panel = self.out["results"]["all"][self.out["main"]]["layers"]
        main = panel["all"]["means"]
        self.assertEqual(self.out["passed"],F(main["vs_random"])>0 and F(main["vs_local"])>0 and
                         all(F(panel[name]["means"]["vs_random"])>=0 for name in e.d.CONDITIONS))
