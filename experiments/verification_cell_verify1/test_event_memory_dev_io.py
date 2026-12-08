"""Protocol joins and draw transcripts only; never invoke a candidate."""

from copy import deepcopy
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from .event_memory_dev_io import (admit_original, draw_attempt, make_plan, read_exact, read_plan,
    reference, sample_indices, validate_attempt, write_record)
from .model_protocol import canonical, digest, file_sha
from .test_event_scoped_memory import ORIGINAL, RECORD_SHA


class DevelopmentIOTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.plan = make_plan()
        cls.slot = cls.plan["protocol"]["slots"][1]

    def attempt(self):
        with patch("experiments.verification_cell_verify1.event_memory_dev_io.os.urandom", side_effect=[bytes([i]) for i in (1, 2, 3, 0)]):
            return draw_attempt(self.plan, "a"*64, self.slot)

    def fixture(self, root):
        attempt = self.attempt()
        attempt_sha = write_record(root/"ATTEMPT.json", attempt)
        self.assertEqual(file_sha(ORIGINAL/"execution-v1/03-RESULT.json"), RECORD_SHA)
        old = read_exact(ORIGINAL/"execution-v1/03-RESULT.json", RECORD_SHA)
        checks = [dict(kind="returned", input_sha256=digest(args),
                       actual=dict(type="int", value=old["child"]["outputs"][i]["value"]),
                       expected=dict(type="int", value=old["expected"][i]["value"]))
                  for args, i in zip(attempt["inputs"], (8, 9, 10, 17))]
        child = dict(schema="hepta.event-memory-execution-child.v1", status="EXECUTED", attempt_sha256=attempt_sha,
                     plan_sha256="a"*64, source_manifest_sha256=digest(self.plan["sources"]),
                     runtime_semantics_sha256=digest(self.plan["runtime"]), solve_attempts=4, solve_returns=4,
                     checks=checks, candidate_stdout="", pid=12345, fixture_only=True)
        execution = dict(status="RETURNED", returncode=0, plan_sha256="a"*64, attempt_sha256=attempt_sha,
                         stdout=canonical(child), stderr="", parent_pid=12344, child_pid=12345, fixture_only=True)
        return attempt_sha, execution, child

    def test_exact_draw_laws_replay_and_rejection_is_recorded(self):
        for law, raw, expected in (("iid_with_replacement", [1, 2, 3, 0], [1, 2, 3, 0]),
            ("one_draw_repeated", [2], [2]*4), ("uniform_without_replacement", [3, 255, 2, 1, 0], [3, 2, 1, 0])):
            iterator = iter(raw)
            self.assertEqual(sample_indices(law, lambda: next(iterator)), expected)
            self.assertIsNone(next(iterator, None))
        self.assertEqual(validate_attempt(self.attempt(), self.plan, "a"*64)["inputs"], [[0], [1], [2], [-333333334]])

    def test_actual_input_order_bytes_and_exact_builtin_types_are_bound(self):
        original = self.attempt()
        for kind in ("order", "bool", "extra_byte", "null_byte", "event", "source"):
            attempt = deepcopy(original)
            if kind == "order":
                attempt["inputs"].reverse()
            elif kind == "bool":
                attempt["inputs"][0] = [False]
            elif kind in ("extra_byte", "null_byte"):
                attempt["random_bytes"].append(0 if kind == "extra_byte" else None)
            elif kind == "event":
                attempt["event"] = self.plan["events"]["B"]
            else:
                attempt["public"]["source"] += "# changed\n"
            with self.subTest(kind=kind), self.assertRaises(ValueError):
                validate_attempt(attempt, self.plan, "a"*64)

    def test_original_files_and_independent_expected_values_are_rejoined(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            attempt_sha, execution, child = self.fixture(root)
            checksum = write_record(root/"EXECUTION.json", execution)
            result = admit_original(self.plan, "a"*64, root/"ATTEMPT.json", attempt_sha, root/"EXECUTION.json", checksum)
            self.assertTrue(result["admitted_complete_child"])
            self.assertEqual(result["receipt"]["checks"][-1]["expected"]["value"], -2)
            for kind in ("expected", "input_order", "attempt", "type", "count", "pid"):
                changed = deepcopy(child)
                if kind == "expected":
                    changed["checks"][-1]["expected"]["value"] = 3
                elif kind == "input_order":
                    changed["checks"].reverse()
                elif kind == "attempt":
                    changed["attempt_sha256"] = "b"*64
                elif kind == "type":
                    changed["checks"][0]["actual"]["type"] = "bool"
                elif kind == "pid":
                    changed["pid"] = execution["parent_pid"]
                else:
                    changed["solve_attempts"] = True
                artifact = dict(execution, stdout=canonical(changed))
                path = root/(kind+".json")
                bad_sha = write_record(path, artifact)
                rejected = admit_original(self.plan, "a"*64, root/"ATTEMPT.json", attempt_sha, path, bad_sha)
                self.assertFalse(rejected["admitted_complete_child"])
                self.assertEqual(rejected["receipt"]["checks"], [])
            with self.assertRaises(ValueError):
                admit_original(self.plan, "a"*64, root/"ATTEMPT.json", "c"*64, root/"EXECUTION.json", checksum)

    def test_failed_child_keeps_unknown_suite_and_source_epoch_cannot_drift(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            attempt_sha, execution, _ = self.fixture(root)
            failed = dict(execution, status="TIMEOUT", returncode=None, stdout="")
            checksum = write_record(root/"FAILED.json", failed)
            result = admit_original(self.plan, "a"*64, root/"ATTEMPT.json", attempt_sha, root/"FAILED.json", checksum)
            self.assertEqual((result["receipt"]["checks"], result["reported_solve_attempts"]), ([], None))
            plan_sha = write_record(root/"PLAN.json", self.plan)
            drifted = dict(self.plan["runtime"], python_version="changed")
            with patch("experiments.verification_cell_verify1.event_memory_dev_io.runtime_identity", return_value=drifted):
                with self.assertRaises(ValueError):
                    read_plan(root/"PLAN.json", plan_sha)


if __name__ == "__main__":
    unittest.main()
