"""Narrow lifecycle regression; this does not execute data or model code."""
import hashlib
import json
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import run_experiment


class CaseClaimTests(unittest.TestCase):
    def test_spawn_failure_leaves_claim_and_refuses_replay_without_output(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            results = root / "results"
            with mock.patch.object(run_experiment, "ROOT", root), mock.patch.object(run_experiment, "RESULTS", results), mock.patch.object(run_experiment, "source_check", return_value="fixture-harness-digest"):
                def fail_spawn(*args, **kwargs):
                    claim = results / "claims" / "unknown.json"
                    self.assertTrue(claim.is_file())
                    self.assertEqual(json.loads(claim.read_bytes())["harness_manifest_sha256"], "fixture-harness-digest")
                    self.assertFalse((results / "unknown").exists())
                    raise OSError("fixture failure before process creation")

                with mock.patch.object(run_experiment.subprocess, "run", side_effect=fail_spawn) as spawn:
                    with self.assertRaisesRegex(OSError, "before process creation"):
                        run_experiment.launch("unknown", ["fixture"], results / "unknown")
                    self.assertFalse((results / "process_logs" / "unknown.log").exists())
                    self.assertFalse((results / "PROCESS_JOURNAL.jsonl").exists())
                    with self.assertRaisesRegex(ValueError, "refusing replay"):
                        run_experiment.launch("unknown", ["fixture"], results / "unknown")
                    self.assertEqual(spawn.call_count, 1)

    def test_completed_fixture_records_claim_hash_and_still_refuses_replay(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            results = root / "results"
            with mock.patch.object(run_experiment, "ROOT", root), mock.patch.object(run_experiment, "RESULTS", results), mock.patch.object(run_experiment, "source_check", return_value="fixture-harness-digest"):
                completed = subprocess.CompletedProcess(args=["fixture"], returncode=0, stdout=b"fixture output\n")
                with mock.patch.object(run_experiment.subprocess, "run", return_value=completed) as spawn:
                    record = run_experiment.launch("done", ["fixture"], results / "done")
                    claim = root / record["claim_relative_path"]
                    self.assertEqual(hashlib.sha256(claim.read_bytes()).hexdigest(), record["claim_sha256"])
                    self.assertEqual(record["returncode"], 0)
                    self.assertIsNone(record["observation"])
                    self.assertGreaterEqual(record["pre_spawn_claim_wall_ns"], 0)
                    with self.assertRaisesRegex(ValueError, "refusing replay"):
                        run_experiment.launch("done", ["fixture"], results / "done")
                    self.assertEqual(spawn.call_count, 1)


if __name__ == "__main__":
    unittest.main()
