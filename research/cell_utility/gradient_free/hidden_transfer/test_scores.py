import json
import unittest

import numpy as np

from .. import clinc as c
from . import study


class ScoredTransfer(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.record = json.loads((study.HERE/"results.json").read_bytes())
        cls.freeze = json.loads((study.HERE/"freeze.json").read_bytes())

    def test_gate_and_sample_accounting(self):
        record = self.record
        self.assertEqual(record["training_receipt"], c.digest(c.canonical(self.freeze)))
        self.assertEqual(record["decision"], study.decision(self.freeze["training"], record["results"]))
        rows = record["malformed"]+record["other"]
        for tag, panel in record["results"].items():
            rows += panel["all"]["rows"]
            self.assertEqual(panel["all"]["rows"]-sum(panel["removed"].values()),
                             panel["filtered"]["rows"])
            for section in ("all", "filtered"):
                report = panel[section]
                self.assertEqual(sum(report["counts"]), report["rows"])
                self.assertEqual(sum(report["strata"]), len(panel["intents"]))
                self.assertEqual(report["complete"], min(report["counts"]) > 0)
                if not report["complete"]:
                    self.assertIsNone(report["scores"])
                    continue
                bp = report["scores"]["bp"]["macro"]
                for values in report["scores"].values():
                    self.assertEqual(len(values["by_intent"]), len(panel["intents"]))
                    self.assertAlmostEqual(values["macro"], np.mean(values["per_seed"]))
                    self.assertAlmostEqual(values["macro"], np.mean(values["by_intent"]))
                    self.assertAlmostEqual(values["macro"]-bp, values["delta_bp"])
                    if tag == "novel":
                        self.assertEqual(report["strata"], [1]*10)
                        self.assertAlmostEqual(values["paired_percentiles"][0], values["paired_percentiles"][1])
        self.assertEqual(rows, record["test_rows"])

    def test_train_test_label_separation(self):
        task = self.freeze["identity"]["split"]["groups"]
        held = {label for group in task.values() for label in group["withheld"]}
        all_intents = {label for group in task.values() for label in group["train_counts"]}
        self.assertEqual(set(self.record["results"]["novel"]["intents"]), held)
        self.assertEqual(set(self.record["results"]["known"]["intents"]), all_intents-held)
