import json
import unittest

import numpy as np

import hybrid as h
from .. import clinc as c
from . import harness, hermite as e, study


class Evidence(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data = json.loads((study.HERE/"results.json").read_bytes())
        cls.old = json.loads((study.previous.HERE/"results.json").read_bytes())

    def test_trace_and_summary(self):
        for key in study.FILES:
            self.assertEqual(c.digest((study.HERE/key).read_bytes()), self.data["sources"][key])
        self.assertEqual(study.summary(self.data["records"], self.data["panels"]), self.data["summary"])
        for seed in h.SEEDS:
            record = self.data["records"][str(seed)]
            self.assertEqual(record["order"], np.random.default_rng(18800+seed).permutation(e.ARMS).tolist())
            for name, trial in record["stats"].items():
                for j, row in enumerate(trial["stages"]):
                    self.assertEqual(harness.budget(name, j), row["traffic"])
                    if name not in (*e.BP, "normal_delta"):
                        self.assertEqual(row["traffic"]["exchanges"], 1)
                    self.assertEqual(row["passed"], row["same_choice"] and row["max_parameter"] < 1e-7
                                     and row["objective"] < 1e-9)
                    self.assertEqual(row["n"], self.old["records"][str(seed)]["stats"]["normal_delta"]["stages"][j]["rows"])
                    if "candidates" in row:
                        self.assertEqual(row["loss"], min(row["candidates"]))

    def test_spectral_and_selection_diagnostics(self):
        for run in self.data["records"].values():
            for t, audit in enumerate(run["diagnostic"]):
                items = audit["candidates"]
                self.assertEqual(len(items), 12)
                for item in items:
                    self.assertGreaterEqual(item["tail"], 0.)
                    self.assertGreater(item["min_eigen"], -1e-9)
                    self.assertGreaterEqual(item["actual"]+1e-9, item["fitted_head"])
                for field, value in (("estimate", "chosen"), ("fitted_head", "true_head_choice"),
                                     ("actual", "best_actual")):
                    self.assertEqual(audit[value], np.argmin([c[field] for c in items]))
                selected = items[audit["chosen"]]
                tested = run["stats"]["hermite_delta"]["stages"][t]
                self.assertAlmostEqual(selected["actual"], tested["actual"], places=9)
                self.assertAlmostEqual(selected["estimate"], tested["loss"], places=9)

    def test_panels_and_prior_baselines(self):
        for stage, pair in enumerate(self.data["panels"]):
            for label, panel in pair.items():
                scores = panel["scores"]
                for field in ("normal_delta", "linear_delta"):
                    prior = self.old["panels"][stage][label]["scores"][field]
                    self.assertEqual(scores[field]["by_seed"], prior["by_seed"])
                for item in scores.values():
                    self.assertAlmostEqual(np.mean(item["by_seed"]), item["macro"])
                    for name in ("normal_delta", "linear_delta", "sync_bp"):
                        self.assertEqual(item["gap_"+name], item["macro"]-scores[name]["macro"])
