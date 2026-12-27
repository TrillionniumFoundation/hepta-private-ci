from unittest import TestCase
import json
from fractions import Fraction as F
from .run import HERE,lock


class Results(TestCase):
    def test_counts(self):
        obj = json.loads((HERE/"results.json").read_bytes())
        self.assertEqual(obj["source"],lock())
        old = json.loads((HERE.parent/"direct_cancel_delivery/selection.json").read_bytes())["choice"]
        self.assertEqual(obj["prior"],old["commitment"])
        groups = obj["evaluation"]["groups"]
        allrows = groups["combined"]["total"]
        self.assertEqual(allrows["offers"],old["cases"])
        self.assertEqual(allrows["accept"],old["approved"]["exact"])
        self.assertEqual(allrows["coarse"],old["approved"]["native"])
        for metric in ("offers","accept","fee","coarse","coarse_missed","coarse_extra","interval_unknown"):
            for names in (("all","unseen"),("free","paid"),("service_0","service_1","service_2")):
                self.assertEqual(allrows[metric],sum(groups[name]["total"][metric] for name in names))
        for entry in groups.values():
            v = entry["total"]
            margin = entry["margin"]
            self.assertLessEqual(F(margin["minimum"]),F(margin["median"]))
            self.assertGreater(F(margin["minimum"]),0)
            self.assertGreaterEqual(F(margin["maximum"]),F(margin["median"]))
            for limit,row in entry["widths"].items():
                self.assertEqual(row.get("interval",0)+row.get("fallback",0)+row.get("unresolved",0),v["offers"])
                self.assertEqual(row["reserve"]+row["missed"],v["accept"])
                self.assertLessEqual(row["missed"],row["direct_missed"])
                if int(limit)>=v["exact_peak"]:
                    self.assertEqual(row["direct"],v["offers"])
                    self.assertEqual(row["price"],v["fee"])
