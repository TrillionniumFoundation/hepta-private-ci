"""Failure-publication checks; no native program is invoked by these tests."""
import contextlib
import io
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from . import qualify_edit_admission as qualification


class FailedReference:
    def __init__(self):
        self.calls = 0

    def step(self, state, coefficients, *, location):
        raise OSError("injected reference backend failure")


class QualificationRetention(unittest.TestCase):
    def test_failed_execution_retains_proposals_and_original_error(self):
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory)/"run"
            with patch.object(qualification, "IntegerReference", FailedReference):
                with contextlib.redirect_stderr(io.StringIO()):
                    with self.assertRaisesRegex(OSError, "injected reference backend failure"):
                        qualification.qualify(output, "integer")
            failure = json.loads((output/"FAILURE.json").read_text())
            events = [json.loads(line) for line in (output/"EVENTS.jsonl").read_text().splitlines()]
            self.assertFalse(failure["passed"])
            self.assertEqual(failure["exception"]["message"], "injected reference backend failure")
            self.assertEqual(failure["backend"], "integer")
            self.assertFalse((output/"QUALIFICATION.json").exists())
            self.assertEqual(events[-1]["kind"], "failed")
            self.assertEqual([x["kind"] for x in events[:-1]],
                             ["proposal", "hypothetical_sequential_pair", "proposal", "proposal",
                              "transition_request"])
            self.assertEqual(failure["events"]["records"], len(events))
            self.assertEqual(failure["completed_pair_scalar_calls"], 0)
            expected_snapshot = events[-2]["data"]["snapshot"]
            expected_snapshot["poisoned"] = True
            self.assertEqual(failure["owner_snapshot"], expected_snapshot)

    def test_failed_fsync_keeps_bytes_but_never_claims_durable_success(self):
        with tempfile.TemporaryDirectory() as directory:
            log = qualification.EventLog(Path(directory))
            with patch.object(qualification.os, "fsync", side_effect=OSError("injected fsync")):
                with self.assertRaisesRegex(OSError, "injected fsync"):
                    log.append("observation", {"value": 1})
            self.assertTrue(log.path.read_bytes())
            self.assertEqual(log.snapshot()["durable_records"], 0)
            self.assertTrue(log.snapshot()["failed"])
            with self.assertRaisesRegex(RuntimeError, "journal is failed"):
                log.append("another", {})
            with self.assertRaisesRegex(RuntimeError, "prefix is not complete"):
                log.finish()

    def test_existing_output_is_not_modified(self):
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory)
            marker = output/"marker.txt"
            marker.write_text("existing")
            with self.assertRaises(FileExistsError):
                qualification.qualify(output, "integer")
            self.assertEqual(list(output.iterdir()), [marker])
            self.assertEqual(marker.read_text(), "existing")


if __name__ == "__main__":
    unittest.main()
