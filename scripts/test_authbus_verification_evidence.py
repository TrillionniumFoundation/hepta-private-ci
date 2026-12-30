#!/usr/bin/env python3
"""Regression tests for receipt classification; no network or source writes."""

import contextlib
import hashlib
import io
import json
import os
from pathlib import Path
import tempfile
import unittest
from unittest import mock

from authbus_verification_evidence import MAX_EVIDENCE_BYTES
from authbus_verification_evidence import REQUIRED_FILES
from authbus_verification_evidence import REQUIRED_STEPS
from authbus_verification_evidence import build_receipt
from authbus_verification_evidence import sha256_file
from authbus_verification_evidence import main


class ReceiptTests(unittest.TestCase):
    def receipt(self, *, steps=None, artifacts=None, recorded_sha=None):
        successful = {
            name: {"outcome": "success", "conclusion": "success"}
            for name in REQUIRED_STEPS
        }
        present = {name: {"bytes": 1, "sha256": "a" * 64} for name in REQUIRED_FILES}
        return build_receipt(
            "1" * 40,
            "2" * 40,
            "1" * 40 if recorded_sha is None else recorded_sha,
            "2" * 40,
            successful if steps is None else steps,
            present if artifacts is None else artifacts,
        )

    def test_only_complete_success_is_verified(self):
        self.assertTrue(self.receipt()["candidate_verified"])

    def test_failed_skipped_cancelled_and_absent_steps_are_not_passes(self):
        for outcome in ["failure", "skipped", "cancelled", "not_recorded"]:
            with self.subTest(outcome=outcome):
                steps = {
                    name: {"outcome": "success", "conclusion": "success"}
                    for name in REQUIRED_STEPS
                }
                steps["authbus"] = {"outcome": outcome, "conclusion": outcome}
                self.assertFalse(self.receipt(steps=steps)["candidate_verified"])
        self.assertFalse(self.receipt(steps={})["candidate_verified"])

    def test_continue_on_error_cannot_hide_failure(self):
        steps = {
            name: {"outcome": "success", "conclusion": "success"}
            for name in REQUIRED_STEPS
        }
        steps["bao"]["outcome"] = "failure"
        self.assertFalse(self.receipt(steps=steps)["candidate_verified"])

    def test_mismatched_and_missing_identity_fail_closed(self):
        for source in ["3" * 40, "", "not-a-sha"]:
            self.assertFalse(self.receipt(recorded_sha=source)["candidate_verified"])

    def test_missing_artifact_cannot_be_inferred_from_step_success(self):
        artifacts = {name: {"bytes": 1, "sha256": "a" * 64} for name in REQUIRED_FILES}
        del artifacts["authbus-tests.log"]
        result = self.receipt(artifacts=artifacts)
        self.assertFalse(result["candidate_verified"])
        self.assertIn(
            "evidence_missing_or_invalid:authbus-tests.log", result["blockers"]
        )

    def test_hash_matches_actual_bytes_and_does_not_change_file(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "log.txt"
            data = b"actual execution result\n"
            path.write_bytes(data)
            self.assertEqual(
                sha256_file(path),
                {"bytes": len(data), "sha256": hashlib.sha256(data).hexdigest()},
            )
            self.assertEqual(path.read_bytes(), data)
            path.write_bytes(b"")
            self.assertIsNone(sha256_file(path))
            path.unlink()
            self.assertIsNone(sha256_file(path))

    def test_symlink_is_not_an_execution_artifact(self):
        with tempfile.TemporaryDirectory() as directory:
            target = Path(directory) / "target"
            target.write_bytes(b"unrelated evidence")
            link = Path(directory) / "linked.log"
            link.symlink_to(target)
            self.assertIsNone(sha256_file(link))


class ArtifactRaceTests(unittest.TestCase):
    def test_replacing_named_file_during_read_fails_closed(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "log.txt"
            path.write_bytes(b"original evidence")
            original_read = os.read
            replaced = False

            def replace_after_read(descriptor, size):
                nonlocal replaced
                chunk = original_read(descriptor, size)
                if chunk and not replaced:
                    replaced = True
                    path.rename(path.with_suffix(".old"))
                    path.write_bytes(b"substituted evidence")
                return chunk

            with mock.patch(
                "authbus_verification_evidence.os.read", replace_after_read
            ):
                self.assertIsNone(sha256_file(path))

    def test_symlink_swap_before_open_is_rejected(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "log.txt"
            target = Path(directory) / "other.txt"
            path.write_bytes(b"original evidence")
            target.write_bytes(b"substituted evidence")
            original_open = os.open

            def swap_before_open(name, flags, *args, **kwargs):
                if name == path.name and kwargs.get("dir_fd") is not None:
                    path.unlink()
                    path.symlink_to(target)
                return original_open(name, flags, *args, **kwargs)

            with mock.patch("authbus_verification_evidence.os.open", swap_before_open):
                self.assertIsNone(sha256_file(path))

    def test_growing_file_during_read_fails_closed(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "log.txt"
            path.write_bytes(b"original evidence")
            original_read = os.read
            changed = False

            def grow_after_read(descriptor, size):
                nonlocal changed
                chunk = original_read(descriptor, size)
                if chunk and not changed:
                    changed = True
                    with path.open("ab") as output:
                        output.write(b"late bytes")
                return chunk

            with mock.patch("authbus_verification_evidence.os.read", grow_after_read):
                self.assertIsNone(sha256_file(path))

    def test_fifo_and_oversized_files_are_rejected_without_reading(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "log.txt"
            os.mkfifo(path)
            self.assertIsNone(sha256_file(path))
            path.unlink()
            with path.open("wb") as output:
                output.truncate(MAX_EVIDENCE_BYTES + 1)
            self.assertIsNone(sha256_file(path))


class ReceiptIntegrationTests(unittest.TestCase):
    def run_receipt(self, *, expected_sha, event_sha):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory) / "checkout"
            evidence = Path(directory) / "evidence"
            root.mkdir()
            evidence.mkdir()
            for name in REQUIRED_FILES:
                (evidence / name).write_bytes(b"actual retained command output\n")
            (evidence / "source-sha.txt").write_text("1" * 40 + "\n", encoding="ascii")
            (evidence / "source-tree.txt").write_text("2" * 40 + "\n", encoding="ascii")
            steps = {
                name: {"outcome": "success", "conclusion": "success"}
                for name in REQUIRED_STEPS
            }
            environment = {
                "AUTHBUS_EXPECTED_SOURCE_SHA": expected_sha,
                "AUTHBUS_STEPS_JSON": json.dumps(steps),
                "GITHUB_SHA": event_sha,
                "GITHUB_RUN_ID": "123",
                "GITHUB_RUN_ATTEMPT": "2",
                "RUNNER_OS": "macOS",
            }
            with (
                mock.patch(
                    "authbus_verification_evidence.git",
                    side_effect=[str(root), "1" * 40, "2" * 40],
                ),
                contextlib.redirect_stdout(io.StringIO()),
            ):
                result = main(["--directory", str(evidence)], environ=environment)
            receipt = json.loads((evidence / "verification-manifest.json").read_text())
            for name in ("source-sha.txt", "source-tree.txt"):
                data = (evidence / name).read_bytes()
                self.assertEqual(
                    receipt["artifacts"][name],
                    {"bytes": len(data), "sha256": hashlib.sha256(data).hexdigest()},
                )
            return result, receipt

    def test_pull_request_head_is_distinct_from_event_merge_sha(self):
        result, receipt = self.run_receipt(expected_sha="1" * 40, event_sha="3" * 40)
        self.assertEqual(result, 0)
        self.assertTrue(receipt["candidate_verified"])
        self.assertEqual(receipt["source"], {"sha": "1" * 40, "tree": "2" * 40})
        self.assertEqual(receipt["expected_source_sha"], "1" * 40)
        self.assertEqual(receipt["run"]["github_event_sha"], "3" * 40)

    def test_missing_or_wrong_expected_source_is_rejected(self):
        for expected in (None, "", "not-a-sha", "3" * 40):
            with self.subTest(expected=expected):
                result, receipt = self.run_receipt(
                    expected_sha=expected, event_sha="1" * 40
                )
                self.assertEqual(result, 1)
                self.assertFalse(receipt["candidate_verified"])
                self.assertIn(
                    "expected_source_sha_mismatch_or_missing", receipt["blockers"]
                )

    def test_malformed_step_and_digest_are_not_accepted(self):
        fixture = ReceiptTests()
        steps = {
            name: {"outcome": "success", "conclusion": "success"}
            for name in REQUIRED_STEPS
        }
        steps["authbus"] = None
        self.assertFalse(fixture.receipt(steps=steps)["candidate_verified"])
        for invalid in (
            {},
            {"bytes": True, "sha256": "a" * 64},
            {"bytes": 1, "sha256": "not-a-digest"},
        ):
            with self.subTest(invalid=invalid):
                artifacts = {
                    name: {"bytes": 1, "sha256": "a" * 64} for name in REQUIRED_FILES
                }
                artifacts["authbus-tests.log"] = invalid
                self.assertFalse(
                    fixture.receipt(artifacts=artifacts)["candidate_verified"]
                )


if __name__ == "__main__":
    unittest.main()
