"""Control tests for evidence admission; these never execute a Rust command."""

import copy
import math
import os
from pathlib import Path
import tempfile
import time
import unittest
from unittest import mock

import hepta_cell_ubuntu_qualification as qualification

FROZEN = {
    "commit": "a" * 40, "tree": "b" * 40,
    "parents": ["c" * 40], "dirty": False,
}


def terminal_record(stage):
    _, command, minimum = stage
    return {
        "status": "passed", "exit_code": 0, "command_exit_code": 0,
        "command": command, "minimum_tests": minimum,
        "observed_passed_tests": minimum, "observed_failed_tests": 0,
        "timed_out": False, "output_limit_exceeded": False,
        "source_sha": FROZEN["commit"], "tested_sha": FROZEN["commit"],
        "before": copy.deepcopy(FROZEN), "after": copy.deepcopy(FROZEN),
    }


def context():
    return {
        "RUNNER_ENVIRONMENT": "github-hosted", "RUNNER_OS": "Linux",
        "GITHUB_REPOSITORY": qualification.REPOSITORY,
        "GITHUB_REF": qualification.BRANCH, "GITHUB_EVENT_NAME": "push",
        "GITHUB_SHA": FROZEN["commit"], "SOURCE_SHA": FROZEN["commit"],
        "TESTED_SHA": FROZEN["commit"], "HEPTA_CI_LANE": "source-head",
    }


