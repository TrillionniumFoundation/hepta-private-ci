import json
from unittest import TestCase
from .run import HERE,lock


class Test(TestCase):
    def test_results(self):
        obj = json.loads((HERE/"results.json").read_bytes())
        self.assertEqual(obj["source"],lock())
        old = json.loads((HERE.parent/"direct_cancel_suffix/results.json").read_bytes())
        for k in ("training","setup","audit"):
            self.assertEqual(obj[k],old[k])
        for k,report in obj["results"].items():
            ref = old["results"][k]
            self.assertEqual(report["tasks"],ref["tasks"])
            self.assertEqual(report["low"],ref["low"])
            self.assertLessEqual(report["low"],report["high"])
            self.assertLessEqual(report["high"],ref["high"])
            for p,r in report["prices"].items():
                self.assertEqual(r["prior"],ref["totals"][p]["upper"])
                self.assertEqual(r["single"],ref["totals"][p]["single"])
                self.assertEqual(r["delta"],r["sharp"]-ref["totals"][p]["static"])
                self.assertTrue(r["single"]<=r["sharp"]<=r["weight"]<=r["prior"])
