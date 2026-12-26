import json
from unittest import TestCase

from .lock import HERE,PREVIOUS
from .scoring import RATES,gates


class SplitReport(TestCase):
    def test_totals(self):
        outcome = json.loads((HERE/"results.json").read_text())
        old = json.loads((PREVIOUS/"results.json").read_text())
        self.assertEqual(outcome["gates"],gates(outcome["seeds"],old))
        for s,group in outcome["seeds"].items():
            for name,panel in group.items():
                audit = panel["audit"]
                for q in RATES:
                    row = panel["rates"][str(q)]
                    previous = old["seeds"][s][name]["signed"][str(q)]
                    self.assertEqual(row["first"],previous["first"])
                    self.assertEqual(audit["ranks"],35*row["steps"])
                    self.assertEqual(row["debit"],28*row["steps"]+row["requests"]+row["status"]+
                                     14*row["refined"]+28*row["low"]+280*row["exact"])
                    self.assertLessEqual(row["peak_per_row"],q)
                    self.assertEqual(row["secured"],row["first"]-row["abstain"])
                    self.assertGreaterEqual(row["secured"],row["floor"])
                    self.assertEqual(sum(row["waves"]),row["batches"])
                    self.assertLessEqual(row["low"],row["after_high"])
                    if name=="real":
                        self.assertEqual(row["abstain"],sum(x["abstain"] for x in row["classes"].values()))
                    if name=="ties":
                        self.assertEqual(row["secured"],row["floor"])
                        self.assertEqual(row["secured"],row["exact"])
