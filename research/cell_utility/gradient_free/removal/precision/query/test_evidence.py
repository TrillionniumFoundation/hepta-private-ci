from hashlib import sha256
import json
import unittest

import numpy as np

from ... import algebra
from .. import study as earlier
from . import route, study


class QueryEvidence(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.result = json.loads((study.HERE/"results.json").read_bytes())

    def test_source_validation_and_frozen_reference(self):
        data = self.result
        for file, expected in data["sources"].items():
            self.assertEqual(sha256((study.HERE/file).read_bytes()).hexdigest(), expected)
        prior = json.loads((study.HERE.parent/"results.json").read_bytes())
        for key in ("release", "features", "basis", "train", "test", "classes", "width"):
            self.assertEqual(data[key], prior[key])
        self.assertEqual(tuple(p["step"] for p in data["checkpoints"]), earlier.STEPS)
        study.verify_prior(data["checkpoints"], data["features"])
        self.assertEqual(study.summary(data["checkpoints"]), data["summary"])

    def test_wall_clocks_and_schedule(self):
        timing = self.result["timings"]
        self.assertTrue(timing["exactly_repeated"])
        self.assertTrue(all(t["num_threads"] == 1 for t in self.result["environment"]["threads"]))
        self.assertEqual(timing["seed"], 150514)
        rng = np.random.default_rng(timing["seed"])
        self.assertEqual([rng.permutation(route.MODES).tolist() for _ in range(3)], timing["orders"])
        total = 0.
        for mode in route.MODES:
            samples = timing["samples_ms"][mode]
            self.assertEqual(len(samples), 3)
            walls = [row["wall"] for row in samples]
            self.assertEqual(algebra.extrema(walls), timing["summary_ms"][mode])
            for row in samples:
                self.assertGreater(row["wall"], sum(v for k, v in row.items() if k != "wall"))
                self.assertGreaterEqual(min(row.values()), 0.)
            total += sum(walls)
        self.assertGreater(self.result["experiment_ms"], total)

    def test_all_stage_counts_and_certificates(self):
        for row in self.result["checkpoints"]:
            for mode in route.MODES:
                item = row["modes"][mode]
                pending = self.result["test"]
                served, different = 0, 0
                for key in route.STAGES:
                    if key not in item["stages"]:
                        continue
                    stage = item["stages"][key]
                    self.assertEqual(pending, stage["rows"])
                    pending -= stage["served"]
                    self.assertGreaterEqual(pending, 0)
                    if stage["served"]:
                        receipt = stage["evidence"]
                        self.assertEqual(receipt["rows"], stage["served"])
                        self.assertGreater(receipt["min_slack"], 0.)
                        self.assertLessEqual(receipt["max_radius"], stage["attempted_max_radius"])
                        self.assertLessEqual(receipt["max_ratio"], 1.)
                        self.assertEqual(receipt["outside"], 0)
                        served += receipt["rows"]
                        different += receipt["different"]
                self.assertEqual(item["abstain"], pending)
                self.assertEqual(item["all"]["rows"], served)
                self.assertEqual(item["all"]["different"], different)
                self.assertEqual(different, 0)
                if mode.startswith("query"):
                    self.assertNotIn("full", item["stages"])
                else:
                    self.assertNotIn("direction", item["stages"])
                    self.assertNotIn("second", item["stages"])

    def test_observed_goal_and_preserved_failures(self):
        for key in ("query_i8", "query_f32"):
            data = self.result["summary"][key]
            self.assertEqual((data["max_abstain"], data["max_different"], data["full"]), (0, 0, 0))
            for point in self.result["checkpoints"]:
                item = point["modes"][key]
                self.assertEqual(item["all"]["rows"], 4500)
                self.assertGreaterEqual(item["stages"]["direction"]["rows"], 4)
                self.assertLessEqual(item["stages"]["direction"]["rows"], 10)
                self.assertNotIn("second", item["stages"])
        for key in ("control_i8", "control_f32"):
            data = self.result["summary"][key]
            self.assertEqual((data["max_abstain"], data["max_different"], data["full"]), (6, 0, 12))
