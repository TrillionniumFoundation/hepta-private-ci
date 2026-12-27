"""Aggregate arithmetic only. No clocks, metadata or SDK imports."""
import json
from pathlib import Path
from unittest import TestCase


class Totals(TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data = json.loads(Path(__file__).with_name("results.json").read_text())

    def test_fixed_denominators(self):
        x = self.data
        self.assertEqual(x["runners"], 206)
        self.assertEqual(x["withdrawn"], 2)
        self.assertEqual(x["measured"], 200)
        self.assertEqual(x["repeats"], 5)
        self.assertEqual(set(x["panel"]), {f"{a}_{b}" for a in ("same", "changed")
                                          for b in (0, 40, 250, 1000)})
        for key, group in x["panel"].items():
            self.assertEqual(set(group), set("NDJPU"))
            for mode, cell in group.items():
                for position, count in (("initial", 5), ("follow", 10)):
                    z = cell[position]
                    self.assertEqual(z["total"], count)
                    self.assertEqual(z["missing"], count if mode in "ND" else 0)
                    self.assertEqual("lag" in z, mode != "N")
                    if mode in "JPU":
                        expected = count if key.startswith("same") else count-5
                        self.assertEqual(z["right"], expected)
                        self.assertLessEqual(z["output"][0], expected)
                        self.assertLessEqual(z["output"][1], count-expected)
                    for d, o in zip(z["dispatch"], z["output"], strict=True):
                        self.assertLessEqual(d, o)
                        self.assertGreaterEqual(d, 0)
                    self.assertLessEqual(sum(z["output"])+z["missing"], count)

    def test_work(self):
        x = self.data
        self.assertEqual(x["bank"]["builds"], 3)
        self.assertEqual(x["bank"].get("unused", 0), 0)
        for key, group in x["panel"].items():
            for mode, cell in group.items():
                w = cell["work"]
                if mode == "N":
                    self.assertFalse(w)
                else:
                    self.assertEqual(w["verified"], 15)
                    self.assertEqual(w["fallback"], 10 if key.startswith("changed") and mode != "D" else 0)
                    if mode != "U":
                        self.assertEqual(w["builds"]-w.get("unused", 0), w["verified"])
                        self.assertEqual(w["builds"], sum(w.get(k, 0) for k in
                                                         ("current", "demand", "future")))
                        self.assertLessEqual(w.get("waste", 0), w["work"])
                        self.assertLessEqual(w.get("waste_cpu", 0), w["work_cpu"])
                    else:
                        self.assertEqual(w.get("builds", 0), 0)
                for t in ("cpu", "wall", "drain"):
                    self.assertAlmostEqual(cell[t][0]-group["N"][t][0],
                                           cell["versus_N"][t][0], places=5)
                    if mode in "JPU":
                        self.assertAlmostEqual(cell[t][0]-group["D"][t][0],
                                               cell["versus_D"][t][0], places=5)
