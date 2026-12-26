import json
from unittest import TestCase

from .lock import FLOOR,HERE
from .scoring import POLICIES,RATES,gates


class Report(TestCase):
    def test_report(self):
        trial = json.loads((HERE/"results.json").read_text())
        old = json.loads((FLOOR/"results.json").read_text())
        self.assertEqual(trial["gates"],gates(trial["seeds"]))
        for s,panels in trial["seeds"].items():
            self.assertEqual(trial["baseline"][s]["40"],old["seeds"][s]["spread"]["40"]["real"])
            self.assertEqual(trial["baseline"][s]["35"]["accepted"],0)
            for name,group in panels.items():
                audit = group["audit"]
                self.assertEqual(sorted(audit["width"]),[5,5,5,6,6])
                self.assertLessEqual(audit["signed"]["initial"],audit["ordinary"]["initial"])
                for k in POLICIES:
                    for q in RATES:
                        row = group[k][str(q)]
                        self.assertEqual(row["first"],audit[k]["initial"])
                        self.assertEqual(row["debit"],28*row["steps"]+row["requests"]+row["status"]+
                                         35*row["refined"]+280*row["exact"])
                        self.assertLessEqual(row["peak_per_row"],q)
                        self.assertEqual(row["secured"],row["first"]-row["abstain"])
                        self.assertGreaterEqual(row["secured"],row["floor"])
                        self.assertEqual(sum(row["waves"]),row["batches"])
                        if name=="real":
                            self.assertEqual(row["abstain"],sum(x["abstain"] for x in row["classes"].values()))
                        if name=="ties":
                            self.assertEqual(row["secured"],row["floor"])
                            self.assertEqual(row["secured"],row["exact"])
