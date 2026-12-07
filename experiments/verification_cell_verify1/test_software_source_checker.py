"""Old-source checks for real stopping, cold identity, and missing feedback."""

import copy
import json
from pathlib import Path
import shutil
import tarfile
import tempfile
import unittest

from .model_protocol import canonical, digest, file_sha
from .software_mixed_cases import mixed_cases
from .software_source_checker import cost_protocol, run_cost_study, write_new
from .software_source_checker_audit import audit_cost_study
from .software_source_checker_worker import CHECKPOINT_SHA, checked_roster, order_public, public_pair
from .source_memory_cold import load_checkpoint


class SourceCheckerTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temp = tempfile.TemporaryDirectory()
        cls.root = Path(cls.temp.name)
        original = Path(__file__).resolve().parents[2]/"qualification/cell-continuation-20261207/alpha-memory-development/v1/EVIDENCE.tar.gz"
        with tarfile.open(original, "r:gz") as archive:
            body = archive.extractfile("result/CHECKPOINT.json").read()
        cls.checkpoint = cls.root/"CHECKPOINT.json"
        cls.checkpoint.write_bytes(body)
        assert file_sha(cls.checkpoint) == CHECKPOINT_SHA
        cls.roster = [dict(population="old_development_boundary", **item)
                      for item in mixed_cases(911003, 1, 16, "development")[:3]]
        cls.protocol = cls.root/"PROTOCOL.json"
        write_new(cls.protocol, cost_protocol())
        cls.result = run_cost_study(cls.roster, cls.checkpoint, cls.root/"run", cls.protocol, file_sha(cls.protocol))
        cls.audit = json.loads((cls.root/"run/AUDIT.json").read_text())

    @classmethod
    def tearDownClass(cls):
        cls.temp.cleanup()

    def test_real_eight_cold_workers_keep_partial_feedback_and_same_target(self):
        self.assertEqual(self.result["status"], "COMPLETED")
        self.assertEqual(self.result["measurement_status"], "HOLD")
        self.assertFalse(self.audit["registered_size_gate"])
        self.assertTrue(all(self.audit["audit_gates"].values()), self.audit["audit_gates"])
        self.assertEqual(len(self.audit["blocks"]), 8)
        self.assertTrue(24 <= self.audit["actual_program_calls"] <= 48)
        for block in self.audit["blocks"]:
            self.assertEqual(block["successful_pairs"]+block["exhausted_pairs"], 3)
            self.assertEqual(block["exhausted_pairs"], 1)
        null_targets = 0
        for block in self.result["blocks"]:
            records = (self.root/"run"/block["block"]["id"]/"pairs.jsonl").read_text().splitlines()
            null_targets += sum(value is None for line in records for value in json.loads(line)["targets"])
        self.assertGreater(null_targets, 0)

    def test_ordering_rejects_private_metadata_and_uses_frozen_fallback(self):
        saved, memories = load_checkpoint(self.checkpoint, CHECKPOINT_SHA)
        full = self.roster[0]["cases"]
        with self.assertRaises(ValueError):
            order_public(full, "alpha", memories["alpha"], saved["calibration"])
        pair = public_pair(full)
        hidden = copy.deepcopy(pair)
        hidden[0]["goal_error"] = False
        with self.assertRaises(ValueError):
            order_public(hidden, "sha")
        expected = sorted(range(2), key=lambda index: pair[index]["task_id"])
        self.assertEqual(order_public(pair, "sha")["order"], expected)
        changed = copy.deepcopy(self.roster)
        changed[0]["cases"][0]["outcome"] = {"goal_error": False}
        with self.assertRaises(ValueError):
            checked_roster(changed)

    def test_independent_audit_rejects_filled_unexecuted_target(self):
        tampered = self.root/"tampered"
        shutil.copytree(self.root/"run", tampered)
        block = self.result["blocks"][0]["block"]["id"]
        path = tampered/block/"pairs.jsonl"
        records = [json.loads(line) for line in path.read_text().splitlines()]
        chosen = next(row for row in records if None in row["targets"])
        chosen["targets"][chosen["targets"].index(None)] = False
        path.write_text("\n".join(canonical(row) for row in records)+"\n")
        audit = audit_cost_study(tampered, self.checkpoint, "TAMPER_AUDIT.json")
        self.assertEqual(audit["measurement_status"], "HOLD")
        self.assertFalse(audit["audit_gates"]["missing_targets_remain_null"])
        self.assertFalse(audit["audit_gates"]["full_pair_rosters"])

    def test_failed_serialization_preserves_spent_attempt_without_inventing_feedback(self):
        roster = copy.deepcopy(self.roster[:1])
        for index, case in enumerate(roster[0]["cases"]):
            case["public"]["source"] = f"def solve(x):\n    return {{x+{index}}}\n"
            case["task_id"] = digest(case["public"])
        output = self.root/"serialization_failure"
        result = run_cost_study(roster, self.checkpoint, output, self.protocol, file_sha(self.protocol))
        self.assertEqual(result["status"], "FAILED")
        audit = json.loads((output/"AUDIT.json").read_text())
        self.assertEqual(audit["measurement_status"], "HOLD")
        self.assertEqual(audit["program_check_attempts"], 1)
        self.assertEqual(audit["returned_program_outcomes"], 1)
        self.assertIsNone(audit["actual_program_calls"])
        self.assertFalse(audit["comparisons"]["identity"]["complete_paired_comparison"])
        failed = json.loads((output/"identity-0-sha/RESULT.json").read_text())
        self.assertEqual(failed["pairs"][0]["targets"], [None, None])


if __name__ == "__main__":
    unittest.main()
