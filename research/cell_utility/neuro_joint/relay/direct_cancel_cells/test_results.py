import json,unittest
from fractions import Fraction as F
from .run import HERE,lock
from .model import POLICIES,deploy


class TestResults(unittest.TestCase):
    def test_evidence(self):
        obj = json.loads((HERE/"results.json").read_bytes())
        ev = obj.pop("evaluation")
        self.assertEqual(obj,json.loads((HERE/"selection.json").read_bytes()))
        choice = obj.pop("choice")
        self.assertEqual(obj,json.loads((HERE/"fit.json").read_bytes()))
        self.assertEqual(obj["source"],lock())
        training = obj["training"]
        self.assertEqual(deploy(training["model"]["counts"])[1],training["table_bytes"])
        self.assertEqual(ev["audit"],dict(details=688,status=1683,refer=246,confirm=246,decline=196))
        for budget,gr in ev["metrics"].items():
            self.assertEqual(choice["costs"][budget],
                             dict(details=688,queries=688*int(budget=="one"),abstained=0,equivalence_checks=688))
            self.assertEqual(gr["all"],gr["number/all"])
            for tag,obs in gr.items():
                self.assertEqual(obs["rules"]["cells"],obs["rules"]["date"])
                self.assertEqual(obs["scored"],obs["tasks"])
                self.assertEqual(set(obs["rules"]),set(POLICIES))
                for name,p in obs["rules"].items():
                    self.assertTrue(0<=p["hits"]<=obs["tasks"]-p["false_confirm"])
                    self.assertTrue(0<=F(p["mean_loss"])<=2)
                    for col in p["pairs"].values():
                        self.assertEqual(sum(col),obs["accounts"])
            for name in POLICIES:
                parts = [v for k,v in gr.items() if k.startswith("pair/")]
                hits = sum(v["rules"][name]["hits"] for v in parts)
                self.assertEqual(hits,gr["all"]["rules"][name]["hits"])
                total = sum(v["scored"]*F(v["rules"][name]["mean_loss"]) for v in parts)
                self.assertEqual(total,688*F(gr["all"]["rules"][name]["mean_loss"]))
