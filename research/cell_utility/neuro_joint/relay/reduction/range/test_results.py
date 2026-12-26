import json
from unittest import TestCase

from .lock import HERE
from .scoring import checks


class RangeRecord(TestCase):
    @classmethod
    def setUpClass(cls):
        cls.f = json.loads((HERE/"frozen.json").read_text())
        cls.r = json.loads((HERE/"results.json").read_text())

    def test_reference(self):
        old = json.loads((HERE.parent/"results.json").read_text())
        self.assertEqual(old["corpus"],self.r["corpus"])
        self.assertEqual(self.f["previous"],self.r["previous"])
        self.assertEqual(old["stamp"],self.r["previous"])
        for seed,report in self.r["seeds"].items():
            self.assertEqual(report["scores"]["clipped"],old["seeds"][seed]["scores"]["q8"])

    def test_escapes(self):
        n = self.r["corpus"]["steps"]
        for report in self.r["seeds"].values():
            for name,record in report["diagnostics"].items():
                extra = 4*record["clipped_coordinates"] if name=="escape" else 0
                self.assertEqual(record["payload"],35*n+extra)
                self.assertLessEqual(record["error"]["maximum"],record["radius"]["maximum"]+1e-12)
                self.assertLessEqual(record["radius"]["maximum"],record["analytic"]+1e-12)
                self.assertAlmostEqual(record["bytes_per_row"]["mean"],record["payload"]/n)

    def test_gates(self):
        self.assertEqual(self.r["gates"],checks(self.r["seeds"],self.r["paired"]))
        a = self.r["aggregate"]
        for k,refs in self.r["paired"].items():
            for name,diff in refs.items():
                self.assertAlmostEqual(a[k]["brier"]-a[name]["brier"],diff["brier"][0])
