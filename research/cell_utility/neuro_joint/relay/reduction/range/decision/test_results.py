import json
from unittest import TestCase

from .lock import HERE
from .scoring import gates


class DecisionRecord(TestCase):
    @classmethod
    def setUpClass(cls):
        cls.r = json.loads((HERE/"results.json").read_text())

    def test_source(self):
        parent = json.loads((HERE.parent/"results.json").read_text())
        self.assertEqual(self.r["corpus"],parent["corpus"])
        for k,v in self.r["seeds"].items():
            d = parent["seeds"][k]
            self.assertEqual(v["initial"]["disagreements"],d["diagnostics"]["shared"]["flips"])
            self.assertEqual(v["initial"]["brier"],d["scores"]["shared"]["brier"])

    def test_traffic(self):
        n = self.r["corpus"]["steps"]
        for record in self.r["seeds"].values():
            for name in ("interval","coarse"):
                v = record[name]
                self.assertEqual(v["payload"],35*n+287*v["requests"])
                self.assertEqual(v["payload"],v["initial"]+v["reverse"]+v["reply"])
                self.assertEqual(v["bitmap_reverse"],7*((n+7)//8))
                self.assertEqual(v["requests"],sum(x["requested"] for x in v["by_class"]))
                self.assertEqual(v["disagreements"]+v["triggered_misses"],record["initial"]["disagreements"])
        self.assertEqual(self.r["gates"],gates(self.r["seeds"]))
