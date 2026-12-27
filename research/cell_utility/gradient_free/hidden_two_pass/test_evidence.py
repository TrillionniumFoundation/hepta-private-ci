import json
import unittest

import numpy as np

import hybrid as h
from .. import clinc as c
from . import check, harness, moments, study


class TwoPassEvidence(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data = json.loads((study.HERE/"results.json").read_bytes())
        cls.prior = json.loads((study.previous.HERE/"results.json").read_bytes())["stages"]

    def test_sources_and_summary(self):
        for name, expected in self.data["sources"].items():
            self.assertEqual(c.digest((study.HERE/name).read_bytes()), expected)
        self.assertEqual(check.counterexample(), self.data["counterexample"])
        self.assertEqual(study.summarize(self.data["records"], self.data["panels"]), self.data["summary"])

    def test_bytes_orders_and_serial_checks(self):
        for seed in h.SEEDS:
            trial = self.data["records"][str(seed)]
            self.assertEqual(trial["order"], np.random.default_rng(18700+seed).permutation(moments.ARMS).tolist())
            for arm, receipt in trial["stats"].items():
                method, delta = moments.unpack(arm)
                for index, row in enumerate(receipt["stages"]):
                    first, second = harness.budget(arm, index)
                    self.assertEqual((row["first"], row["second"]), (first, second))
                    self.assertEqual(row["bytes"], sum(t[k] for t in (first, second) for k in ("up", "down")))
                    self.assertEqual(first["exchanges"]+second["exchanges"], 1+int(method in moments.BOTH))
                    self.assertEqual(row["cache_bytes"] > 0, delta)
                    self.assertEqual(row["rows"], self.prior[index]["records"][str(seed)]["rows"])
                    self.assertEqual(row["passed"], row["same_choice"] and row["gap"] < 1e-7
                                     and row["objective"] < 1e-9)
                    if method in moments.BOTH:
                        self.assertEqual(row["loss"], min(row["candidates"]))

    def test_stage_baselines_and_metrics(self):
        for stage, tests in enumerate(self.data["panels"]):
            for tag, items in tests.items():
                scores = items["scores"]
                self.assertEqual(scores["full"]["macro"], self.prior[stage]["panels"][tag]["macro"])
                for name, row in scores.items():
                    self.assertAlmostEqual(np.mean(row["by_seed"]), row["macro"])
                    self.assertAlmostEqual(row["macro"]-scores["full"]["macro"], row["delta_full"])
                    if name in moments.ARMS:
                        self.assertEqual(row["serial_changes"], 0)
        for row in self.data["records"].values():
            for entry in row["audit"]:
                self.assertEqual(len(entry["cross"]), 48)
                self.assertEqual(len(entry["drift"]), 49)
                self.assertEqual(entry["drift"][0], 0.)
                self.assertEqual(entry["candidate_losses"]["full"][:3], entry["candidate_losses"]["zero"])
