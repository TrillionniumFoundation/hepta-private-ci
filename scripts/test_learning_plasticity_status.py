#!/usr/bin/env python3
"""Narrow regressions for local execution-record status observations."""

from contextlib import ExitStack
import copy
import datetime as dt
import hashlib
import importlib.util
import io
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

SCRIPT = Path(__file__).with_name("hepta-learning-plasticity-status.py")
SPEC = importlib.util.spec_from_file_location("learning_plasticity_status", SCRIPT)
assert SPEC is not None and SPEC.loader is not None
STATUS = importlib.util.module_from_spec(SPEC)
with mock.patch.object(sys, "path", [str(SCRIPT.parent), *sys.path]):
    SPEC.loader.exec_module(STATUS)


class LearningPlasticityStatusTest(unittest.TestCase):
    def setUp(self) -> None:
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.root = Path(self.temporary.name).resolve()
        self.repository = self.root / "source"
        self.records = self.root / "records"
        self.repository.mkdir()
        self.records.mkdir()
        for relative in STATUS.BINDINGS.values():
            path = self.repository / relative
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(
                "{}\n" if path.suffix == ".json" else "# Host profile\n",
                encoding="utf-8",
            )
        self.git("init", "--quiet")
        self.git("add", "docs")
        self.git("commit", "--quiet", "-m", "status fixture")
        self.head = self.git("rev-parse", "HEAD")
        self.now = dt.datetime(2026, 12, 10, 12, 0, tzinfo=dt.timezone.utc)
        self.environment = {
            "SOURCE_SHA": self.head,
            "BASE_SHA": "",
            "TESTED_SHA": self.head,
            "HEPTA_CI_LANE": "source-head",
            "GITHUB_RUN_ID": "123",
            "GITHUB_RUN_ATTEMPT": "2",
            "GITHUB_JOB": "qualification",
            "HEPTA_REQUIRED_WORKFLOWS_JSON": "",
        }
        self.patches = ExitStack()
        self.addCleanup(self.patches.close)
        self.patches.enter_context(mock.patch.object(STATUS, "ROOT", self.repository))
        self.patches.enter_context(
            mock.patch.object(STATUS, "utc_now", return_value=self.now)
        )
        self.patches.enter_context(mock.patch.dict(os.environ, self.environment))
        self.number = 0

    def git(self, *arguments: str) -> str:
        environment = {
            key: value
            for key, value in os.environ.items()
            if not key.startswith("GIT_")
        }
        environment.update(
            GIT_CONFIG_NOSYSTEM="1",
            GIT_CONFIG_GLOBAL=os.devnull,
            GIT_TERMINAL_PROMPT="0",
        )
        return subprocess.check_output(
            [
                "git",
                "-c",
                "user.name=Status Test",
                "-c",
                "user.email=status-test@example.invalid",
                "-c",
                "commit.gpgsign=false",
                *arguments,
            ],
            cwd=self.repository,
            env=environment,
            text=True,
            stderr=subprocess.STDOUT,
        ).strip()

    def write_record(self, **changes: object) -> tuple[Path, dict]:
        self.number += 1
        path = self.records / f"command-{self.number}.json"
        log_path = path.with_name(path.name + "." + "a" * 32 + ".log")
        log = b"Ran 3 tests in 0.001s\n\nOK\n"
        log_path.write_bytes(log)
        identity = STATUS.hepta_ci_exec.identity(repository=self.repository)
        record = {
            "schema_version": 1,
            "source_sha": os.environ["SOURCE_SHA"],
            "base_sha": os.environ["BASE_SHA"],
            "tested_sha": os.environ["TESTED_SHA"],
            "lane": os.environ["HEPTA_CI_LANE"],
            "command": ["python3", "-m", "unittest", "fixture_contract"],
            "working_directory": str(self.repository),
            "run_id": os.environ["GITHUB_RUN_ID"],
            "run_attempt": os.environ["GITHUB_RUN_ATTEMPT"],
            "job": os.environ["GITHUB_JOB"],
            "started_at": (self.now - dt.timedelta(seconds=10)).isoformat(),
            "finished_at": (self.now - dt.timedelta(seconds=2)).isoformat(),
            "elapsed_seconds": 8.0,
            "status": "passed",
            "before": identity,
            "after": copy.deepcopy(identity),
            "returncode": 0,
            "command_exit_code": 0,
            "exit_code": 0,
            "timed_out": False,
            "output_limit_exceeded": False,
            "minimum_tests": 3,
            "observed_passed_tests": 3,
            "observed_failed_tests": 0,
            "log_file": log_path.name,
            "log_bytes": len(log),
            "log_sha256": hashlib.sha256(log).hexdigest(),
        }
        if record["lane"] == "base-merge":
            record["recomputed_merge_tree"] = self.git(
                "merge-tree", "--write-tree", record["base_sha"], record["source_sha"]
            )
        record.update(changes)
        path.write_text(json.dumps(record), encoding="utf-8")
        return path, record

    def observe(self, path: Path, ttl_hours: int = 336) -> dict:
        return STATUS.build_status([("contract", path)], ttl_hours)

    def assert_not_passed(self, result: dict) -> None:
        self.assertNotEqual(result["commandObservations"]["state"], "passed")
        self.assertFalse(result["claimBoundary"]["sourceExecutionObserved"])
        self.assertFalse(result["claimBoundary"]["moduleQualificationProved"])
        self.assertFalse(result["claimBoundary"]["allShardsObserved"])

    def make_merge(self) -> None:
        branch = self.git("symbolic-ref", "--short", "HEAD")
        self.git("checkout", "--quiet", "-b", "source-candidate")
        (self.repository / "source.txt").write_text("source\n", encoding="utf-8")
        self.git("add", "source.txt")
        self.git("commit", "--quiet", "-m", "source candidate")
        source = self.git("rev-parse", "HEAD")
        self.git("checkout", "--quiet", branch)
        (self.repository / "base.txt").write_text("base\n", encoding="utf-8")
        self.git("add", "base.txt")
        self.git("commit", "--quiet", "-m", "base advance")
        base = self.git("rev-parse", "HEAD")
        self.git("merge", "--quiet", "--no-ff", "-m", "merge candidate", source)
        os.environ.update(
            SOURCE_SHA=source,
            BASE_SHA=base,
            TESTED_SHA=self.git("rev-parse", "HEAD"),
            HEPTA_CI_LANE="base-merge",
        )

    def test_passed_observation_is_bound_and_never_module_qualification(self) -> None:
        path, record = self.write_record()
        result = self.observe(path)
        self.assertEqual(result["schemaVersion"], 2)
        self.assertEqual(
            result["commandObservations"], {"state": "passed", "listed": 1, "passed": 1}
        )
        self.assertTrue(result["claimBoundary"]["sourceExecutionObserved"])
        self.assertTrue(
            all(
                value is False
                for key, value in result["claimBoundary"].items()
                if key != "sourceExecutionObserved"
            )
        )
        self.assertEqual(result["source"]["commit"], self.head)
        self.assertEqual(result["source"]["testedCommit"], self.head)
        self.assertEqual(result["testReceipts"][0]["command"], record["command"])
        self.assertEqual(result["testReceipts"][0]["observedPassedTests"], 3)
        self.assertEqual(
            result["bindings"]["hostProfile"]["sha256"],
            hashlib.sha256(
                (self.repository / STATUS.BINDINGS["hostProfile"]).read_bytes()
            ).hexdigest(),
        )
        self.assertEqual(
            STATUS.timestamp(result["expiresAt"]),
            STATUS.timestamp(record["finished_at"]) + dt.timedelta(hours=336),
        )

    def test_absent_and_empty_records_are_not_observed(self) -> None:
        for receipts in ([], [("missing", self.records / "missing.json")]):
            with self.subTest(receipts=receipts):
                result = STATUS.build_status(receipts, 336)
                self.assertEqual(result["commandObservations"]["state"], "not_observed")
                self.assert_not_passed(result)

    def test_queued_and_running_records_are_incomplete(self) -> None:
        for state in ("queued", "running", "not_observed"):
            with self.subTest(state=state):
                path, _ = self.write_record(status=state, command_exit_code=None)
                result = self.observe(path)
                self.assertEqual(result["testReceipts"][0]["state"], state)
                self.assert_not_passed(result)

    def test_failed_rejected_and_interrupted_records_never_pass(self) -> None:
        for state in ("failed", "rejected", "interrupted"):
            with self.subTest(state=state):
                path, _ = self.write_record(status=state, exit_code=1)
                result = self.observe(path)
                self.assertEqual(result["testReceipts"][0]["state"], state)
                self.assert_not_passed(result)

    def test_success_label_cannot_hide_nonzero_timeout_output_limit_or_failed_tests(
        self,
    ) -> None:
        for change in (
            {"returncode": 1},
            {"command_exit_code": 1},
            {"exit_code": 1},
            {"returncode": True},
            {"timed_out": True},
            {"timed_out": None},
            {"output_limit_exceeded": True},
            {"observed_failed_tests": 1},
            {"minimum_tests": 4},
            {"error": "source changed"},
        ):
            with self.subTest(change=change):
                path, _ = self.write_record(**change)
                self.assert_not_passed(self.observe(path))

    def test_record_lane_source_base_tested_and_run_must_match(self) -> None:
        for field, value in (
            ("lane", "base-merge"),
            ("source_sha", "0" * 40),
            ("tested_sha", "0" * 40),
            ("base_sha", "0" * 40),
            ("run_id", "124"),
            ("run_attempt", "1"),
            ("job", "another-shard"),
        ):
            with self.subTest(field=field):
                path, _ = self.write_record(**{field: value})
                result = self.observe(path)
                self.assertEqual(
                    result["testReceipts"][0]["state"], "identity_mismatch"
                )
                self.assert_not_passed(result)

    def test_before_and_after_must_equal_real_clean_identity(self) -> None:
        path, record = self.write_record()
        for field, value in (
            ("tree", "0" * 40),
            ("commit", "0" * 40),
            ("parents", ["0" * 40]),
            ("dirty", True),
            ("dirty", 0),
        ):
            with self.subTest(field=field, value=value):
                changed = copy.deepcopy(record)
                changed["before"][field] = value
                changed["after"][field] = value
                path.write_text(json.dumps(changed), encoding="utf-8")
                self.assert_not_passed(self.observe(path))

    def test_log_missing_changed_or_wrong_size_is_not_success(self) -> None:
        path, record = self.write_record()
        log = path.with_name(record["log_file"])
        log.unlink()
        result = self.observe(path)
        self.assertEqual(result["testReceipts"][0]["state"], "not_observed")
        self.assert_not_passed(result)
        log.write_bytes(b"Ran 3 tests in 0.001s\n\nNO\n")
        self.assert_not_passed(self.observe(path))
        path, record = self.write_record(log_bytes=0)
        self.assert_not_passed(self.observe(path))

    def test_log_name_and_terminal_counts_are_verified(self) -> None:
        for name in (
            "../outside.log",
            "/tmp/outside.log",
            "another.json." + "a" * 32 + ".log",
        ):
            with self.subTest(name=name):
                path, _ = self.write_record(log_file=name)
                self.assert_not_passed(self.observe(path))
        path, _ = self.write_record(observed_passed_tests=4)
        self.assert_not_passed(self.observe(path))
        path, _ = self.write_record(
            command=["echo", "not a whole-package qualification"], minimum_tests=0
        )
        result = self.observe(path)
        self.assertTrue(result["claimBoundary"]["sourceExecutionObserved"])
        self.assertFalse(result["claimBoundary"]["moduleQualificationProved"])

    def test_expired_future_and_invalid_timestamps_are_non_success(self) -> None:
        for change in (
            {
                "started_at": (self.now - dt.timedelta(hours=2)).isoformat(),
                "finished_at": (self.now - dt.timedelta(hours=1)).isoformat(),
            },
            {"finished_at": (self.now + dt.timedelta(seconds=1)).isoformat()},
            {"started_at": self.now.isoformat()},
            {"finished_at": "2026-12-10T11:59:58"},
            {"elapsed_seconds": -1},
            {"elapsed_seconds": True},
        ):
            with self.subTest(change=change):
                path, _ = self.write_record(**change)
                self.assert_not_passed(self.observe(path, 1))

    def test_json_schema_types_duplicate_keys_and_nonfinite_numbers_are_rejected(
        self,
    ) -> None:
        for change in (
            {"schema_version": True},
            {"schema_version": 2},
            {"minimum_tests": True},
            {"command": []},
        ):
            with self.subTest(change=change):
                path, _ = self.write_record(**change)
                self.assert_not_passed(self.observe(path))
        path, _ = self.write_record()
        for raw in (
            '{"schema_version":1,"schema_version":1}',
            '{"elapsed_seconds":NaN}',
            "[]",
            "a log is not a record",
        ):
            path.write_text(raw, encoding="utf-8")
            self.assert_not_passed(self.observe(path))

    def test_receipt_names_and_input_counts_are_bounded(self) -> None:
        path, _ = self.write_record()
        with self.assertRaises(ValueError):
            STATUS.build_status([("same", path), ("same", path)], 336)
        with self.assertRaises(ValueError):
            STATUS.build_status(
                [(f"r{number}", path) for number in range(STATUS.MAX_RECEIPTS + 1)], 336
            )
        with self.assertRaises(ValueError):
            STATUS.build_status([("../invalid", path)], 336)
        for ttl in (0, 337, True):
            with self.subTest(ttl=ttl), self.assertRaises(ValueError):
                STATUS.build_status([("contract", path)], ttl)

    def test_record_log_and_total_log_bounds_are_enforced(self) -> None:
        for constant, maximum in (
            ("MAX_RECORD_BYTES", 16),
            ("MAX_LOG_BYTES", 8),
            ("MAX_TOTAL_LOG_BYTES", 8),
        ):
            with (
                self.subTest(constant=constant),
                mock.patch.object(STATUS, constant, maximum),
            ):
                path, _ = self.write_record()
                self.assert_not_passed(self.observe(path))

    def test_source_change_during_observation_invalidates_previously_passed_record(
        self,
    ) -> None:
        path, _ = self.write_record()
        before = STATUS.hepta_ci_exec.identity(repository=self.repository)
        after = {**before, "dirty": True}
        with mock.patch.object(
            STATUS.hepta_ci_exec, "identity", side_effect=[before, after]
        ):
            result = self.observe(path)
        self.assertEqual(result["testReceipts"][0]["state"], "identity_mismatch")
        self.assert_not_passed(result)

    def test_dirty_and_hidden_tracked_files_never_match(self) -> None:
        path, _ = self.write_record()
        profile = self.repository / STATUS.BINDINGS["hostProfile"]
        original = profile.read_bytes()
        profile.write_bytes(original + b"changed\n")
        self.assert_not_passed(self.observe(path))
        profile.write_bytes(original)
        self.git("update-index", "--skip-worktree", STATUS.BINDINGS["hostProfile"])
        self.assert_not_passed(self.observe(path))

    def test_base_merge_uses_actual_two_parents_and_recomputed_tree(self) -> None:
        self.make_merge()
        path, record = self.write_record()
        result = self.observe(path)
        self.assertEqual(result["commandObservations"]["state"], "passed")
        self.assertEqual(result["source"]["lane"], "base-merge")
        self.assertEqual(result["source"]["sourceCommit"], record["source_sha"])
        self.assertEqual(result["source"]["testedCommit"], record["tested_sha"])
        self.assertNotEqual(record["source_sha"], record["tested_sha"])
        self.assertFalse(result["claimBoundary"]["requiredWorkflowCompletionProved"])

    def test_invented_merge_tree_or_parent_identity_never_passes(self) -> None:
        self.make_merge()
        path, _ = self.write_record(recomputed_merge_tree="0" * 40)
        self.assert_not_passed(self.observe(path))
        os.environ["BASE_SHA"] = os.environ["SOURCE_SHA"]
        path, _ = self.write_record()
        self.assert_not_passed(self.observe(path))

    def test_missing_bindings_and_foreign_working_directory_are_non_success(
        self,
    ) -> None:
        path, _ = self.write_record(working_directory=str(self.records))
        self.assert_not_passed(self.observe(path))
        path, _ = self.write_record()
        (self.repository / STATUS.BINDINGS["hostProfile"]).unlink()
        self.assert_not_passed(self.observe(path))

    def test_external_workflow_descriptions_do_not_grant_authority(self) -> None:
        path, _ = self.write_record()
        result = self.observe(path)
        self.assertTrue(
            all(
                row["state"] == "not_observed" and row["verified"] is False
                for row in result["requiredWorkflowObservations"]
            )
        )
        with mock.patch.dict(
            os.environ,
            {
                "HEPTA_REQUIRED_WORKFLOWS_JSON": '[{"name":"CI required","state":"success"}]'
            },
        ):
            result = self.observe(path)
            self.assertEqual(
                result["requiredWorkflowObservations"][0]["state"], "success"
            )
            self.assertFalse(result["requiredWorkflowObservations"][0]["verified"])
            self.assertFalse(
                result["claimBoundary"]["requiredWorkflowCompletionProved"]
            )
        with (
            mock.patch.dict(
                os.environ,
                {
                    "HEPTA_REQUIRED_WORKFLOWS_JSON": "x"
                    * (STATUS.MAX_WORKFLOW_BYTES + 1)
                },
            ),
            self.assertRaises(ValueError),
        ):
            self.observe(path)

    def test_cli_writes_outside_checkout_once_and_preserves_non_success_exit(
        self,
    ) -> None:
        path, _ = self.write_record()
        output = self.records / "status.json"
        self.assertEqual(
            STATUS.main(["--output", str(output), "--receipt", f"contract={path}"]), 0
        )
        original = output.read_bytes()
        with mock.patch.object(sys, "stderr", io.StringIO()):
            self.assertEqual(
                STATUS.main(["--output", str(output), "--receipt", f"contract={path}"]),
                2,
            )
            inside = self.repository / "status.json"
            self.assertEqual(
                STATUS.main(["--output", str(inside), "--receipt", f"contract={path}"]),
                2,
            )
        self.assertEqual(output.read_bytes(), original)
        self.assertFalse(inside.exists())
        missing_output = self.records / "missing-status.json"
        self.assertEqual(
            STATUS.main(
                [
                    "--output",
                    str(missing_output),
                    "--receipt",
                    f"missing={self.records / 'missing.json'}",
                ]
            ),
            1,
        )
        self.assertEqual(
            json.loads(missing_output.read_text(encoding="utf-8"))[
                "commandObservations"
            ]["state"],
            "not_observed",
        )

    def test_ambient_git_index_cannot_substitute_the_checkout(self) -> None:
        path, _ = self.write_record()
        with mock.patch.dict(
            os.environ,
            {
                "GIT_INDEX_FILE": str(self.root / "absent-index"),
                "GIT_DIR": str(self.records),
            },
        ):
            result = self.observe(path)
        self.assertEqual(result["commandObservations"]["state"], "passed")
        self.assertEqual(result["source"]["commit"], self.head)


if __name__ == "__main__":
    unittest.main(verbosity=2)
