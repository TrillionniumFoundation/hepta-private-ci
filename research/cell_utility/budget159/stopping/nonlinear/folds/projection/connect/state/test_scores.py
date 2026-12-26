"""Verify the archived predictions, decisions and clocks without refitting."""
import hashlib
import json
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent


def load(name):
    return json.loads((HERE / name).read_bytes())


class FrozenScores(unittest.TestCase):
    def test_selection(self):
        fit = load("state30.json")
        for record in (fit, load("state30_eval.json")):
            for name, digest in record["pins"].items():
                self.assertEqual(hashlib.sha256((HERE / name).read_bytes()).hexdigest(), digest)
        for domain in ("airline", "retail"):
            folds = fit[domain]["folds"]
            self.assertEqual(len(folds), 5)
            for i, row in enumerate(folds):
                self.assertEqual(row["main"]["width"], 425)
                self.assertLess(row["main"]["error"], 2e-12)
                self.assertEqual(len(set(row["main"]["minus"])), 3)
                b = row["bp"]
                self.assertEqual(b["steps"][b["hits"].index(max(b["hits"]))], b["chosen"])
                for repeat in ("state30_time.json", "state30_repeat.json"):
                    times = load(repeat)[domain]["folds"][i]
                    a = times["main"]
                    self.assertEqual(a["combine"][0]+a["solve"][0], a["training"][0])
                    self.assertLess(a["training"][0], times["bp"]["until"][0])
                    self.assertLessEqual(times["bp"]["until"][0], times["bp"]["all"][0])

    def test_result(self):
        for domain in ("airline", "retail"):
            data = load("state30_eval.json")[domain]
            self.assertEqual(len(data["folds"]), 5)
            self.assertEqual(len(data["sources"]), 4)
            for k, totals in data["all"].items():
                for parts in (data["folds"], data["sources"]):
                    for name, n in totals.items():
                        self.assertEqual(sum(row[k][name] for row in parts), n)
                for item, count in (("steps", "correct"), ("complete", "exact")):
                    self.assertEqual(sum(t[item][k] for t in data["tasks"]), totals[count])
                self.assertEqual(totals["correct"], totals["selected"]+totals["replies"])
                self.assertEqual(totals["tools"], totals["selected"]+totals["missed"]+totals["wrong"])
            old = load("../longer/three_eval.json")[domain]
            for scope, ref in (("reference", old), ("within", data)):
                for name, d in data[scope].items():
                    for field in ("correct", "exact", "selected", "false_call"):
                        self.assertEqual(d[field], data["all"]["main"][field]-ref["all"][name][field])
                    ext = data["sources"][3]["main"]["correct"]-ref["sources"][3][name]["correct"]
                    self.assertEqual(d["external"], ext)
                    self.assertEqual(d["correct"], ext+d["original"])
                    self.assertEqual(d["passes"], min(ext, d["original"], d["correct"])>=0
                                     and min(d["selected"], d["exact"])>0)
            self.assertFalse(data["within"]["independent"]["passes"])
            self.assertEqual(data["passes"], all(d["passes"] for d in
                             [*data["reference"].values(), data["within"]["bp"]]))
            self.assertEqual(data["passes"], domain=="retail")
