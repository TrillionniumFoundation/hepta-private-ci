import copy
import json
import unittest

from .audit_short import HERE, audit


class Recompute(unittest.TestCase):
    def setUp(self):
        self.data = json.loads((HERE/"short.json").read_text())
        self.original = json.loads((HERE/"results.json").read_text())
        self.report = audit(self.data,self.original)

    def test_receipt_bytes(self):
        for condition, values in (("prior", [1538,1537,1533,1504,1531]),
                                  ("full", [2307,2304,2307,2274,2301])):
            group = self.report[condition]["transports"]["cached"]
            self.assertEqual([group["applications"][key]["total"] for key in
                              ("L","M","B","fixed","direct")],values)
            self.assertEqual(group["reuse"]["reuse_full"],66 if condition=="prior" else 0)
            self.assertEqual(group["reuse"]["reuse_q"],66 if condition=="prior" else 88)
        self.assertEqual(self.report["full"]["transports"]["original"]["applications"]["B"]["total"],7899)

    def test_actual_effect(self):
        for model, saving in (("L",1),("M",3),("B",-4)):
            values = self.report["effect"][model]
            self.assertEqual(values,dict(vectors=24,changed_score=105,different=24,
                                         corrected=0,lost=0,saved=saving))
            pre,post = [self.report[branch]["metrics"][model] for branch in ("prior","full")]
            self.assertGreater(post["brier_numerator"],pre["brier_numerator"])
        self.assertEqual(self.report["full"]["metrics"]["X"]["wrong"],149)
        self.assertEqual(self.report["prior"]["metrics"]["host"]["absent"],62)

    def test_accounting_and_refusal(self):
        for branch, tries in (("prior",120),("full",144),("check",12)):
            for style in ("original","short","cached"):
                values = self.report[branch]["transports"][style]
                self.assertEqual(sum(i["n"] for i in values["applications"].values()),tries)
                for item in self.data["domains"].values():
                    self.assertEqual(item["check"]["costs"][style]["costs"]["denied_static"]["n"],1)
        damaged = copy.deepcopy(self.data)
        damaged["domains"]["retail"]["full"]["costs"]["short"]["receiver"]["processed"]["sent"] += 1
        with self.assertRaises(ValueError):
            audit(damaged,self.original)
