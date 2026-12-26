"""Only aggregate panel arithmetic. No task copies or SDK needed."""
import json
from pathlib import Path
import unittest

from .pricing import METHODS, budget, prices

HERE = Path(__file__).resolve().parent


class CheckPanel(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.current = json.loads((HERE/"results.json").read_text())
        cls.previous = json.loads((HERE.parent/"retain"/"results.json").read_text())
        cls.times = json.loads((HERE/"runtime.json").read_text())

    def test_marginals(self):
        self.assertEqual(self.current["overlap"], self.previous["overlap"])
        self.assertEqual(set(self.current["panels"]), {"large", "small"})
        for key, panel in self.current["panels"].items():
            self.assertEqual(set(panel), {"P3", "R9"})
            for label, policy in panel.items():
                ref = self.previous["panels"][key]
                baseline = ref["arms"][label+"_first"]
                n, s = baseline["tasks"], baseline["local_without_peer"]
                self.assertEqual(policy["threshold"], prices(n, s))
                self.assertEqual(set(policy["methods"]), set(METHODS))
                for method, stats in policy["methods"].items():
                    r = stats["actual"]
                    for k in ("questions", "writes", "checks", "passed", "partial", "requests",
                              "interruptions", "approved", "entered", "denied", "runs", "model_calls"):
                        self.assertEqual(r[k], baseline[k])
                    for k in ("wrong_sequence", "repeated", "assertion_failures", "view_errors", "drift",
                              "state_mismatch", "approval_mismatch", "action_mismatch", "success_mismatch"):
                        self.assertEqual(r[k], 0)
                    self.assertEqual(r["denied"], n)
                    self.assertEqual(r["lease_ended"], n)
                    self.assertEqual(r["approved"], 2*n+r["writes"]+r["checks"])
                    self.assertEqual(r["passed"]+r["refused"]+r["conflict"], n)
                    self.assertEqual(r["requests"], 6*n+r["writes"]+r["checks"])
                    if method in ("first", "two"):
                        prior = label+"_"+method
                        if prior in ref["native"]:
                            self.assertEqual(stats["native"], ref["native"][prior])

    def test_transfer(self):
        for key, panel in self.current["panels"].items():
            for label, policy in panel.items():
                t = policy["threshold"]
                n, s = t["tasks"], t["local"]
                for method, stats in policy["methods"].items():
                    wire, x = stats["native"], stats["actual"]
                    measured = self.times[key][label]["methods"][method]
                    expected = budget(method, n, s)
                    self.assertTrue(stats["matches_budget"])
                    self.assertEqual(wire["total"], expected["wire"])
                    self.assertEqual(wire["processes"], expected["starts"])
                    self.assertEqual(x["peer"], expected["peer"])
                    self.assertEqual(x["loads"], wire["processes"])
                    self.assertEqual(x["peer"], x["peer_removed"])
                    self.assertEqual(x["solo"]+x["peer"], n)
                    self.assertEqual(x["local_kept"]+x["owner_closed"], x["solo"])
                    self.assertEqual(x["local_kept"], s*int(method in ("warm", "hold")))
                    self.assertEqual(x["decisions"], n*int(method in ("warm", "cold", "select")))
                    self.assertEqual(x["covered"], s*int(x["decisions"] > 0))
                    self.assertEqual(x["batches"], 2*n+(n-s)*int(method in ("first", "hold")))
                    self.assertEqual(x["predictions"], x["batches"]+n*int(method == "two"))
                    # Rebuild each direction independently, without the budget function.
                    drops = x["peer_removed"]+x["owner_closed"]
                    self.assertEqual(wire["sent"], 64*x["loads"]+4*x["batches"]+x["predictions"]+drops)
                    self.assertEqual(wire["received"],
                                     x["loads"]+2*x["batches"]+2*x["predictions"]+drops)
                    self.assertEqual(wire["total"], wire["sent"]+wire["received"])
                    self.assertGreater(measured["load_ns"], 0)
                    self.assertLess(measured["load_ns"], measured["service_and_audit_ns"])
                    self.assertEqual(measured["filter_ns"] > 0, x["decisions"] > 0)
