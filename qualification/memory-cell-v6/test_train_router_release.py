"""Train release integration tests with deterministic encoder/classifier doubles.

Filesystem writes, selection and publication are real. These tests do not
download encoders, fit classifiers or measure model quality.
"""
import contextlib
import hashlib
import importlib.util
import io
import json
from pathlib import Path
import sys
import tempfile
import types
import unittest
from unittest.mock import patch

import numpy as np


class ReleaseTests(unittest.TestCase):
    def run_training(self, root, metrics, ranks, changed_after_load=False):
        def canonical(value):
            return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()

        def digest(value):
            return hashlib.sha256(value).hexdigest()

        def corpus(split):
            return [
                {"id": split + "-known", "text": split + " known", "operation": "read", "language": "en"},
                {"id": split + "-ood", "text": split + " unfamiliar", "operation": "reject", "language": "en"},
            ]

        class Encoder:
            digest = "fixture-encoder"
            identity = {"fixture": True}
            base_bytes = 0
            load_seconds = 0.0
            seconds = 0.0

            def __init__(self, cache):
                self.calls = 0

            def encode(self, texts):
                self.calls += 1
                return np.zeros((len(texts), 2), dtype=np.float32)

        class RouterDouble:
            def __init__(self, encoder, kind, seed, strength):
                self.strength = strength
                self.metric = dict(metrics[strength])

            def fit(self, rows, dense):
                return {"selection": {"selection_key": [ranks[self.strength], 0, 0, 0]}}

            def calibrate(self, rows, dense):
                return [{"fixture": True}]

            def save(self, path):
                path.mkdir()
                raw = canonical({"strength": self.strength, "metrics": self.metric})
                (path / "fixture.json").write_bytes(raw)
                return {"manifest_sha256": digest(raw), "deployment_bytes_excluding_base": len(raw), "base_bytes": 0}

            @classmethod
            def load(cls, path, encoder, expected):
                raw = (path / "fixture.json").read_bytes()
                if digest(raw) != expected:
                    raise ValueError("fixture identity mismatch")
                saved = json.loads(raw)
                model = cls(encoder, "dense", 7, saved["strength"])
                model.metric = saved["metrics"]
                if changed_after_load:
                    model.metric["known_correct_rate"] = 0.123
                return model

            def scores(self, texts, dense):
                return None

            def decisions(self, texts, scores):
                return [
                    {"raw_operation": "read" if text.endswith(" known") else "reject",
                     "operation": "read" if text.endswith(" known") else None,
                     "fixture_metrics": dict(self.metric)}
                    for text in texts
                ]

        modules = {name: types.ModuleType(name) for name in ("v6", "v6.encoder", "v6.router", "v6.training_language")}
        modules["v6"].__path__ = []
        modules["v6.encoder"].MiniLMEncoder = Encoder
        modules["v6.encoder"].canonical = canonical
        modules["v6.encoder"].digest = digest
        modules["v6.router"].KINDS = ("dense",)
        modules["v6.router"].LABELS = ("read", "reject")
        modules["v6.router"].Router = RouterDouble
        modules["v6.router"].measure = lambda rows, decisions: dict(decisions[0]["fixture_metrics"])
        modules["v6.training_language"].corpus = corpus
        spec = importlib.util.spec_from_file_location("router_release_under_test", Path(__file__).with_name("train_router.py"))
        module = importlib.util.module_from_spec(spec)
        with patch.dict(sys.modules, modules):
            spec.loader.exec_module(module)
        with patch.object(module.subprocess, "run", return_value=types.SimpleNamespace(stdout="fixture-commit\n")), \
             patch.object(module.importlib.metadata, "version", return_value="fixture-version"), \
             contextlib.redirect_stdout(io.StringIO()):
            return module.train("unused-fixture-cache", root, [7])

    @staticmethod
    def metric(ood=0.0, wrong=0.0):
        return {"known_correct_rate": 1.0 - wrong, "known_wrong_rate": wrong,
                "ood_acceptance_rate": ood, "language_correct_rates": {"en": 1.0 - wrong}}

    def test_all_ineligible_retains_attempts_without_selection(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder) / "run"
            metrics = {0.5: self.metric(ood=0.06), 2.0: self.metric(wrong=0.03), 8.0: self.metric(ood=0.2, wrong=0.2)}
            with self.assertRaisesRegex(ValueError, "no router candidate meets selection error limits"):
                self.run_training(root, metrics, {0.5: 3, 2.0: 2, 8.0: 1})
            seed = root / "seed-7"
            self.assertFalse((seed / "selected").exists())
            self.assertFalse((seed / "SELECTED.json").exists())
            self.assertFalse((root / "TRAINING.json").exists())
            self.assertEqual(len(json.loads((seed / "CANDIDATES.json").read_bytes())), 3)
            self.assertEqual(json.loads((seed / "SELECTION_FAILED.json").read_bytes()), {
                "schema": "hepta.memory.v6.routing-selection-failure.v1",
                "reason": "no_candidate_meets_selection_error_limits", "candidate_count": 3,
                "limits": {"ood_acceptance_rate": 0.05, "known_wrong_rate": 0.02}, "population_guarantee": False})

    def test_highest_ranked_eligible_wins_and_boundary_is_inclusive(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder) / "run"
            metrics = {0.5: self.metric(ood=0.4), 2.0: self.metric(ood=0.05, wrong=0.02), 8.0: self.metric()}
            result = self.run_training(root, metrics, {0.5: 100, 2.0: 10, 8.0: 1})
            seed = root / "seed-7"
            winner = json.loads((seed / "SELECTED.json").read_bytes())
            self.assertEqual((winner["name"], winner["metrics"]), ("base0-dense-c2", metrics[2.0]))
            self.assertEqual((seed / "selected/fixture.json").read_bytes(), (seed / winner["name"] / "fixture.json").read_bytes())
            self.assertEqual(result["fit_count"], 3)
            self.assertFalse((seed / "SELECTION_FAILED.json").exists())
            with np.load(root / "base0-feature-cache.npz") as features:
                self.assertEqual({name: value.shape for name, value in features.items()}, {"train": (2, 2), "selection": (2, 2)})

    def test_reload_decision_mismatch_cannot_publish_selection(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder) / "run"
            metrics = {value: self.metric() for value in (0.5, 2.0, 8.0)}
            with self.assertRaisesRegex(ValueError, "saved selected model changed decisions"):
                self.run_training(root, metrics, {0.5: 3, 2.0: 2, 8.0: 1}, changed_after_load=True)
            seed = root / "seed-7"
            self.assertFalse((seed / "selected").exists())
            self.assertFalse((seed / "SELECTED.json").exists())
            self.assertEqual(len(json.loads((seed / "CANDIDATES.json").read_bytes())), 3)


if __name__ == "__main__":
    unittest.main()
