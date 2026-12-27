"""No SDK needed. Independent arithmetic on the published aggregate measurements."""
import json
from pathlib import Path
from unittest import TestCase


class Panel(TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data = json.loads(Path(__file__).with_name("results.json").read_text())
        cls.n = cls.data["repeats"]

    def test_denominators(self):
        self.assertEqual(self.n, 12)
        self.assertEqual(self.data["measured"], 12*6*2)
        self.assertEqual(self.data["runners"], self.data["measured"]+7)
        self.assertEqual(self.data["withdrawn"], 2)
        a, b = self.data["sizes"]
        self.assertEqual(a, b)
        self.assertGreater(a, 0)
        self.assertEqual(set(self.data["panel"]), {"same", "changed"})
        for key, group in self.data["panel"].items():
            self.assertEqual(set(group), set("NSATMC"))
            for method, records in group.items():
                for part, multiple in (("initial", 1), ("follow", 2)):
                    row = records[part]
                    n = self.n*multiple
                    self.assertEqual(row["total"], n)
                    self.assertEqual(row["missing"]+row["correct"]+row["wrong"], n)
                    if method == "N":
                        self.assertEqual(row["missing"], n)
                    else:
                        self.assertEqual(row["missing"], 0)
                        self.assertEqual(row["correct"], n if key == "same" else n-self.n)
                    for i, count in enumerate((row["correct"], row["wrong"])):
                        x, y, z = (row[t][i] for t in ("actual", "paired", "both"))
                        self.assertTrue(0 <= z <= min(x, y) <= max(x, y) <= count)
                        self.assertLessEqual(x+y-z, count)
                    self.assertEqual(row["actual"][0]-row["both"][0], row["only_self"])
                    self.assertLessEqual(row["both_ms"], row["both"][0])

    def test_costs(self):
        for group in self.data["panel"].values():
            for method, r in group.items():
                self.assertAlmostEqual(r["wall"][0]-r["drain"][0], r["tail"][0])
                self.assertGreaterEqual(min(r["tail"]), 0)
                for key in ("wall", "cpu", "drain"):
                    self.assertGreater(min(r[key]), 0)
                    self.assertAlmostEqual(r[key][0]-group["N"][key][0], r["extra"][key][0])
                    if method in "TMC":
                        base = group[{"T": "A", "M": "T", "C": "S"}[method]]
                        self.assertAlmostEqual(r[key][0]-base[key][0], r["difference"][key][0])
