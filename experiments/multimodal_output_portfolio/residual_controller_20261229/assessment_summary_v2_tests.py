"""Saved-evidence and CLI regressions; never execute the assessed model."""
import copy
import hashlib
import io
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

import numpy as np

import assessment_summary_v2 as reader

REPO = Path(__file__).resolve().parents[3]
EVIDENCE = REPO / "research/cell_system_review_20261229/assessment_summary_v2"
INPUT_HASHES = (
    "fbfb85eb1379689298c6db629995ef82e164575b8a3e0f8d74d6c266f925752b",
    "2398c61d348aac657a02e1d0488d2ba0e7b00c5f7bd3126180efa8fb410a8dbd",
)


class SummaryTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        blobs = [subprocess.check_output(
            ["git", "show", reader.CONTRACT_COMMIT + ":" + reader.PREFIX + name], cwd=REPO)
            for name in ("ASSESSMENT.json", "ACTOR_EVALUATION.npz")]
        if tuple(hashlib.sha256(x).hexdigest() for x in blobs) != INPUT_HASHES:
            raise RuntimeError("frozen test-input identity mismatch")
        cls.saved = json.loads(blobs[0])
        with np.load(io.BytesIO(blobs[1]), allow_pickle=False) as archive:
            cls.saved_arrays = {k: archive[k] for k in ("contexts", reader.RAW, reader.REFINED)}

    def setUp(self):
        self.record = copy.deepcopy(self.saved)
        self.arrays = {k: v.copy() for k, v in self.saved_arrays.items()}

    def result(self):
        return reader.summarize(self.record, self.arrays)

    def fail_target(self, index):
        status = self.record["seeds"][0]["refinement"][index]
        self.assertTrue(status["triggered"])
        status.update(target_passed=False, observed_gap=2e-5)
        self.arrays[reader.REFINED][0, index] = 2e-5
        if index < reader.HELDOUT:
            self.record["seeds"][0]["refinement_target_failures"] = 1

    def invoke(self, directory):
        assessment, actor, output = (directory / name for name in ("input.json", "input.npz", "output"))
        assessment.write_text(json.dumps(self.record, allow_nan=False))
        np.savez_compressed(actor, **self.arrays)
        process = subprocess.run(
            [sys.executable, "-B", reader.__file__, "--assessment", str(assessment),
             "--actor-evaluation", str(actor), "--output-dir", str(output)],
            cwd=REPO, capture_output=True, text=True, check=False)
        return process, output, assessment, actor

    def test_actual_frozen_117_passed_31_untriggered(self):
        result = self.result()
        keys = ("items", "triggered", "untriggered", "target_passed", "target_failed",
                "verdict", "all_triggered_refinement_targets_passed")
        observed = {name: tuple(result[name][k] for k in keys)
                    for name in ("heldout", "known_regression", "combined")}
        self.assertEqual(observed, {
            "heldout": (144, 113, 31, 113, 0, "passed", True),
            "known_regression": (4, 4, 0, 4, 0, "passed", True),
            "combined": (148, 117, 31, 117, 0, "passed", True),
        })
        self.assertTrue(result["all_triggered_refinement_targets_passed"])
        self.assertFalse(result["source_all_raw_primary_gates_passed"])

    def test_known_regression_is_the_only_failure(self):
        self.fail_target(36)
        result = self.result()
        self.assertTrue(result["source_v1_heldout_only_flag"])
        self.assertTrue(result["heldout"]["all_triggered_refinement_targets_passed"])
        self.assertEqual(result["known_regression"]["failed_items"],
                         [{"seed": 291201, "context_index": 36, "observed_gap": 2e-5}])
        self.assertEqual(result["combined"]["target_failed"], 1)
        self.assertFalse(result["all_triggered_refinement_targets_passed"])

    def test_heldout_failure_is_included(self):
        index = self.record["seeds"][0]["raw_failed_contexts"][0]
        self.fail_target(index)
        result = self.result()
        self.assertEqual(result["heldout"]["target_failed"], 1)
        self.assertTrue(result["known_regression"]["all_triggered_refinement_targets_passed"])
        self.assertFalse(result["all_triggered_refinement_targets_passed"])

    def test_no_triggers_is_explicitly_not_applicable(self):
        self.arrays[reader.RAW].fill(.004)
        self.arrays[reader.REFINED].fill(.004)
        self.record["all_raw_primary_gates_passed"] = True
        for row in self.record["seeds"]:
            row.update(refinement=[{"triggered": False} for _ in range(37)],
                       raw_failed_contexts=[], raw_primary_gate_passed=True,
                       raw_max_gap=.004, raw_mean_gap=float(self.arrays[reader.RAW][0, :36].mean()),
                       refinement_target_failures=0)
        result = self.result()
        self.assertEqual(result["combined"], {
            "items": 148, "triggered": 0, "untriggered": 148, "target_passed": 0,
            "target_failed": 0, "optimizer_failed": 0, "verdict": "not_applicable",
            "all_triggered_refinement_targets_passed": False, "failed_items": [],
        })
        self.assertFalse(result["all_triggered_refinement_targets_passed"])

    def test_optimizer_success_is_reported_separately_from_target(self):
        self.record["seeds"][0]["refinement"][36]["optimizer_success"] = False
        result = self.result()
        self.assertEqual(result["combined"]["optimizer_failed"], 1)
        self.assertTrue(result["all_triggered_refinement_targets_passed"])

    def test_required_fields_cannot_be_omitted(self):
        locations = [
            ((), ("schema", "execution_complete", "training_sha256", "heldout_contexts",
                  "known_regression_index", "seeds", "all_raw_primary_gates_passed",
                  "all_triggered_refinement_targets_passed")),
            (("seeds", 0), ("seed", "weight_sha256", "refinement", "raw_failed_contexts",
                            "raw_primary_gate_passed", "raw_max_gap", "raw_mean_gap",
                            "refinement_target_failures")),
            (("seeds", 0, "refinement", 36), tuple(self.saved["seeds"][0]["refinement"][36])),
        ]
        for path, fields in locations:
            for field in fields:
                with self.subTest(path=path, field=field):
                    record = copy.deepcopy(self.saved)
                    node = record
                    for part in path:
                        node = node[part]
                    del node[field]
                    with self.assertRaises(ValueError):
                        reader.summarize(record, self.arrays)
        for key in self.arrays:
            with self.subTest(array=key), self.assertRaises(ValueError):
                reader.summarize(self.record, {k: v for k, v in self.arrays.items() if k != key})

    def test_seed_order_identity_and_count(self):
        rows = self.record["seeds"]
        for bad in (rows[::-1], rows[:-1], [rows[0], rows[0], *rows[2:]]):
            with self.subTest(seeds=[r["seed"] for r in bad]), self.assertRaises(ValueError):
                reader.summarize(dict(self.record, seeds=bad), self.arrays)
        self.record["seeds"][0]["seed"] = True
        with self.assertRaises(ValueError):
            self.result()

    def test_array_shape_type_and_context_identity(self):
        for key in self.arrays:
            for bad in (self.arrays[key][:-1], self.arrays[key].astype(np.float32)):
                arrays = dict(self.arrays, **{key: bad})
                with self.subTest(key=key, shape=bad.shape, dtype=str(bad.dtype)):
                    with self.assertRaises(ValueError):
                        reader.summarize(self.record, arrays)
        self.arrays["contexts"][[0, 1]] = self.arrays["contexts"][[1, 0]]
        with self.assertRaises(ValueError):
            self.result()

    def test_nonfinite_and_negative_arrays_reject(self):
        for key in self.arrays:
            for bad in (float("nan"), float("inf"), -float("inf"), -1.):
                arrays = {k: v.copy() for k, v in self.saved_arrays.items()}
                arrays[key].flat[0] = bad
                with self.subTest(key=key, value=bad), self.assertRaises(ValueError):
                    reader.summarize(self.record, arrays)

    def test_incomplete_wrong_flags_and_counts_reject(self):
        changes = [
            ((), "execution_complete", False), ((), "known_regression_index", 35),
            ((), "heldout_contexts", 35), ((), "training_sha256", ""),
            (("seeds", 0), "refinement", self.record["seeds"][0]["refinement"][:-1]),
            (("seeds", 0), "refinement_target_failures", 1),
            (("seeds", 0), "raw_max_gap", float("inf")),
            (("seeds", 0, "refinement", 36), "target_passed", False),
            (("seeds", 0, "refinement", 36), "triggered", False),
            (("seeds", 0, "refinement", 36), "observed_gap", 0.1),
            (("seeds", 0, "refinement", 36), "iterations", True),
            (("seeds", 0, "refinement", 36), "function_calls", -1),
        ]
        for path, key, value in changes:
            record = copy.deepcopy(self.saved)
            node = record
            for part in path:
                node = node[part]
            node[key] = value
            with self.subTest(path=path, key=key), self.assertRaises(ValueError):
                reader.summarize(record, self.arrays)

    def test_untriggered_gap_cannot_change(self):
        index = next(i for i, r in enumerate(self.record["seeds"][0]["refinement"])
                     if not r["triggered"])
        self.arrays[reader.REFINED][0, index] = 0.
        with self.assertRaises(ValueError):
            self.result()

    def test_duplicate_json_and_non_npz_input_reject(self):
        with self.assertRaises(ValueError):
            reader.read_summary(b'{"schema":1,"schema":2}', b"")
        array_bytes = io.BytesIO()
        np.save(array_bytes, np.zeros(1))
        with self.assertRaisesRegex(ValueError, "must be NPZ"):
            reader.read_summary(json.dumps(self.record).encode(), array_bytes.getvalue())

    def test_cli_known_only_failure_writes_false_summary_and_receipt(self):
        self.fail_target(36)
        with tempfile.TemporaryDirectory(dir=EVIDENCE) as name:
            process, output, assessment, actor = self.invoke(Path(name))
            self.assertEqual((process.returncode, process.stderr), (0, ""))
            summary_bytes = (output / "SUMMARY_V2.json").read_bytes()
            summary = json.loads(summary_bytes)
            receipt = json.loads((output / "RUN_RECEIPT_V2.json").read_bytes())
            self.assertEqual(json.loads(process.stdout), summary)
            self.assertFalse(summary["all_triggered_refinement_targets_passed"])
            self.assertEqual(receipt["scientific_executions"], 0)
            self.assertEqual(receipt["summary_sha256"], hashlib.sha256(summary_bytes).hexdigest())
            self.assertEqual(receipt["inputs"], {
                key: {"bytes": len(path.read_bytes()),
                      "sha256": hashlib.sha256(path.read_bytes()).hexdigest()}
                for key, path in (("assessment", assessment), ("actor_evaluation", actor))
            })

    def test_cli_rejects_missing_input_and_existing_output(self):
        with tempfile.TemporaryDirectory(dir=EVIDENCE) as name:
            directory = Path(name)
            del self.record["seeds"][0]["refinement"][36]["target_passed"]
            process, output, _, _ = self.invoke(directory)
            self.assertEqual(process.returncode, 2)
            self.assertFalse(output.exists())
            self.record = copy.deepcopy(self.saved)
            del self.arrays[reader.RAW]
            process, output, _, _ = self.invoke(directory)
            self.assertEqual(process.returncode, 2)
            self.assertFalse(output.exists())
            self.arrays = {k: v.copy() for k, v in self.saved_arrays.items()}
            process, output, _, _ = self.invoke(directory)
            self.assertEqual(process.returncode, 0)
            before = {p.name: p.read_bytes() for p in output.iterdir()}
            process, _, _, _ = self.invoke(directory)
            self.assertEqual(process.returncode, 2)
            self.assertEqual({p.name: p.read_bytes() for p in output.iterdir()}, before)


if __name__ == "__main__":
    unittest.main()
