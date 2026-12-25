from hashlib import sha256
import json
from pathlib import Path
import unittest

import numpy as np

from .. import algebra
from . import study


class Experiment(unittest.TestCase):
    def test_pool_distinct_anchored_sources(self):
        initial = np.zeros(1000, dtype=bool)
        initial[::10] = True
        ids = study.candidates(initial)
        np.testing.assert_array_equal(ids[:100], np.flatnonzero(initial))
        self.assertEqual(len(np.unique(ids)), 512)
        initial[1] = True
        with self.assertRaises(ValueError):
            study.candidates(initial)

    def test_comparison_keeps_multiple_crossovers_and_counts_pair_wins(self):
        batches = []
        for n, sample in ((1, [3, 3, 4]), (2, [1, 2, 2]), (4, [3, 4, 3])):
            times = {m: (sample if m == "rank" else [2.5, 3, 4]) for m in study.METHODS}
            # Compare strict median wins. Ties count as no win.
            summary = {k: algebra.extrema(v) for k, v in times.items()}
            batches.append(dict(size=n, times=dict(samples_ms=times, summary_ms=summary)))
        result = study.comparison(batches)["cached"]
        self.assertEqual(result["changes"], [[1, 2], [2, 4]])
        self.assertEqual(result["rank_wins"], [0, 3, 1])


class Evidence(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data = json.loads((Path(__file__).parent/"results.json").read_bytes())

    def test_sources_and_state(self):
        record = self.data
        for name, digest in record["sources"].items():
            self.assertEqual(sha256((Path(__file__).parent/name).read_bytes()).hexdigest(), digest)
        self.assertEqual((record["basis"], record["train"], record["test"]), (14488, 15000, 4500))
        self.assertEqual(record["state_bytes"], dict(factor=769**2*8, weights=769*150*8,
                                                     gram=769**2*8, rhs=769*150*8))
        self.assertTrue(all(t["num_threads"] == 1 for t in record["environment"]["threads"]))
        self.assertEqual(record["pool_seed"], study.POOL_SEED)
        self.assertEqual(record["seed"], study.SEED)

    def test_benchmark_order_and_costs(self):
        rng = np.random.default_rng(study.SEED)
        self.assertEqual(tuple(row["size"] for row in self.data["batches"]), study.BATCH)
        for row in self.data["batches"]:
            times = row["times"]
            self.assertEqual(times["orders"], [rng.permutation(study.METHODS).tolist() for _ in range(11)])
            for method in study.METHODS:
                samples = times["samples_ms"][method]
                self.assertEqual(len(samples), 11)
                self.assertGreater(min(samples), 0)
                self.assertEqual(times["summary_ms"][method], algebra.extrema(samples))
            self.assertEqual(row["source_bytes"], row["size"]*(769+150)*8)
            self.assertEqual(row["source_moments_bytes"], 769*(769+150)*8)
        self.assertEqual(self.data["comparison"], study.comparison(self.data["batches"]))

    def verify_check(self, check, factor=True):
        expected = (check["normal_relative"] < 1e-8 and check["max_score_error"] < 1e-7
                    and check["max_weight_error"] < 1e-7 and check["different"] == 0)
        self.assertEqual("factor_relative" in check, factor)
        if factor:
            expected = expected and check["factor_relative"] < 1e-8
        self.assertEqual(expected, check["passes"])
        self.assertTrue(check["passes"])

    def test_all_gates(self):
        for row in self.data["batches"]:
            self.assertEqual(set(row["checks"]), set(study.METHODS))
            for method, check in row["checks"].items():
                self.verify_check(check, factor=method != "once")
        stream = self.data["continuous"]
        self.assertEqual(tuple(r["steps"] for r in stream["singles"]), study.BATCH)
        self.assertEqual(tuple(r["round"] for r in stream["cycles"]), study.ROUNDS)
        for row in stream["singles"]:
            self.verify_check(row["check"])
        for row in stream["cycles"]:
            self.verify_check(row["removed"])
            self.verify_check(row["restored"])
