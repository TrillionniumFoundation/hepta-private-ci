from unittest import TestCase
import json
from .run import HERE,lock
from ..direct_cancel_suffix.envelope import PRICES


class Test(TestCase):
    def test_records(self):
        data = json.loads((HERE/"results.json").read_bytes())
        self.assertEqual(data["source"],lock())
        previous = json.loads((HERE.parent/"direct_cancel_reach/results.json").read_bytes())
        for k in ("training","setup","audit"):
            self.assertEqual(data[k],previous[k])
        self.assertEqual(set(data["results"]),{"fixed/half/all","reverse/half/all"})
        for name,panel in data["results"].items():
            self.assertEqual(panel["tasks"],688)
            self.assertEqual(panel["receivers"],8)
            for p in PRICES:
                tag = str(p)
                ref = previous["results"][name]["prices"][tag]
                row = panel["prices"][tag]
                self.assertEqual(row["old"],ref["sharp"])
                self.assertEqual(row["single"],ref["single"])
                self.assertEqual(row["static"],ref["static"])
                self.assertTrue(max(row["single"],row["greedy"])<=row["lower"]<=row["upper"]<=min(row["old"],row["affine"]))
                self.assertEqual(row["low_margin"],row["lower"]-row["static"])
                self.assertEqual(row["high_margin"],row["upper"]-row["static"])
                self.assertLessEqual(row["largest_interval"],row["gap"])
                self.assertLessEqual(abs(row["gap"]-row["upper"]+row["lower"]),1)

    def test_fixed_ring_posthoc(self):
        # Extra comparison using an existing independent arm after viewing the path bounds.
        old = json.loads((HERE.parent/"direct_cancel_graph/results.json").read_bytes())
        table = old["evaluation"]["panels"]["all"]
        self.assertEqual(table["tasks"],688)
        price = old["training"]["panels"]["full"]["costs"]["ring"]
        data = json.loads((HERE/"results.json").read_bytes())
        self.assertLess(price["pilot"]+price["refit"],data["training"]["wire"]["full"])
        fixed = (table["metrics"]["dense"]["loss"]-table["metrics"]["ring"]["loss"])*table["tasks"]
        self.assertEqual(fixed,167038155008)
        for panel in data["results"].values():
            # Unit here is 1e−12. Rounded per-task differences err by at most one unit.
            self.assertLess(panel["prices"]["0"]["high_margin"]+1,fixed-table["tasks"])
