"""Receipt adversarial fixtures and harmless Python execution, never Rust qualification."""

import copy
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

from scripts import hepta_learning_artifacts_qualification as qualification
from scripts.runtime_codex_evidence import (
    EvidenceError,
    canonical,
    digest,
    inventory_entry,
)


class LearningReceiptTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory(
            prefix="learning-qualification-fixture-"
        )
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name) / "source"
        self.root.mkdir()
        self.evidence = self.root.parent / "evidence"
        self.evidence.mkdir()
        self.git("init", "-q")
        self.git("config", "user.name", "Learning Qualification Fixture")
        self.git("config", "user.email", "fixture@localhost")
        self.git("config", "commit.gpgsign", "false")
        for relative in (
            *qualification.SOURCE_FILES,
            f"{qualification.CRATE_ROOT}/Cargo.toml",
            f"{qualification.CRATE_ROOT}/src/lib.rs",
        ):
            path = self.root / relative
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text("temporary verifier fixture, not executable Rust source\n")
        (self.root / "outside-selected-files.txt").write_text("tracked fixture\n")
        (self.root / ".gitignore").write_text("__pycache__/\n")
        self.git("add", ".")
        self.git("commit", "-qm", "fixture source")
        self.bind_context()
        self.path = self.evidence / "qualification.json"
        self.build_receipt()

    def git(self, *args):
        return subprocess.check_output(
            ["git", "--no-replace-objects", "-C", str(self.root), *args],
            text=True,
            stderr=subprocess.DEVNULL,
            env={**os.environ, "GIT_NO_LAZY_FETCH": "1"},
        ).strip()

    def bind_context(self):
        self.context = qualification.context(
            self.git("rev-parse", "HEAD"),
            self.git("rev-parse", "HEAD^{tree}"),
            "1234",
            "2",
        )
        self.before = qualification.shared.validate_candidate(self.root, self.context)

    def fixture_record(self, index, spec):
        # Synthetic envelopes exercise validation only. Actual harmless Python
        # execution through the repository recorder is covered separately below.
        log = (
            b"Summary [0.001s] 1 test run: 1 passed, 0 skipped\n"
            if spec.minimum_tests
            else b"fixture-only command output\n"
        )
        name = f"{index:02}-{spec.name}.json"
        log_name = name + "." + "a" * 32 + ".log"
        (self.evidence / log_name).write_bytes(log)
        record = {
            "schema_version": 1,
            "source_sha": self.context["sourceSha"],
            "tested_sha": self.context["candidateSha"],
            "base_sha": "",
            "lane": "source-head",
            "command": list(spec.argv),
            "working_directory": str(self.root / "codex-rs"),
            "run_id": "1234",
            "run_attempt": "2",
            "job": "exact-head",
            "status": "passed",
            "before": self.before,
            "after": self.before,
            "command_exit_code": 0,
            "exit_code": 0,
            "returncode": 0,
            "timed_out": False,
            "output_limit_exceeded": False,
            "observed_passed_tests": spec.minimum_tests,
            "observed_failed_tests": 0,
            "minimum_tests": spec.minimum_tests,
            "timeout_seconds": spec.timeout_seconds,
            "elapsed_seconds": 0.001,
            "log_file": log_name,
            "log_bytes": len(log),
            "log_sha256": digest(log),
        }
        (self.evidence / name).write_bytes(canonical(record))
        return inventory_entry(self.evidence, name)

    def build_receipt(self):
        commands = []
        for index, spec in enumerate(qualification.command_plan()):
            commands.append(
                {
                    "name": spec.name,
                    "argv": list(spec.argv),
                    "timeoutSeconds": spec.timeout_seconds,
                    "minimumTests": spec.minimum_tests,
                    "exactTests": qualification.exact_tests(spec),
                    "record": self.fixture_record(index, spec),
                }
            )
        self.receipt = {
            "schema": qualification.SCHEMA,
            "module": "learning.artifacts",
            "context": self.context,
            "checkoutRoot": str(self.root),
            "evidenceRoot": str(self.evidence),
            "before": self.before,
            "after": self.before,
            "sourceObjects": qualification.source_objects(self.root),
            "commands": commands,
            "serviceBoundary": "in_process_owner_api",
            "status": "passed",
            "claims": qualification.claims(True),
            "error": None,
        }
        self.save()

    def save(self):
        qualification.shared.write_receipt(self.path, self.receipt)

    def verify(self, expected=None):
        qualification.verify_receipt(self.root, self.path, expected or self.context)

    def change_record(self, index, transform):
        entry = self.receipt["commands"][index]["record"]
        path = self.evidence / entry["path"]
        record = json.loads(path.read_text())
        transform(record)
        path.write_bytes(canonical(record))
        self.receipt["commands"][index]["record"] = inventory_entry(
            self.evidence, path.name
        )
        self.save()

    def change_log(self, index, log, passed=0, failed=0):
        def transform(record):
            (self.evidence / record["log_file"]).write_bytes(log)
            record.update(
                log_bytes=len(log),
                log_sha256=digest(log),
                observed_passed_tests=passed,
                observed_failed_tests=failed,
            )

        self.change_record(index, transform)

    def test_complete_synthetic_shape_is_accepted_without_claiming_rust_execution(self):
        self.verify()
        self.assertEqual(len(self.receipt["commands"]), 10)
        self.assertEqual(self.receipt["serviceBoundary"], "in_process_owner_api")

    def test_the_fixed_plan_preserves_all_ten_obligations_and_exact_regressions(self):
        plan = qualification.command_plan()
        self.assertEqual(
            tuple(spec.name for spec in plan),
            (
                "build",
                "strict_clippy",
                "owner_regression",
                "security",
                "property",
                "boundary_sequence",
                "service_e2e",
                "read_boundary",
                "write_atomicity",
                "snapshot_fallback",
            ),
        )
        self.assertEqual(
            plan[0].argv,
            (
                "cargo",
                "check",
                "--locked",
                "-p",
                "codex-hepta-learning-artifacts",
                "--all-targets",
            ),
        )
        self.assertEqual(
            plan[1].argv,
            (
                "cargo",
                "clippy",
                "--locked",
                "-p",
                "codex-hepta-learning-artifacts",
                "--all-targets",
                "--",
                "-D",
                "warnings",
            ),
        )
        self.assertEqual(
            plan[2].argv,
            ("just", "test", "--locked", "-p", "codex-hepta-learning-artifacts"),
        )
        for spec, (_, selector) in zip(
            plan[3:], qualification.FILTERED_TASKS, strict=True
        ):
            self.assertEqual(
                spec.argv,
                (
                    "just",
                    "test",
                    "--locked",
                    "-p",
                    "codex-hepta-learning-artifacts",
                    "-E",
                    f"test(={selector})",
                    "--test-threads=1",
                ),
            )
            self.assertEqual(spec.minimum_tests, 1)

    def test_arbitrary_missing_reordered_and_duplicate_tasks_reject_with_new_checksum(
        self,
    ):
        original = copy.deepcopy(self.receipt)
        variants = (
            original["commands"][:-1],
            list(reversed(original["commands"])),
            [original["commands"][0]] * 10,
            [{**original["commands"][0], "argv": ["true"]}, *original["commands"][1:]],
        )
        for commands in variants:
            self.receipt = {**copy.deepcopy(original), "commands": commands}
            self.save()
            with (
                self.subTest(commands=commands[0]["name"]),
                self.assertRaises(EvidenceError),
            ):
                self.verify()

    def test_record_identity_source_command_deadline_and_result_are_bound(self):
        for field, value in (
            ("command", ["true"]),
            ("working_directory", str(self.root)),
            ("source_sha", "f" * 40),
            ("tested_sha", "f" * 40),
            ("base_sha", "f" * 40),
            ("lane", "historical"),
            ("run_id", "1235"),
            ("run_attempt", "1"),
            ("job", "other"),
            ("before", {**self.before, "dirty": True}),
            ("after", {**self.before, "commit": "f" * 40}),
            ("timeout_seconds", 999999),
            ("status", "skipped"),
            ("command_exit_code", 1),
            ("exit_code", True),
            ("returncode", 1),
            ("timed_out", True),
            ("output_limit_exceeded", True),
            ("minimum_tests", -1),
            ("observed_failed_tests", 1),
            ("elapsed_seconds", -1),
        ):
            self.build_receipt()
            self.change_record(0, lambda record: record.__setitem__(field, value))
            with self.subTest(field=field), self.assertRaises(EvidenceError):
                self.verify()

    def test_deadline_minimum_and_exact_count_types_cannot_be_coerced(self):
        for field, value in (
            ("timeoutSeconds", 3600.0),
            ("minimumTests", False),
            ("exactTests", True),
        ):
            self.build_receipt()
            self.receipt["commands"][3][field] = value
            self.save()
            with self.subTest(field=field), self.assertRaises(EvidenceError):
                self.verify()

    def test_source_head_tree_run_and_attempt_are_external_expectations(self):
        for field, value in (
            ("sourceSha", "f" * 40),
            ("sourceTree", "e" * 40),
            ("candidateSha", "f" * 40),
            ("candidateTree", "e" * 40),
            ("runId", "5678"),
            ("runAttempt", "3"),
        ):
            changed = {**self.context, field: value}
            with self.subTest(field=field), self.assertRaises(EvidenceError):
                self.verify(changed)
        with self.assertRaises(EvidenceError):
            self.verify(
                {**self.context, "mode": "synthetic-merge", "baseSha": "e" * 40}
            )

    def test_old_context_and_self_claimed_authority_reject_even_after_checksum_recompute(
        self,
    ):
        for change in (
            {"context": {**self.context, "runAttempt": "1"}},
            {"serviceBoundary": "network_listener"},
            {"status": "running"},
            {"error": "known failure"},
        ):
            self.build_receipt()
            self.receipt.update(change)
            self.save()
            with self.subTest(change=change), self.assertRaises(EvidenceError):
                self.verify()
        for key in qualification.FALSE_CLAIMS:
            self.build_receipt()
            self.receipt["claims"][key] = True
            self.save()
            with self.subTest(claim=key), self.assertRaises(EvidenceError):
                self.verify()

    def test_complete_log_bytes_are_required_even_when_record_checksum_matches(self):
        record = json.loads(
            (self.evidence / self.receipt["commands"][3]["record"]["path"]).read_text()
        )
        path = self.evidence / record["log_file"]
        path.write_bytes(b"changed retained log\n")
        with self.assertRaises(EvidenceError):
            self.verify()
        path.unlink()
        with self.assertRaises((EvidenceError, OSError)):
            self.verify()

    def test_full_owner_suite_requires_nonempty_actual_summary(self):
        for log, passed, failed in (
            (b"all selected tests were skipped\n", 0, 0),
            (b"Summary [0.001s] 0 tests run: 0 passed, 4 skipped\n", 0, 0),
            (b"Summary [0.001s] 2 tests run: 1 passed, 1 failed\n", 1, 1),
        ):
            self.build_receipt()
            self.change_log(2, log, passed, failed)
            with self.subTest(log=log), self.assertRaises(EvidenceError):
                self.verify()

    def test_each_exact_regression_must_run_once_not_zero_or_multiple_tests(self):
        for count in (0, 2):
            self.build_receipt()
            self.change_log(
                3,
                f"Summary [0.001s] {count} tests run: {count} passed, 0 skipped\n".encode(),
                count,
            )
            with self.subTest(count=count), self.assertRaises(EvidenceError):
                self.verify()

    def test_record_cannot_borrow_a_different_task_log(self):
        other = json.loads(
            (self.evidence / self.receipt["commands"][4]["record"]["path"]).read_text()
        )
        self.change_record(
            3, lambda record: record.__setitem__("log_file", other["log_file"])
        )
        with self.assertRaisesRegex(EvidenceError, "log does not belong"):
            self.verify()

    def test_evidence_symlinks_hardlinks_and_path_traversal_reject(self):
        entry = self.receipt["commands"][3]["record"]
        path = self.evidence / entry["path"]
        retained = self.root.parent / "other-record.json"
        path.replace(retained)
        path.symlink_to(retained)
        with self.assertRaises((EvidenceError, OSError)):
            self.verify()
        path.unlink()
        os.link(retained, path)
        with self.assertRaises((EvidenceError, OSError)):
            self.verify()
        path.unlink()
        retained.replace(path)
        entry["path"] = "../other-record.json"
        self.save()
        with self.assertRaises(EvidenceError):
            self.verify()

    def test_duplicate_json_fields_unknown_fields_and_unbound_inventory_reject(self):
        data = self.path.read_text()
        self.path.write_text(
            data.replace('"status":"passed"', '"status":"passed","status":"passed"', 1)
        )
        with self.assertRaises(EvidenceError):
            self.verify()
        self.save()
        self.receipt["allowDetachedReceipt"] = True
        self.save()
        with self.assertRaises(EvidenceError):
            self.verify()
        self.receipt.pop("allowDetachedReceipt")
        self.receipt["sourceObjects"][0]["sha256"] = "f" * 64
        self.save()
        with self.assertRaises(EvidenceError):
            self.verify()

    def test_dirty_tracked_and_untracked_sources_outside_inventory_reject(self):
        outside = self.root / "outside-selected-files.txt"
        outside.write_text("modified input\n")
        with self.assertRaisesRegex(EvidenceError, "dirty"):
            self.verify()
        self.git("checkout", "--", outside.name)
        (self.root / "untracked-input.txt").write_text("untracked input\n")
        with self.assertRaisesRegex(EvidenceError, "dirty"):
            self.verify()

    def test_index_flags_cannot_hide_source_modifications(self):
        for flag in ("--assume-unchanged", "--skip-worktree"):
            self.git("update-index", flag, "outside-selected-files.txt")
            with (
                self.subTest(flag=flag),
                self.assertRaisesRegex(EvidenceError, "assume-unchanged|skip-worktree"),
            ):
                self.verify()
            self.git(
                "update-index",
                "--no-assume-unchanged",
                "--no-skip-worktree",
                "outside-selected-files.txt",
            )

    def test_actual_crate_bytes_and_new_tracked_files_are_bound(self):
        source = self.root / qualification.CRATE_ROOT / "src/lib.rs"
        source.write_text("modified compiled bytes\n")
        with self.assertRaisesRegex(EvidenceError, "bytes differ"):
            qualification.source_objects(self.root)
        self.git("checkout", "--", str(source.relative_to(self.root)))
        extra = self.root / qualification.CRATE_ROOT / "src/new_behavior.rs"
        extra.write_text("new tracked behavior\n")
        self.git("add", ".")
        self.git("commit", "-qm", "new crate source")
        with self.assertRaises(EvidenceError):
            self.verify()
        self.bind_context()
        self.assertIn(
            str(extra.relative_to(self.root)),
            [entry["path"] for entry in qualification.source_objects(self.root)],
        )

    def test_git_repository_and_configuration_overrides_are_not_inputs(self):
        for variable in (
            "GIT_INDEX_FILE",
            "GIT_DIR",
            "GIT_CONFIG_COUNT",
            "GIT_CONFIG_GLOBAL",
        ):
            with (
                self.subTest(variable=variable),
                patch.dict(os.environ, {variable: "fixture-override"}),
                self.assertRaisesRegex(EvidenceError, "overrides"),
            ):
                self.verify()

    def test_incomplete_or_wrongly_typed_context_fails_before_any_command(self):
        for expected in (
            {},
            {**self.context, "runAttempt": 2},
            {**self.context, "runId": "0"},
            {**self.context, "baseSha": "a" * 40},
        ):
            with self.subTest(expected=expected), self.assertRaises(EvidenceError):
                qualification.run(
                    self.root,
                    self.root.parent / "not-created/qualification.json",
                    expected,
                )
        self.assertFalse((self.root.parent / "not-created").exists())

    def install_actual_recorder(self):
        shutil.copyfile(
            Path(qualification.__file__).with_name("hepta_ci_exec.py"),
            self.root / "scripts/hepta_ci_exec.py",
        )
        self.git("add", ".")
        self.git("commit", "-qm", "actual Python execution recorder fixture")
        self.bind_context()

    def run_python_fixture(self, output):
        actual_run = subprocess.run

        def retain_nested_output(*args, **kwargs):
            # The recorder retains the child's full log. Do not echo its nested
            # unittest summary as if it were another test in this outer suite.
            if not kwargs.get("capture_output"):
                kwargs.setdefault("stdout", subprocess.PIPE)
                kwargs.setdefault("stderr", subprocess.STDOUT)
            return actual_run(*args, **kwargs)

        with patch.object(
            qualification.subprocess, "run", side_effect=retain_nested_output
        ):
            return qualification.run(self.root, output, self.context)

    def test_actual_harmless_python_execution_binds_source_and_complete_log(self):
        self.install_actual_recorder()
        code = "import unittest; exec('class Fixture(unittest.TestCase):\\n def test_actual_assertion(self): self.assertEqual(2+2,4)'); unittest.main()"
        spec = qualification.CommandSpec(
            "fixture-python", (sys.executable, "-c", code), 30, 1
        )
        output = self.root.parent / "actual-python/qualification.json"
        with patch.object(qualification, "command_plan", return_value=(spec,)):
            self.assertEqual(self.run_python_fixture(output), 0)
            qualification.verify_receipt(self.root, output, self.context)
        value = json.loads(output.read_text())
        record = json.loads(
            (output.parent / value["commands"][0]["record"]["path"]).read_text()
        )
        self.assertEqual(record["command"], list(spec.argv))
        self.assertEqual(record["observed_passed_tests"], 1)
        self.assertEqual(record["timeout_seconds"], 30)
        self.assertEqual(record["before"], record["after"])

    def test_actual_zero_test_process_fails_and_never_starts_later_task(self):
        self.install_actual_recorder()
        marker = self.root.parent / "later-task-started"
        plan = (
            qualification.CommandSpec(
                "fixture-zero", (sys.executable, "-c", "pass"), 30, 1
            ),
            qualification.CommandSpec(
                "fixture-later",
                (
                    sys.executable,
                    "-c",
                    f"from pathlib import Path; Path({str(marker)!r}).touch()",
                ),
                30,
            ),
        )
        output = self.root.parent / "actual-zero/qualification.json"
        with patch.object(qualification, "command_plan", return_value=plan):
            self.assertEqual(self.run_python_fixture(output), 1)
            with self.assertRaises(EvidenceError):
                qualification.verify_receipt(self.root, output, self.context)
        value = json.loads(output.read_text())
        self.assertEqual(value["status"], "failed")
        self.assertFalse(value["claims"]["sourceQualification"])
        self.assertEqual(len(value["commands"]), 1)
        self.assertFalse(marker.exists())

    def test_actual_source_mutation_is_retained_as_failed_not_qualified(self):
        self.install_actual_recorder()
        code = "from pathlib import Path; Path('../outside-selected-files.txt').write_text('changed during execution')"
        plan = (
            qualification.CommandSpec(
                "fixture-dirty", (sys.executable, "-c", code), 30
            ),
        )
        output = self.root.parent / "actual-dirty/qualification.json"
        with patch.object(qualification, "command_plan", return_value=plan):
            self.assertEqual(self.run_python_fixture(output), 1)
        value = json.loads(output.read_text())
        self.assertEqual(value["status"], "failed")
        self.assertTrue(value["after"]["dirty"])
        self.assertFalse(value["claims"]["sourceQualification"])

    def test_cli_has_no_arbitrary_command_or_detached_receipt_escape(self):
        entry = Path(qualification.__file__).with_name(
            "hepta-learning-artifacts-qualification.py"
        )
        for args in (
            ("run-task", "--", "true"),
            ("verify", "--allow-detached-receipt"),
        ):
            result = subprocess.run(
                [sys.executable, str(entry), *args],
                text=True,
                capture_output=True,
                timeout=10,
            )
            self.assertEqual(result.returncode, 2)


if __name__ == "__main__":
    unittest.main()
