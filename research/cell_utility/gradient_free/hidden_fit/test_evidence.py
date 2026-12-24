from hashlib import sha256
import json
import unittest

import numpy as np

import hybrid as h
from . import projection as p, study


class HiddenProjectionEvidence(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.summary = json.loads((study.HERE/"results.json").read_bytes())

    def test_digests_and_gates(self):
        for file, recorded in self.summary["sources"].items():
            self.assertEqual(sha256((study.HERE/file).read_bytes()).hexdigest(), recorded)
        self.assertTrue(all(t["num_threads"] == 1 for t in self.summary["threads"]))
        # Canonical JSON sorts string keys, so preserve the original reduction order.
        train = self.summary["training"].copy()
        train["seeds"] = {str(seed): train["seeds"][str(seed)] for seed in h.SEEDS}
        self.assertEqual(study.comparison(train, self.summary["results"]),
                         self.summary["comparison"])

    def test_selection_cost_and_determinism(self):
        trials = self.summary["training"]["seeds"]
        self.assertEqual(set(map(int, trials)), set(h.SEEDS))
        for seed in h.SEEDS:
            run = trials[str(seed)]
            order = np.random.default_rng(16010+seed).permutation(study.METHODS).tolist()
            self.assertEqual(run["order"], order)
            row = run["scores"]["projection"]
            self.assertEqual(len(row["profile"]), 49)
            self.assertTrue(np.all(np.diff(row["profile"]) <= 1e-11))
            self.assertGreater(row["ms"], row["selection_ms"]+row["setup_ms"])
            self.assertGreater(row["min_cluster"], 0)
            pairs = [(i, k) for i in p.ROUNDS for k in p.SCALES]
            self.assertEqual([(v["step"], v["scale"]) for v in row["candidates"]], pairs)
            values = [v["loss"] for v in row["candidates"]]
            self.assertEqual(row["selected"], int(np.argmin(values)))
            self.assertEqual(row["loss"], min(values))

    def test_all_panels_and_original_metrics(self):
        previous = json.loads((study.HERE.parent/"clinc_results.json").read_bytes())
        for tag in ("novel", "known"):
            panel = self.summary["results"][tag]
            self.assertEqual(panel["removed"], previous[tag]["removed"])
            for kind in ("all", "filtered"):
                original = previous[tag][kind]
                self.assertEqual(panel[kind]["rows"], original["rows"])
                self.assertEqual(panel[kind]["intents"], len(original["counts"]))
                metrics = panel[kind]["scores"]
                for key, score in metrics.items():
                    self.assertAlmostEqual(score["macro"], np.mean(score["per_seed"]))
                    self.assertAlmostEqual(score["delta_bp"], score["macro"]-metrics["bp"]["macro"])
                    if key != "projection":
                        old = {n: v for n, v in original["scores"][key].items() if n != "by_intent"}
                        self.assertEqual(score, old)

    def test_replay_every_non_time_field(self):
        def strip(value):
            if isinstance(value, dict):
                return {key: strip(v) for key, v in value.items()
                        if key != "ms" and not key.endswith("_ms")}
            if isinstance(value, list):
                return [strip(v) for v in value]
            return value
        replay = json.loads((study.HERE/"repeat.json").read_bytes())
        self.assertEqual(strip(replay), strip(self.summary))
        self.assertTrue(replay["comparison"]["passed"])
