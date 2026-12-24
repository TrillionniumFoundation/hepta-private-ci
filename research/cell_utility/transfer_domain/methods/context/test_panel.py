import json
import unittest

from prefix import root
from .fit import HERE


class ContextPanel(unittest.TestCase):
    def test_registration(self):
        r = json.loads((HERE/"results.json").read_bytes())
        self.assertEqual(root(json.loads((HERE/"frozen.json").read_bytes())),r["fit"])
        self.assertEqual(root(json.loads((HERE.parent/"frozen.json").read_bytes())),r["ranker"])
        prior = json.loads((HERE.parent/"results.json").read_bytes())
        for m in ("projected","combined"):
            self.assertEqual(r["dev"][m]["frozen"],prior["methods"][m])
        self.assertNotIn("projected",r["test"])

    def test_accounting(self):
        r = json.loads((HERE/"results.json").read_bytes())
        for name,n,calls in [("dev",24363,7666),("test",42297,13239)]:
            panel = r[name]
            self.assertEqual((panel["n"],panel["calls"]),(n,calls))
            for kind,b in panel["binary"].items():
                accepted = sum(v["accepted"] for v in b["by_stage"].values())
                self.assertEqual(accepted+b["missed"],calls)
                self.assertEqual(sum(v["decisions"] for v in b["by_stage"].values()),n)
                err = b["missed"]+b["extra"]+b["ties"]
                self.assertAlmostEqual(b["step"],1-err/n)
                self.assertLessEqual(panel["features"][kind]["minimum_errors"],err)
                if name=="dev":
                    for m in ("projected","combined"):
                        stats = panel[m][kind]
                        failures = stats["errors"]
                        self.assertEqual(accepted,stats["groups"]["calls"]["final"]+
                                         failures["wrong_method"]+failures["method_tie"])
                        self.assertEqual(failures["false_positive"],b["extra"])
                        self.assertAlmostEqual(stats["step_hit"],1-sum(failures.values())/n)

    def test_decision(self):
        d = json.loads((HERE/"results.json").read_bytes())["dev"]
        a,b = [d["binary"][k] for k in ("cross","frozen")]
        tests = d["comparisons"]["projected"]
        self.assertEqual(set(tests),{"frozen","user"})
        expected = a["missed"]<b["missed"] and a["extra"]<=b["extra"]
        expected &= all(t["interval"][0]>0 for t in tests.values())
        self.assertEqual(expected,d["passed"])
        self.assertTrue(expected)
