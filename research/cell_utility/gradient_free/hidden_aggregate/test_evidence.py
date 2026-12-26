import json
import unittest

import numpy as np

import hybrid as h
from .. import clinc as c
from . import harness, local, study


class AggregateEvidence(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data = json.loads((study.HERE/"results.json").read_bytes())
        cls.history = json.loads((study.previous.HERE/"results.json").read_bytes())

    def test_digests_and_policy(self):
        for key, digest in self.data["sources"].items():
            self.assertEqual(c.digest((study.HERE/key).read_bytes()), digest)
        self.assertTrue(all(self.data["setup"]["rejections"].values()))
        self.assertSetEqual(set(self.data["risk"]["by_seed"]), set(map(str, h.SEEDS)))
        for seed, risk in self.data["risk"]["by_seed"].items():
            for view in risk["guarded"].values():
                self.assertGreaterEqual(view["minimum"], 8)
                self.assertEqual(view["singleton"], 0)
            for cohort in ("guarded", "unrestricted"):
                data = risk[cohort]
                self.assertEqual(data["joined"]["total"], data["local"]["total"])
                self.assertEqual(data["difference"]["total"]+data["reduced"]["total"], data["joined"]["total"])
            for stage in ("joined", "reduced"):
                coverage = self.data[stage]["records"][seed]["coverage"]
                self.assertEqual(coverage["included"], risk["guarded"][stage]["total"])
                self.assertEqual(coverage["included"]+coverage["excluded"], self.data[stage]["rows"])

    def test_summary_counters_and_gates(self):
        for phase, n in (("joined", 4), ("reduced", 3)):
            trial = self.data[phase]
            self.assertEqual(study.summary(trial["records"], trial["panels"]), trial["summary"])
            for name, row in trial["summary"].items():
                if name != "local_bp":
                    self.assertTrue(row["verified"])
                self.assertEqual(row["bytes"], row["outer_bytes"]+row.get("inner_bytes", 0))
            for seed, record in trial["records"].items():
                self.assertEqual(record["order"], np.random.default_rng(18400+int(seed)).permutation(local.METHODS).tolist())
                for name, row in record["stats"].items():
                    for field, value in harness.expected(name, n).items():
                        self.assertEqual(row[field], value)
                    if name != "local_bp":
                        gate = row["verification"]
                        self.assertEqual(gate["passed"], gate["choice"] and gate["objective"] < 1e-9
                                         and gate["parameter"] < 1e-7)
                    if name in ("guarded", "short", "linear"):
                        self.assertEqual(row["n"], record["coverage"]["included"])
                    else:
                        self.assertEqual(row["fit"], row["full_loss"])

    def test_panel_baselines(self):
        for phase in ("joined", "reduced"):
            for label, panel in self.data[phase]["panels"].items():
                old = self.history[phase]["panels"][label]["scores"]
                scores = panel["scores"]
                self.assertEqual(scores["unrestricted"]["changes_static"], 0)
                for method in local.DIRECT:
                    self.assertEqual(scores[method]["macro"], old[method]["macro"])
                for item in scores.values():
                    self.assertAlmostEqual(np.mean(item["by_seed"]), item["macro"])
                    self.assertEqual(item["delta_sync"], item["macro"]-old["sync_bp"]["macro"])
