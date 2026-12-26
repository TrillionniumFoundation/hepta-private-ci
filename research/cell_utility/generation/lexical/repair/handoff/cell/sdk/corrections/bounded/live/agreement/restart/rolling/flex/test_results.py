import json
from pathlib import Path
import unittest

from .randomization import review
from .summary import summary


class Recorded(unittest.TestCase):
    def setUp(self):
        self.data = json.loads((Path(__file__).parent/"results.json").read_text())
        self.report = summary(self.data)

    def test_positive_and_null(self):
        rows = self.report["stats"]
        for model in ("DD","student","fixed","oracle_fixed","hand"):
            self.assertEqual((rows[model]["requests"],rows[model]["early"],rows[model]["found"]),
                             (1223,290,290))
        for model in ("withdrawal","opposite","SS","swapped"):
            self.assertEqual((rows[model]["requests"],rows[model]["early"],rows[model]["found"]),
                             (1346,167,290))
        self.assertEqual(rows["withdrawal"]["bytes"]-rows["student"]["bytes"],12915)
        self.assertEqual(self.report["service_only"],dict(net=-2166,break_even=None))
        self.assertEqual(self.report["full_training"],dict(net=-181811,break_even=None))

    def test_exhaustive_zero_and_withdrawal(self):
        for fold in self.data["folds"]:
            observed = fold["service"]["audit"]["opportunities"]
            self.assertEqual(set(observed), {"first","E-D","E--"})
            self.assertEqual(fold["training"]["counts"]["PD"],[0,0])
            self.assertEqual(fold["training"]["counts"]["PS"],[0,0])
            rows = fold["service"]["results"]
            self.assertEqual(rows["withdraw"]["usage"]["fallback"], rows["student"]["usage"]["selected"])
            self.assertEqual(rows["withdraw"]["usage"]["revocations"],1)
        check = review(self.data)
        self.assertEqual([v["rational"] for v in check["by_source"]], [[0,1],[0,1]])
        self.assertEqual(check["expected_saved"],0.0)
