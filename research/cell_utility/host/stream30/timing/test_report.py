"""Arithmetic checks over aggregate measurements. No SDK or Runner required."""
from itertools import product
import json
from pathlib import Path
from unittest import TestCase


class Report(TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data = json.loads(Path(__file__).with_name("results.json").read_text())

    def test_equal_panels(self):
        d = self.data
        n = d["repeats"]
        self.assertEqual(n, 8)
        self.assertEqual(d["measured"], 2*4*4*n)
        self.assertEqual(d["runners"], d["measured"]+5)
        self.assertEqual(d["withdrawn"], 2)
        self.assertEqual(set(d["panel"]), {"same", "changed"})
        expected = {a+b for a, b in product("PKGL", "NEBR")}
        for group in d["panel"].values():
            self.assertEqual(set(group), expected)
            for (pace, path), trial in group.items():
                self.assertEqual(trial["packets"], n*{"E": 7, "R": 3, "B": 3, "N": 0}[path])
                for label, count in (("initial", n), ("follow", 2*n)):
                    row = trial[label]
                    self.assertEqual(row["total"], count)
                    self.assertEqual(row["missing"]+row["correct"]+row["wrong"], count)
                    self.assertEqual("hook" in row, pace in "KG")
                    for key in ("dispatch", "compute", "output", "function", "hook"):
                        if key not in row:
                            self.assertEqual(key, "hook")
                            continue
                        total, early, error, no_hint, late = row[key]
                        self.assertEqual(total, n if key == "function" else count)
                        self.assertEqual(total, early+error+no_hint+late)
                        self.assertLessEqual(early, row["correct"])
                        self.assertLessEqual(error, row["wrong"])
                        if path == "N":
                            self.assertEqual(no_hint, total)
                    self.assertLessEqual(row["ahead_ms"], row["dispatch"][1])
                    for i in (1, 2):
                        if pace in "KG":
                            self.assertLessEqual(row["hook"][i], row["dispatch"][i])
                        self.assertLessEqual(row["dispatch"][i], row["compute"][i])
                        self.assertLessEqual(row["compute"][i], row["output"][i])

    def test_cost_means(self):
        for group in self.data["panel"].values():
            for (pace, path), trial in group.items():
                self.assertEqual("wait" in trial, pace in "GL")
                self.assertEqual("timeout" in trial, pace == "G")
                for key in ("wall", "cpu"):
                    self.assertGreater(min(trial[key]), 0)
                    self.assertAlmostEqual(trial[key][0]-group[pace+"N"][key][0],
                                           trial["versus_N"][key][0])
                    if pace in "GL":
                        base = group[{"G": "K", "L": "P"}[pace]+path]
                        self.assertAlmostEqual(trial[key][0]-base[key][0],
                                               trial["versus_control"][key][0])
