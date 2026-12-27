import json
import unittest
from fractions import Fraction as F
from .run import HERE,lock


class Results(unittest.TestCase):
    def test_fees(self):
        obj = json.loads((HERE/"results.json").read_bytes())
        ev = obj.pop("evaluation")
        self.assertEqual(obj,json.loads((HERE/"selection.json").read_bytes()))
        self.assertEqual(obj["source"],lock())
        old = json.loads((HERE.parent/"direct_cancel_gate/results.json").read_bytes())["evaluation"]
        self.assertEqual(ev["audit"],old["audit"])
        self.assertEqual(obj["choice"]["binding"]["hia"]["python_emitter_used"],False)
        counts = {name:0 for name in obj["choice"]["approved"]}
        cases = 0
        for key,panel in ev["panels"].items():
            for code,row in panel["rows"].items():
                price,extra,rho,mode = code.split("+")
                ref = old["panels"][key][price+"+"+extra]
                d = dict(zip(panel["columns"],row,strict=True))
                self.assertEqual(d["count"],ref["common"]["chances"])
                self.assertEqual(d["reliable/buy"],ref["policies"]["gate"]["buy"])
                if rho=="16":
                    for name in ("exact","reliable"):
                        self.assertEqual(d[name+"/buy"],ref["policies"]["gate"]["buy"])
                        self.assertEqual(d[name+"/gain"],ref["policies"]["gate"]["expected"])
                        self.assertEqual(d[name+"/bound"],ref["policies"]["gate"]["floor"])
                for name in counts:
                    buy = d[name+"/buy"]
                    self.assertLessEqual(buy,d["count"])
                    self.assertEqual(d[name+"/fee"],buy*(F(price)+F(extra))*10**12)
                    self.assertGreaterEqual(d[name+"/gain"],d[name+"/bound"])
                    if name!="reliable":
                        self.assertLessEqual(buy,d["count"]-d["blocked"])
                        self.assertEqual(d[name+"/negative"]+d[name+"/at_risk"],0)
                    if key in ("all","unseen"):
                        counts[name] += buy
                if key in ("all","unseen"):
                    cases += d["count"]
        self.assertEqual(cases,obj["choice"]["cases"])
        self.assertEqual(counts,obj["choice"]["approved"])
