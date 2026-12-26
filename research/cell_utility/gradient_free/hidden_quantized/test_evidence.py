import json
import unittest

import numpy as np

import hybrid as h
from .. import clinc as c
from . import codec, harness, study


class Evidence(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.trace = json.loads((study.HERE/"results.json").read_bytes())
        cls.prior = json.loads((study.previous.HERE/"results.json").read_bytes())

    def test_inputs_and_bytes(self):
        for file in study.FILES:
            self.assertEqual(c.digest((study.HERE/file).read_bytes()), self.trace["sources"][file])
        self.assertEqual(self.trace["summary"], study.summary(self.trace["records"], self.trace["panels"]))
        for key, record in self.trace["records"].items():
            expected = np.random.default_rng(18900+int(key)).permutation(codec.ARMS).tolist()
            self.assertEqual(record["order"], expected)
            for arm, entries in record["stats"].items():
                for j, trial in enumerate(entries["stages"]):
                    self.assertEqual(trial["traffic"], harness.budget(arm, j))
                    self.assertEqual(trial["n"], self.prior["records"][key]["stats"]["sync_bp"]["stages"][j]["n"])
                    checks = trial["verified"]
                    self.assertEqual(checks["passed"], checks["max_weight"] < 1e-7
                                     and checks["objective"] < 1e-9 and checks["same_selection"])

    def test_bounds_and_stability(self):
        for seed in h.SEEDS:
            for branch in self.trace["records"][str(seed)]["stats"].values():
                for trial in branch["stages"]:
                    numeric = trial["numeric"]
                    self.assertEqual(numeric["indefinite"], numeric["raw_min"] <= -1.)
                    self.assertLessEqual(trial["gram_error"], numeric["gram_bound"]+1e-6)
                    self.assertLessEqual(trial["rhs_error"], numeric["rhs_bound"]+1e-6)
                    self.assertLessEqual(trial["readout_error"], numeric["readout_bound"]+1e-6)
        for phase, pair in enumerate(self.trace["panels"]):
            for tag, panel in pair.items():
                for arm, entry in panel["scores"].items():
                    self.assertAlmostEqual(np.mean(entry["per_seed"]), entry["macro"])
                    self.assertEqual(entry["serial_changes"], 0)
                    self.assertEqual(entry["violations"], 0)
                    self.assertLessEqual(entry["certified"]+entry["original_changes"], panel["rows"]*5)
                    ref = panel["scores"][codec.route(arm)[0]+"_f64"]
                    self.assertEqual(entry["gap_original"], entry["macro"]-ref["macro"])
                    old = self.prior["panels"][phase][tag]["scores"]
                    self.assertEqual(entry["gap_bp"], entry["macro"]-old["sync_bp"]["macro"])
