"""Qualifier integration around retained partial work and real publication clocks."""
import contextlib
import io
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from . import qualify_scalable_circuit as runner
from .native_renewal import QualificationError
from .qualify_edit_admission import IntegerReference
from .scalable_circuit import INITIAL_PATTERN


class QualifierTests(unittest.TestCase):
    def test_existing_directory_is_not_modified(self):
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory)
            marker = output/"original"
            marker.write_bytes(b"retained")
            with self.assertRaises(FileExistsError):
                runner.qualify(output, "integer", 8, "atomic_batch")
            self.assertEqual(sorted(path.name for path in output.iterdir()), ["original"])
            self.assertEqual(marker.read_bytes(), b"retained")

    def test_partial_batch_failure_retains_raw_work_and_no_publication(self):
        class FailingSecond(IntegerReference):
            def step(self, state, coefficients, *, location):
                raise RuntimeError("intentional_qualifier_second_worker_failure")

        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory)/"partial"
            backends = [IntegerReference(), FailingSecond()]
            with contextlib.redirect_stderr(io.StringIO()), patch.object(
                    runner, "IntegerReference", side_effect=backends):
                with self.assertRaisesRegex(RuntimeError, "second_worker_failure"):
                    runner.qualify(output, "integer", 8, "atomic_batch")
            failure = json.loads((output/"FAILURE.json").read_text())
            self.assertFalse((output/"QUALIFICATION.json").exists())
            owner = failure["actual_owner_snapshot"]
            self.assertEqual((owner["transition"], owner["state"], owner["active"]["generation"],
                              owner["staged"]["generation"], owner["poisoned"]),
                             (0, list(INITIAL_PATTERN*2), 0, 1, True))
            self.assertEqual([w["completed_pair_scalar_calls"] for w in failure["workers"]], [2, 0])
            self.assertEqual([w["returned"] for w in failure["workers"]], [1, 0])
            self.assertEqual([w["raised"] for w in failure["workers"]], [0, 1])
            records = [json.loads(line) for line in (output/"EVENTS.jsonl").read_bytes().splitlines()]
            main_returns = [r for r in records if r["kind"] == "worker_returned"
                            and r["data"]["scope"] == "main"]
            main_raises = [r for r in records if r["kind"] == "worker_raised"
                           and r["data"]["scope"] == "main"]
            self.assertEqual((len(main_returns), len(main_raises)), (1, 1))
            self.assertEqual(records[-1]["data"]["outcome"], "failed")
            self.assertTrue(failure["event_prefix"]["complete"])

    def test_scientific_failure_reports_already_completed_clock(self):
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory)/"post_transition"
            with contextlib.redirect_stderr(io.StringIO()), patch.object(
                    runner.FactorEvidence, "fixed_point",
                    side_effect=ArithmeticError("intentional_post_transition_check_failure")):
                with self.assertRaisesRegex(ArithmeticError, "post_transition_check"):
                    runner.qualify(output, "integer", 8, "atomic_batch")
            failure = json.loads((output/"FAILURE.json").read_text())
            owner = failure["actual_owner_snapshot"]
            self.assertEqual((owner["transition"], owner["active"]["generation"], owner["staged"],
                              owner["poisoned"]), (1, 1, None, False))
            self.assertNotEqual(owner["state"], list(INITIAL_PATTERN*2))
            self.assertEqual([w["completed_pair_scalar_calls"] for w in failure["workers"]], [2, 2])
            self.assertFalse((output/"QUALIFICATION.json").exists())
            records = [json.loads(line) for line in (output/"EVENTS.jsonl").read_bytes().splitlines()]
            transitions = [r for r in records if r["kind"] == "transition"
                           and r["data"]["scope"] == "main"]
            self.assertEqual(len(transitions), 1)
            self.assertEqual(transitions[0]["data"]["next_state"], owner["state"])

    def test_protocol_mismatch_precedes_backend_creation(self):
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory)/"wrong_plan"
            with contextlib.redirect_stderr(io.StringIO()), patch.object(
                    runner, "PROTOCOL_SHA", "0"*64), patch.object(runner, "IntegerReference") as backend:
                with self.assertRaisesRegex(QualificationError, "registered plan hash"):
                    runner.qualify(output, "integer", 4, "serial")
            backend.assert_not_called()
            failure = json.loads((output/"FAILURE.json").read_text())
            self.assertIsNone(failure["actual_owner_snapshot"])
            self.assertEqual(failure["workers"], [])
            self.assertFalse((output/"QUALIFICATION.json").exists())


if __name__ == "__main__":
    unittest.main()
