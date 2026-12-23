"""Synthetic checker tests. No official confirmation samples are opened."""

import hashlib
import importlib.util
import json
import os
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path
from unittest.mock import patch

import numpy as np

import analyze_confirmation as analysis
from check_confirmation_data import safe_extract
from check_confirmation_paths import (independent_leaf_expectation,
                                      independent_trace_checks, replay_all_paths)

PARENT = Path(os.environ.get("HEPTA_CONFIRMATION_PARENT", Path(__file__).resolve().parent.parent))
sys.path.insert(0, str(PARENT))
sys.path.insert(0, str(PARENT / "confirmation"))
from confirmation import actual_evaluation, paired_bootstrap, summarize
from test_confirmation import synthetic_generator


def core_module():
    spec = importlib.util.spec_from_file_location("synthetic_audit_core", PARENT / "numpy_model.py")
    core = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(core)
    return core


def fixture(count=17):
    weights, policy = synthetic_generator()
    x = np.zeros((count, 128), dtype=np.float32)
    target = np.zeros((count, 64), dtype=np.float32)
    labels = np.zeros(count, dtype=np.int64)
    choices = {str(seed): dict(policies={"100": policy}, static_route=route, fallback_dynamic=False)
               for seed, route in zip((1103, 2207, 3301), ("TI", "IT", "I"))}
    runs = [actual_evaluation(weights, x, target, labels, policy, choices[str(seed)]["static_route"], seed)
            for seed in (1103, 2207, 3301)]
    actual = {key: np.stack([run[key] for run in runs]) for key in runs[0]}
    return weights, dict(x=x, clean_target=target, label=labels), policy, choices, actual


class AuditTests(unittest.TestCase):
    def test_hash_bound_manifest_and_path_rejection(self):
        with tempfile.TemporaryDirectory() as directory:
            base = Path(directory)
            payload = b"synthetic evidence\n"
            manifest = {"files": {"example.txt": {"bytes": len(payload), "sha256": hashlib.sha256(payload).hexdigest()}}}
            archive = base / "valid.zip"
            with zipfile.ZipFile(archive, "w") as stream:
                stream.writestr("example.txt", payload)
                stream.writestr("FILE_MANIFEST.json", json.dumps(manifest))
            receipt = base / "receipt.json"
            receipt.write_text(json.dumps({"sha256": hashlib.sha256(archive.read_bytes()).hexdigest()}))
            checked = safe_extract(archive, receipt, "sha256", base / "valid_extract")
            self.assertEqual(checked["verified_payload_files"], 1)
            unsafe = base / "unsafe.zip"
            with zipfile.ZipFile(unsafe, "w") as stream:
                stream.writestr("../escape.txt", b"rejected")
            receipt.write_text(json.dumps({"sha256": hashlib.sha256(unsafe.read_bytes()).hexdigest()}))
            with self.assertRaisesRegex(ValueError, "Unsafe"):
                safe_extract(unsafe, receipt, "sha256", base / "unsafe_extract")
            self.assertFalse((base / "escape.txt").exists())

    def test_independent_finite_expectation_has_known_closed_form(self):
        weights, data, policy, _, _ = fixture(4)
        core = core_module()
        tree = core.build_tree(weights, data["x"], width=100)
        for route, expected_cost in ((None, 5992), ("TI", 13920)):
            values, probability = independent_leaf_expectation(tree, data["clean_target"], data["label"], policy, route)
            np.testing.assert_allclose(values["quality"], .075, atol=1e-8)
            np.testing.assert_allclose(values["macs"], expected_cost, atol=.003)
            np.testing.assert_allclose(probability.sum(-1), 1, atol=2e-6)

    def test_independent_ledger_rejects_fee_and_token_tampering(self):
        _, _, _, choices, actual = fixture()
        self.assertEqual(independent_trace_checks(actual, choices)["checked_paths"], 102)
        changed = {key: value.copy() for key, value in actual.items()}
        changed["macs"][0, 0, 0] += 1
        with self.assertRaisesRegex(ValueError, "ledger"):
            independent_trace_checks(changed, choices)
        changed = {key: value.copy() for key, value in actual.items()}
        changed["token"][2, 1, 0] = (int(changed["token"][2, 1, 0]) + 1) % 10
        with self.assertRaisesRegex(ValueError, "preserve token"):
            independent_trace_checks(changed, choices)

    def test_shared_core_replay_checks_every_trace_score(self):
        weights, data, _, choices, actual = fixture()
        core = core_module()
        core.load_weights = lambda _: weights
        checked = replay_all_paths(Path("unused"), core, data, actual, choices)
        self.assertEqual(checked["replayed_paths"], 102)
        self.assertEqual(checked["maximum_image_error"], 0)
        changed = {key: value.copy() for key, value in actual.items()}
        changed["trace_scores"][0, 0, 0, 0, 0] += .01
        with self.assertRaisesRegex(ValueError, "scores"):
            replay_all_paths(Path("unused"), core, data, changed, choices)

    def test_bootstrap_and_summary_reconstruction_rejects_changed_draw(self):
        _, data, _, choices, actual = fixture()
        exact = {name: value.copy() for name, value in actual.items() if name in analysis.METRICS}
        probabilities = np.zeros((3, 2, 17, 5))
        for si in range(3):
            for mode in range(2):
                probabilities[si, mode, np.arange(17), actual["route_code"][si, mode]] = 1
        exact["route_probabilities"] = probabilities
        bootstrap = paired_bootstrap(exact["utility"][:, 0] - exact["utility"][:, 1])
        result = summarize(exact, actual, choices, bootstrap, data["label"])
        completion = dict(status="evaluation_completed", all_rows=17, protocol_sha256=analysis.PROTOCOL_SHA256,
                          source_relation_passed=True, labels_or_results_used_to_fit_or_select=False,
                          primary_mean_gap=result["primary_mean_gap"])
        with tempfile.TemporaryDirectory() as directory, patch.object(analysis, "COUNT", 17):
            root = Path(directory)
            (root / "results.json").write_text(json.dumps(result))
            (root / "completion.json").write_text(json.dumps(completion))
            _, checked = analysis.verify_statistics(root, data, exact, actual, choices, bootstrap)
            self.assertEqual(checked["maximum_replicate_error"], 0)
            wrong = bootstrap.copy()
            wrong[0] += .001
            with self.assertRaisesRegex(ValueError, "bootstrap"):
                analysis.verify_statistics(root, data, exact, actual, choices, wrong)


if __name__ == "__main__":
    unittest.main()
