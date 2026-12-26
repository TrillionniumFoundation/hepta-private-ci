"""Audit the trained model, source weighting, controls and the Brier identities."""
import json
import unittest

import numpy as np

from .fit import HERE, program
from .records import K, SEED, SPLITS, TASKS
from .scoring import ARMS, DRAWS, PRIMARY


class Results(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.train = json.loads((HERE/"training.json").read_text())
        cls.results = json.loads((HERE/"results.json").read_text())

    def test_archives(self):
        self.assertEqual(self.train["program"], program())
        self.assertEqual(self.train["archive"], self.results["archive"])
        self.assertEqual(self.train["tasks"], list(TASKS))
        self.assertEqual(self.train["metadata"]["services"], K)
        self.assertEqual(sum(self.train["folds"]["folds"]), 16142)
        self.assertEqual(self.results["draws"], DRAWS)

    def test_coverage(self):
        for split, panel in self.results["panels"].items():
            tables, summary = panel["tables"], panel["metadata"]
            self.assertEqual(summary["dialogues"], 4201 if split == "test" else 2482)
            for phase in ("stable", "switch"):
                known = tables[phase+"_known"]["coverage"]
                novel = tables[phase+"_novel"]["coverage"]
                self.assertEqual(known["steps"]+novel["steps"], summary[phase])
                sub = [tables[phase+"_known_"+k]["coverage"] for k in ("early", "late")]
                self.assertEqual(sum(r["steps"] for r in sub), known["steps"])
            for row in tables.values():
                c = row["coverage"]
                self.assertEqual(c["sources"]+c["discarded"], c["services"])
                self.assertTrue(all(n >= 20 for n in c["service_dialogues"]))
                self.assertGreaterEqual(c["steps"], c["covered_steps"])
                self.assertEqual(bool(c["sources"]), "tasks" in row)

    def test_loss_accounting(self):
        for panel in self.results["panels"].values():
            for key, row in panel["tables"].items():
                for task in row.get("tasks", {}).values():
                    b = task["brier"]
                    self.assertEqual(set(b), set(ARMS))
                    self.assertTrue(all(0 <= x <= 1 for x in b.values()))
                    for arm, x in task["comparisons"].items():
                        self.assertAlmostEqual(x["gain"], b["pooled"]-b[arm])
                        self.assertAlmostEqual(x["gain"], x["alignment"]-x["square"])
                        self.assertAlmostEqual(x["gain"], np.mean(x["by_source"]))
                    self.assertAlmostEqual(task["matched_gain_contribution"]+task["mismatch_gain_contribution"],
                                           task["comparisons"]["anonymous"]["gain"])
                    if key.endswith("_novel"):
                        self.assertEqual(task["route_match"], 0.)
                        self.assertEqual(b["visible"], b["pooled"])
                        self.assertEqual(b["wide_visible"], b["wide_pooled"])

    def test_auxiliary_controls(self):
        for split, panel in self.results["panels"].items():
            for key, row in panel["tables"].items():
                for task in ("positive", "null"):
                    if "tasks" not in row:
                        continue
                    cond = row["tasks"][task]["conditional"]
                    baseline = .25 if task == "null" or key.endswith("_novel") else .16
                    self.assertTrue(all(x >= baseline-1e-12 for x in cond.values()))
                    if key in self.results["controls"][split]:
                        self.assertAlmostEqual(cond["pooled"]-cond["visible"],
                                               self.results["controls"][split][key][task])

    def test_bootstrap(self):
        for split, panel in self.results["panels"].items():
            for j, phase in enumerate(("stable_known", "switch_known")):
                row = panel["tables"][phase]
                n = row["coverage"]["sources"]
                rng = np.random.default_rng([SEED, SPLITS.index(split), j*4])
                counts = rng.multinomial(n, np.full(n, 1/n), DRAWS)
                for arm in PRIMARY:
                    m = row["tasks"]["actual"]["comparisons"][arm]
                    gains = np.array(m["by_source"])
                    self.assertEqual(m["wins"], (gains > 0).sum())
                    self.assertAlmostEqual(m["lower"], np.quantile(counts @ gains/n, .05/8))
                    self.assertEqual(self.results["gates"][split][phase][arm],
                                     m["gain"] >= .001 and m["wins"] > n/2 and m["lower"] > 0)
