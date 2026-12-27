import unittest,json
from .run import HERE,lock


class Results(unittest.TestCase):
    def test_match(self):
        obj = json.loads((HERE/"results.json").read_bytes())
        ev = obj.pop("evaluation")
        self.assertEqual(obj["source"],lock())
        self.assertEqual(obj,json.loads((HERE/"selection.json").read_bytes()))
        old = json.loads((HERE.parent/"direct_cancel_pair/results.json").read_bytes())
        self.assertEqual(obj["choice"]["prior"],old["choice"]["commitment"])
        self.assertEqual(obj["choice"]["prior_calls"],old["choice"]["calls"])
        self.assertEqual(ev["audit"],old["evaluation"]["audit"])
        for key,panel in ev["panels"].items():
            for price,entry in panel.items():
                arms = entry["policies"]
                for name,previous in (("one","one"),("joint","adaptive")):
                    frozen = old["evaluation"]["panels"][key][price][previous]
                    for k,v in arms[name].items():
                        if k!="expected_losses":
                            self.assertEqual(v,frozen[k])
                self.assertEqual(arms["joint"]["actual"]-arms["refuse"]["actual"],entry["actual_refusal"])
                self.assertEqual(arms["rebid"]["buy"]-arms["nested"]["buy"],entry["new_buys"])
                self.assertEqual(arms["one"]["buy"],arms["nested"]["buy"])
                self.assertEqual(arms["joint"]["buy"],arms["refuse"]["buy"])
                self.assertLessEqual(abs(arms["joint"]["calls"]-arms["refuse"]["calls"]-
                                         entry.get("rejected_mass",0)),1)
                for k in ("expected","floor"):
                    self.assertTrue(arms["rebid"][k]>=arms["nested"][k]>=arms["one"][k])
                for name,v in arms.items():
                    self.assertLessEqual(v["floor"],entry["adaptive_upper"])
                    self.assertGreaterEqual(v["expected"],v["floor"])
                    if name!="refuse":
                        self.assertEqual(v["expected_losses"],0)
        for selected,ref in (("full","all"),("0","unseen0"),("1","unseen1")):
            panel = ev["panels"][ref]
            counts = obj["choice"]["calls"][selected]
            self.assertEqual(counts["details"],sum(x["tasks"]*5 for x in panel.values()))
            self.assertEqual(counts["queries"],sum(a["actual"] for x in panel.values()
                                                   for a in x["policies"].values()))
