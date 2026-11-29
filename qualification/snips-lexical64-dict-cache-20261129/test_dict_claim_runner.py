"""Test only the orchestration ambiguity boundary; no model process is run."""
import json
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import run_dict_experiment as runner

CASE = {"case_id": "stub-claim-case", "block": 0, "position": 0, "method": "ridge", "encoder": "baseline", "cells": 1}
HARNESS = "a" * 64


class CaseClaim(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.root = Path(self.directory.name)
        self.results = self.root / "results"
        self.patches = [
            patch.object(runner, "ROOT", self.root),
            patch.object(runner, "RESULTS", self.results),
            patch.object(runner, "source_check", return_value=({"python_hash_seed": "20261129"}, HARNESS, {})),
        ]
        for item in self.patches:
            item.start()

    def tearDown(self):
        for item in reversed(self.patches):
            item.stop()
        self.directory.cleanup()

    def test_claim_is_written_before_spawn_and_completed_claim_is_not_replayed(self):
        def stub(command, **kwargs):
            claim_path = self.results / "claims" / (CASE["case_id"] + ".json")
            claim = json.loads(claim_path.read_bytes())
            self.assertEqual(claim["case"], CASE)
            self.assertEqual(claim["argv"], command)
            self.assertEqual(claim["new_harness_manifest_sha256"], HARNESS)
            return subprocess.CompletedProcess(command, 0, stdout=b"stub only, no model\n")
        with patch.object(runner.subprocess, "run", side_effect=stub) as process:
            record = runner.launch(CASE, HARNESS)
            self.assertEqual(record["returncode"], 0)
            self.assertEqual(len(runner.read_prior([CASE], HARNESS)), 1)
            with self.assertRaisesRegex(ValueError, "refusing replay"):
                runner.launch(CASE, HARNESS)
            self.assertEqual(process.call_count, 1)

    def test_interruption_after_claim_is_unknown_and_refuses_resume(self):
        with patch.object(runner.subprocess, "run", side_effect=RuntimeError("synthetic interrupted parent")) as process:
            with self.assertRaisesRegex(RuntimeError, "synthetic interrupted parent"):
                runner.launch(CASE, HARNESS)
            self.assertFalse((self.results / "PROCESS_JOURNAL.jsonl").exists())
            with self.assertRaisesRegex(ValueError, "UNKNOWN"):
                runner.read_prior([CASE], HARNESS)
            with self.assertRaisesRegex(ValueError, "refusing replay"):
                runner.launch(CASE, HARNESS)
            self.assertEqual(process.call_count, 1)


if __name__ == "__main__":
    unittest.main()
