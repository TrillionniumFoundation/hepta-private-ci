"""NumPy/source admission regressions; no real model forward is performed."""

import argparse
import hashlib
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

import numpy as np

from calibration_forward import (HERE, SOURCE_NAMES, SPLITS, load_calibration_inputs,
    load_candidates, load_pinned_runtime, prediction_diagnostics, score_panel, sha,
    validate_candidate, validate_split)


def split_fixture(offset=0):
    contexts = (np.arange(12).reshape(3, 4) + offset) % 7
    contexts = contexts.astype("<i8")
    labels = np.array([2, 4, 6], dtype="<i8")
    row_ids = [hashlib.sha256(a.tobytes() + np.asarray([b], dtype="<i8").tobytes()).hexdigest() for a, b in zip(contexts, labels)]
    data = {"contexts": contexts, "labels": labels, "positions": np.array([4, 8, 13], dtype="<i8"), "row_ids": np.asarray(row_ids)}
    info = {"rows": 3, "start": 0, "end": 14, "row_ids_sha256": hashlib.sha256(("\n".join(row_ids) + "\n").encode()).hexdigest()}
    return data, info


class ForwardAdmissionTest(unittest.TestCase):
    def test_context_label_and_position_identities(self):
        data, info = split_fixture()
        validated = validate_split(data, info, vocabulary=7, context=4)
        np.testing.assert_array_equal(validated["contexts"], data["contexts"])
        changed = dict(data, labels=data["labels"].copy())
        changed["labels"][0] = 1
        with self.assertRaisesRegex(ValueError, "row identities"):
            validate_split(changed, info, 7, 4)
        with self.assertRaisesRegex(ValueError, "positions"):
            validate_split(dict(data, positions=np.array([4, 9, 13], dtype="<i8")), info, 7, 4)

    def test_only_two_calibration_npz_files_are_opened(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            protocol = {"vocabulary": 7, "context": 4, "original_profile": "synthetic", "original_protocol_blob": "synthetic", "calibration_splits": {}}
            manifest = {"profile": "synthetic", "protocol_blob": "synthetic", "splits": {"adaptation_test": {"file": "FORBIDDEN.npz"}}}
            for index, name in enumerate(SPLITS):
                data, info = split_fixture(index)
                path = root / (name + ".npz")
                np.savez(path, **data)
                info.update(file=path.name, sha256=sha(path))
                manifest["splits"][name] = info
                protocol["calibration_splits"][name] = {"rows": 3, "sha256": sha(path)}
            (root / "FORBIDDEN.npz").write_bytes(b"must never be read")
            manifest_path = root / "INPUT_MANIFEST.json"
            manifest_path.write_text(json.dumps(manifest))
            protocol["input_manifest_sha256"] = sha(manifest_path)
            opened = []
            original_load = np.load
            def watched_load(path, **kwargs):
                opened.append(Path(path).name)
                return original_load(path, **kwargs)
            with patch("calibration_forward.np.load", side_effect=watched_load):
                result = load_calibration_inputs(root, protocol, {})
            self.assertEqual(set(result), set(SPLITS))
            self.assertEqual(opened, [name + ".npz" for name in SPLITS])

    def test_candidate_and_receipt_identity_checks(self):
        protocol = json.loads((HERE / "PROTOCOL.json").read_text())
        protocol.update(features=2, writable_classes=2, vocabulary=3)
        good = {"classes": np.array([0, 2], dtype=np.int64), "delta": np.zeros((2, 2))}
        validate_candidate(good, protocol)
        with self.assertRaisesRegex(ValueError, "class order"):
            validate_candidate(dict(good, classes=np.array([2, 0])), protocol)
        with self.assertRaisesRegex(ValueError, "delta schema"):
            validate_candidate(dict(good, delta=np.zeros((2, 2), dtype=np.float32)), protocol)
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            receipt = {"protocol_id": protocol["ray_protocol_id"], "complete": True,
                       "winner_selected": False, "final_data_loaded": False, "fresh_holdout_claim": False,
                       "source_sha256": protocol["ray_source_sha256"].copy(),
                       "input_identities": {key: {"sha256": value} for key, value in protocol["ray_input_sha256"].items()},
                       "proposals": {}}
            for name in protocol["proposal_order"]:
                path = root / (name + "_RAY_CANDIDATE.npz")
                np.savez(path, **good)
                receipt["proposals"][name] = {"numerical_solve_completed": True,
                    "candidate_artifact": {"filename": path.name, "sha256": sha(path),
                        "file_bytes": path.stat().st_size, "exact_npz_readback_verified": True}}
                protocol["candidate_artifacts"][name] = {"sha256": sha(path), "file_bytes": path.stat().st_size}
            path = root / "RESULT.json"
            path.write_text(json.dumps(receipt))
            args = argparse.Namespace(ray_result=str(path), ray_result_sha256=sha(path))
            protocol["ray_result_sha256"] = sha(path)
            self.assertEqual(set(load_candidates(args, protocol, {})), set(protocol["proposal_order"]))
            receipt["source_sha256"]["run_cache_ray.py"] = "0" * 64
            path.write_text(json.dumps(receipt))
            args.ray_result_sha256 = sha(path)
            protocol["ray_result_sha256"] = sha(path)
            with self.assertRaisesRegex(ValueError, "source identity"):
                load_candidates(args, protocol, {})

    def test_full_vocabulary_scores_and_pointwise_forward_residual(self):
        parent = np.array([[1.0, 0.2, -1.0], [-0.5, 1.0, 0.4]], dtype=np.float32)
        hidden = np.array([[1.0, 0.0], [0.0, 1.0]], dtype=np.float32)
        classes = np.array([0, 2])
        delta = np.array([[0.1, -0.2], [0.3, 0.4]])
        actual = parent.astype(np.float64)
        actual[:, classes] += hidden @ delta
        actual[1, 1] += 0.015625
        labels = np.array([0, 2])
        metrics, arrays = score_panel(actual, labels, parent, batch=1)
        p0 = np.exp(parent.astype(np.float64)); p0 /= p0.sum(axis=1)[:, None]
        p1 = np.exp(actual); p1 /= p1.sum(axis=1)[:, None]
        self.assertAlmostEqual(metrics["nll"], float(-np.log(p1[np.arange(2), labels]).mean()), places=14)
        self.assertAlmostEqual(metrics["kl_parent_to_candidate_mean"], float(np.sum(p0 * np.log(p0 / p1), axis=1).mean()), places=14)
        self.assertAlmostEqual(metrics["kl_candidate_to_parent_mean"], float(np.sum(p1 * np.log(p1 / p0), axis=1).mean()), places=14)
        self.assertEqual(len(arrays["nll"]), 2)
        diagnostics = prediction_diagnostics(hidden, parent, hidden.copy(), actual, delta, classes, 1)
        self.assertTrue(diagnostics["parent_hidden_words_unchanged"])
        self.assertEqual(diagnostics["maximum_actual_vs_affine_prediction_error"], 0.015625)
        self.assertEqual(diagnostics["maximum_unwritable_logit_change"], 0.015625)

    def test_original_runtime_import_uses_verified_source_only(self):
        protocol = json.loads((HERE / "PROTOCOL.json").read_text())
        with tempfile.TemporaryDirectory() as temporary:
            path = Path(temporary) / "SOURCE_FREEZE.json"
            path.write_text(json.dumps({"schema": "pft.calibration-forward.source-freeze.v1",
                "files": {name: sha(HERE / name) for name in SOURCE_NAMES}}))
            args = argparse.Namespace(source_manifest=str(path), source_manifest_sha256=sha(path))
            try:
                runtime = load_pinned_runtime(args, protocol, {})
                self.assertEqual(runtime.PINS["model.safetensors"], protocol["model_sha256"])
                self.assertTrue(callable(runtime.ParentIdentity.install))
                self.assertNotIn("torch", sys.modules)
            finally:
                sys.modules.pop("natural_runtime", None)
                sys.modules.pop("natural_protocol", None)


if __name__ == "__main__":
    unittest.main()

