"""Cost and coverage identities computed from the two already used panels."""
from collections import Counter
import json
from pathlib import Path
import unittest

HERE = Path(__file__).resolve().parent


class CheckTotals(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.report = json.loads((HERE/"results.json").read_text())
        cls.old = json.loads((HERE.parent/"accounting"/"results.json").read_text())

    def test_budget(self):
        self.assertEqual(self.report["overlap"], self.old["overlap"])
        for panel, p in self.report["panels"].items():
            n = self.old["panels"][panel]["summary"]["slots"]
            for method, x in p["arms"].items():
                _, mode = method.split("_")
                self.assertEqual(x["tasks"], n)
                self.assertEqual(x["runs"], 2*n)
                self.assertEqual(x["entered"], x["approved"])
                self.assertEqual(x["approved"], 2*n+x["writes"]+x["checks"])
                self.assertEqual(x["interruptions"], x["approved"]+n)
                self.assertEqual(x["model_calls"], x["interruptions"]+2*n)
                self.assertEqual(x["audit_questions"], 6*n)
                self.assertEqual(x["questions"], n*(6+dict(six=6, one=1).get(mode, 0)))
                self.assertEqual(x["requests"], x["questions"]+x["writes"]+x["checks"])
                self.assertEqual(x["passed"]+x["partial"], n)
                self.assertEqual(x["partial"], x["conflict"]+x["no_consensus"])
                self.assertEqual(x["incomplete_requests"], x["partial"]*(1+x["questions"]//n))
                for k in ("repeated", "assertion_failures", "drift", "wrong_sequence", "view_mismatch"):
                    self.assertEqual(x[k], 0)
                wire = p["native"][method]
                solo = x["local_without_peer"]
                expected = 0 if method == "rule_zero" else (
                    159*n-9*solo if mode == "first" else (88 if mode == "two" else 85)*n)
                self.assertEqual(wire["total"], expected)
                self.assertEqual(wire["total"], wire["sent"]+wire["received"])
                self.assertEqual(wire["processes"], n*int(method != "rule_zero")*(1+int(mode == "first")))

    def test_transition(self):
        for panel, p in self.report["panels"].items():
            refs = self.old["panels"][panel]["summary"]["lanes"]
            arms = p["arms"]
            for key, raw in p["transition"].items():
                # The scorer uses sparse Counter output. Zero crossings are omitted.
                geom = Counter(raw)
                n = refs[key+"_local"]["tasks"]
                self.assertEqual(sum(geom[k] for k in ("both", "loss", "gain", "neither")), n)
                self.assertEqual(geom["both"]+geom["loss"], refs[key+"_local"]["passed"])
                self.assertEqual(geom["both"]+geom["gain"], arms[key+"_six"]["passed"])
                self.assertEqual(geom["both"]+geom["loss"], arms[key+"_first"]["local_without_peer"])
                self.assertEqual(arms[key+"_first"]["passed"], n-geom["neither"])
                for k in ("preflight_mismatch", "six_mismatch", "union_mismatch", "different_states"):
                    self.assertEqual(raw[k], 0)
                for k in ("requests", "passed", "partial", "approved", "model_calls"):
                    self.assertEqual(arms[key+"_six"][k], refs[key+"_withdraw"][k])
            for pair, x in p["pairs"].items():
                left, right = [arms[k] for k in pair.split("-")]
                self.assertEqual(left["passed"], x["both"]+x["only_left"])
                self.assertEqual(right["passed"], x["both"]+x["only_right"])
                self.assertEqual(left["requests"]-right["requests"], x["requests_delta"])
            self.assertEqual(p["pairs"]["P3_first-P3_two"]["only_left"], 0)
            self.assertEqual(p["pairs"]["P3_first-P3_two"]["only_right"], 0)
            self.assertEqual(arms["P3_first"]["requests"], arms["P3_two"]["requests"])
            self.assertEqual(arms["R9_first"]["used_joint"], 0)
            for k in ("requests", "writes", "passed"):
                self.assertEqual(arms["R9_first"][k], refs["rule"]["confirmed" if k == "writes" else k])