class AdmissionTests(unittest.TestCase):
    def test_other_branch_event_repository_runner_and_source_are_rejected(self):
        self.assertEqual(
            qualification.require_context(context(), "linux"), FROZEN["commit"],
        )
        variants = {
            "GITHUB_REF": "refs/heads/review/not-authorized",
            "GITHUB_EVENT_NAME": "workflow_dispatch",
            "GITHUB_REPOSITORY": "fixture/fork",
            "RUNNER_ENVIRONMENT": "self-hosted",
            "SOURCE_SHA": "d" * 40,
            "GITHUB_SHA": "short",
        }
        for key, value in variants.items():
            with self.subTest(key=key):
                environment = context()
                environment[key] = value
                with self.assertRaises(ValueError):
                    qualification.require_context(environment, "linux")
        with self.assertRaises(ValueError):
            qualification.require_context(context(), "darwin")

    def test_incomplete_failed_empty_or_wrong_source_receipts_cannot_pass(self):
        stage = qualification.plan(Path("/tmp/fixture-codex"))[0]
        original = terminal_record(stage)
        self.assertTrue(qualification.passed(original, stage, FROZEN))
        variants = [
            {"status": "running"}, {"exit_code": 1}, {"command_exit_code": 101},
            {"observed_passed_tests": 0}, {"observed_passed_tests": True},
            {"observed_passed_tests": None}, {"observed_failed_tests": 1},
            {"timed_out": True}, {"output_limit_exceeded": True},
            {"source_sha": "d" * 40}, {"tested_sha": "d" * 40},
            {"command": ["cargo", "check"]}, {"minimum_tests": 0},
            {"after": {**FROZEN, "dirty": True}},
        ]
        for change in variants:
            with self.subTest(change=change):
                record = {**copy.deepcopy(original), **change}
                self.assertFalse(qualification.passed(record, stage, FROZEN))
        self.assertFalse(qualification.passed({}, stage, FROZEN))
        self.assertFalse(qualification.passed([], stage, FROZEN))

    def test_build_zero_test_count_does_not_qualify_a_test_stage(self):
        stages = qualification.plan(Path("/tmp/fixture-codex"))
        build = next(stage for stage in stages if stage[0] == "05-cli-build")
        record = terminal_record(build)
        self.assertTrue(qualification.passed(record, build, FROZEN))
        test_record = terminal_record(stages[0])
        test_record["observed_passed_tests"] = 0
        self.assertFalse(qualification.passed(test_record, stages[0], FROZEN))

    def test_native_receipt_cannot_omit_adoption_mcp_encoder_or_dual_gate_coverage(self):
        stage = next(
            item for item in qualification.plan(Path("/tmp/fixture-codex"))
            if item[0] == "06-native-trajectory-replay"
        )
        original = terminal_record(stage)
        self.assertTrue(qualification.passed(original, stage, FROZEN))
        for passed_tests in (0, 3, 14, 15, 17, 18, 19):
            with self.subTest(passed_tests=passed_tests):
                record = {**copy.deepcopy(original), "observed_passed_tests": passed_tests}
                self.assertFalse(qualification.passed(record, stage, FROZEN))
        for omitted_target in ("native_q24_encoder", "native_public_mcp_projection"):
            old_command = list(original["command"])
            index = old_command.index(omitted_target)
            del old_command[index - 1:index + 1]
            with self.subTest(omitted_target=omitted_target):
                record = {**copy.deepcopy(original), "command": old_command}
                self.assertFalse(qualification.passed(record, stage, FROZEN))
        for old_minimum in (3, 15, 18):
            record = {**copy.deepcopy(original), "minimum_tests": old_minimum}
            self.assertFalse(qualification.passed(record, stage, FROZEN))

    def test_legacy_worker_capture_cannot_cover_public_mcp_regressions(self):
        stage = next(item for item in qualification.plan(Path("/tmp/fixture-codex"))
                     if item[0] == "07-worker-capture")
        original = terminal_record(stage)
        self.assertTrue(qualification.passed(original, stage, FROZEN))
        for passed_tests in (0, 1, 2, 5):
            with self.subTest(passed_tests=passed_tests):
                record = {**copy.deepcopy(original), "observed_passed_tests": passed_tests}
                self.assertFalse(qualification.passed(record, stage, FROZEN))
        for old_minimum in (1, 2):
            record = {**copy.deepcopy(original), "minimum_tests": old_minimum}
            self.assertFalse(qualification.passed(record, stage, FROZEN))

    def test_postprocess_needs_every_actual_admission_not_truthy_values(self):
        stages = qualification.plan(Path("/tmp/fixture-codex"))
        ready = {name: True for name, _, _ in stages}
        self.assertTrue(qualification.may_postprocess(stages, ready))
        for value in (False, None, 1, "passed"):
            partial = {**ready, stages[0][0]: value}
            self.assertFalse(qualification.may_postprocess(stages, partial))
        del ready[stages[-1][0]]
        self.assertFalse(qualification.may_postprocess(stages, ready))
        self.assertFalse(qualification.may_postprocess([], {}))

    def test_shared_deadline_shrinks_and_never_restarts_for_next_stage(self):
        start = 100.0
        first = qualification.remaining_seconds(start, 110.0)
        second = qualification.remaining_seconds(start, 140.0)
        self.assertEqual(first - second, 30.0)
        self.assertEqual(
            qualification.remaining_seconds(start, start + qualification.TOTAL_SECONDS), 0,
        )
        for now in (99.0, math.inf, math.nan):
            with self.assertRaises(ValueError):
                qualification.remaining_seconds(start, now)

    def test_exclusive_evidence_creation_preserves_an_existing_unknown_result(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "record.json"
            original = {"status": "running", "operation": "fixture"}
            qualification.write_json(path, original, exclusive=True)
            with self.assertRaises(FileExistsError):
                qualification.write_json(path, {"status": "passed"}, exclusive=True)
            self.assertEqual(qualification.read_json(path), original)

    @unittest.skipUnless(os.name == "posix", "executable and symlink control")
    def test_binary_identity_rejects_links_and_detects_replacement(self):
        with tempfile.TemporaryDirectory() as directory:
            binary = Path(directory) / "fixture"
            binary.write_bytes(b"fixture executable A")
            binary.chmod(0o755)
            first = qualification.binary_identity(binary)
            binary.write_bytes(b"fixture executable B")
            self.assertNotEqual(qualification.binary_identity(binary), first)
            link = Path(directory) / "link"
            link.symlink_to(binary)
            self.assertIn("error", qualification.observed_binary(link))
            binary.unlink()
            self.assertIn("error", qualification.observed_binary(binary))


class OrchestrationTests(unittest.TestCase):
    def run_control(self, failed=None, replaced=False):
        """Use recorded fixture results, never label these as native execution."""
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            output = root / "evidence"
            output.mkdir()
            binary = root / "fixture-codex"
            state = {
                "source": copy.deepcopy(FROZEN),
                "started_monotonic": time.monotonic(),
                "locks": {"codex-rs/Cargo.lock": {"sha256": "fixture"}},
            }
            qualification.write_json(output / "SOURCE.json", state, exclusive=True)
            stages = qualification.plan(binary)
            calls = []

            def dispatch(path, command, minimum_tests, timeout_seconds):
                self.assertGreater(timeout_seconds, 0)
                stage = next(value for value in stages if value[0] == path.stem)
                self.assertEqual(command, stage[1])
                self.assertEqual(minimum_tests, stage[2])
                calls.append(path.stem)
                record = terminal_record(stage)
                if path.stem == failed:
                    record.update(status="failed", exit_code=100, command_exit_code=100)
                qualification.write_json(path, record, exclusive=True)
                return record["exit_code"]

            def postprocess(_output, name, _command, _state):
                calls.append(name)
                return {"status": "passed"}

            identity = {"path": str(binary), "sha256": "fixture-source-built-cli"}
            observations = (
                [identity, {**identity, "sha256": "changed"}]
                if replaced else None
            )
            with (
                mock.patch.object(qualification, "require_context"),
                mock.patch.object(qualification, "paths", return_value=(root, output, binary)),
                mock.patch.object(qualification.execution, "identity", return_value=copy.deepcopy(FROZEN)),
                mock.patch.object(qualification.execution, "run", side_effect=dispatch),
                mock.patch.object(qualification.subprocess, "check_output", return_value="fixture tool version"),
                mock.patch.object(qualification.os, "chdir"),
                mock.patch.object(
                    qualification, "observed_binary",
                    side_effect=observations, return_value=identity,
                ),
                mock.patch.object(qualification, "postprocess", side_effect=postprocess),
                mock.patch.object(qualification, "collect", return_value=0),
            ):
                qualification.run(output, {"CARGO_TARGET_DIR": str(root / "target")})
            records = {
                path.stem: qualification.read_json(path)
                for path in output.glob("*.json")
            }
            return calls, records

    def test_one_failed_test_does_not_suppress_independent_stages_or_enable_fix(self):
        calls, records = self.run_control(failed="01-semantic-publication")
        self.assertIn("02-neuron", calls)
        self.assertIn("06-native-trajectory-replay", calls)
        self.assertIn("07-worker-capture", calls)
        self.assertNotIn("08-fix", calls)
        self.assertEqual(
            records["POSTPROCESS_NOT_STARTED"]["reason"], "all_native_stages_must_pass",
        )

    def test_failed_cli_blocks_only_its_actual_consumers(self):
        calls, records = self.run_control(failed="05-cli-build")
        self.assertNotIn("06-native-trajectory-replay", calls)
        self.assertIn("07-worker-capture", calls)
        self.assertNotIn("08-fix", calls)
        self.assertEqual(
            records["06-native-trajectory-replay"]["reason"],
            "same_source_cli_build_not_admitted",
        )

    def test_changed_binary_never_reuses_a_successful_build_receipt(self):
        calls, records = self.run_control(replaced=True)
        self.assertNotIn("06-native-trajectory-replay", calls)
        self.assertIn("07-worker-capture", calls)
        self.assertNotIn("08-fix", calls)
        self.assertEqual(
            records["06-native-trajectory-replay"]["reason"],
            "same_source_cli_changed_before_use",
        )

    def test_all_tests_precede_fix_and_fmt_with_no_later_test_dispatch(self):
        calls, records = self.run_control()
        self.assertEqual(calls[-2:], ["08-fix", "09-fmt"])
        self.assertTrue(all(records["ADMISSIONS"]["native_stages"].values()))
        self.assertEqual(
            records["ADMISSIONS"]["postprocess"], {"fix": "passed", "fmt": "passed"},
        )


if __name__ == "__main__":
    unittest.main()
