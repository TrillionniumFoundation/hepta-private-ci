"""Verifier/recorder fixtures only; these tests do not run Rust qualification."""

import copy
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

from scripts import runtime_codex_qualification as qualification
from scripts.runtime_codex_evidence import (
    EvidenceError,
    canonical,
    digest,
    inventory_entry,
)


class RepositoryReceiptTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory(prefix="runtime-repository-fixture-")
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name) / "source"
        self.root.mkdir()
        self.evidence = self.root.parent / "evidence"
        self.evidence.mkdir()
        self.git("init", "-q")
        self.git("config", "user.name", "Qualification Fixture")
        self.git("config", "user.email", "fixture@localhost")
        for relative in qualification.SOURCE_PATHS:
            path = self.root / relative
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(
                "temporary verifier fixture, not executable production source\n"
            )
        (self.root / "outside-selected-files.txt").write_text("tracked fixture\n")
        (self.root / ".gitignore").write_text("__pycache__/\n")
        self.git("add", ".")
        self.git("commit", "-qm", "fixture source")
        self.bind_context()
        self.path = self.evidence / "receipt.json"
        self.build_receipt()

    def git(self, *args, input=None):
        return subprocess.check_output(
            ["git", "--no-replace-objects", "-C", str(self.root), *args],
            input=input,
            text=True,
            stderr=subprocess.DEVNULL,
            env={**os.environ, "GIT_NO_LAZY_FETCH": "1"},
        ).strip()

    def bind_context(self, *, source=None, base=None):
        candidate = self.git("rev-parse", "HEAD")
        source = source or candidate
        self.context = qualification.expected_context(
            "synthetic-merge" if base else "exact-head",
            source,
            self.git("rev-parse", source + "^{tree}"),
            base,
            candidate,
            self.git("rev-parse", "HEAD^{tree}"),
            "1234",
            "2",
        )
        self.before = qualification.validate_candidate(self.root, self.context)

    def fixture_record(self, name, spec):
        # A synthetic envelope deliberately tests validator semantics. The
        # separate recorder test below runs an actual harmless unittest process.
        log = (
            b"Ran 1 test in 0.001s\n\nOK\n"
            if spec.minimum_tests
            else b"fixture-only command output\n"
        )
        log_name = name + "." + "a" * 32 + ".log"
        (self.evidence / log_name).write_bytes(log)
        record = {
            "schema_version": 1,
            "source_sha": self.context["sourceSha"],
            "tested_sha": self.context["candidateSha"],
            "base_sha": self.context["baseSha"] or "",
            "lane": "source-head"
            if self.context["mode"] == "exact-head"
            else "base-merge",
            "command": list(spec.argv),
            "working_directory": str(self.root / "codex-rs"),
            "run_id": self.context["runId"],
            "run_attempt": self.context["runAttempt"],
            "job": self.context["mode"],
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
        if self.context["mode"] == "synthetic-merge":
            record["recomputed_merge_tree"] = self.context["candidateTree"]
        (self.evidence / name).write_bytes(canonical(record))
        return inventory_entry(self.evidence, name)

    def build_receipt(self):
        commands = []
        for index, spec in enumerate(qualification.command_plan(self.evidence)):
            entry = self.fixture_record(f"{index:02}-{spec.name}.json", spec)
            commands.append(
                {
                    "name": spec.name,
                    "argv": list(spec.argv),
                    "timeoutSeconds": spec.timeout_seconds,
                    "minimumTests": spec.minimum_tests,
                    "record": entry,
                }
            )
        binary_plan = qualification.runtime.binary_plan(qualification.PACKAGES)
        builds = [
            self.fixture_record(
                f"runtime-binaries.json.runtime-build-{index}",
                qualification.CommandSpec("runtime-build", tuple(command), 3600),
            )
            for index, command in enumerate(
                qualification.runtime.build_commands(binary_plan)
            )
        ]
        artifacts = [
            {
                "package": "codex-cli",
                "package_id": "fixture-codex-cli",
                "target": "codex",
                "source_path": str(self.root / "codex-rs/cli/src/main.rs"),
                "path": str(self.root.parent / "fixture-target/debug/codex"),
                "target_directory": str(self.root.parent / "fixture-target"),
                "sha256": "c" * 64,
            }
        ]
        runtime = {
            "packages": list(qualification.PACKAGES),
            "artifacts": artifacts,
            "records": builds,
        }
        (self.evidence / "runtime-binaries.json").write_bytes(canonical(runtime))
        self.receipt = {
            "schema": qualification.SCHEMA,
            "module": "runtime.codex",
            "context": self.context,
            "checkoutRoot": str(self.root),
            "evidenceRoot": str(self.evidence),
            "before": self.before,
            "after": self.before,
            "sourceObjects": qualification.source_objects(self.root),
            "commands": commands,
            "runtime": inventory_entry(self.evidence, "runtime-binaries.json"),
            "status": "passed",
            "claims": qualification.claims(True),
            "error": None,
        }
        self.save()

    def save(self):
        qualification.write_receipt(self.path, self.receipt)

    def verify(self, context=None):
        qualification.verify_receipt(self.root, self.path, context or self.context)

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

    def test_complete_shape_fixture_is_accepted_without_claiming_execution(self):
        self.verify()

    def test_wrong_candidate_and_workflow_attempt_reject_with_valid_checksum(self):
        self.receipt["context"] = {**self.context, "candidateSha": "f" * 40}
        self.save()
        with self.assertRaisesRegex(EvidenceError, "another exact candidate"):
            self.verify()
        self.receipt["context"] = self.context
        self.save()
        with self.assertRaisesRegex(EvidenceError, "workflow run"):
            self.verify({**self.context, "runAttempt": "3"})

    def test_missing_reordered_and_arbitrary_commands_reject(self):
        original = copy.deepcopy(self.receipt)
        for changed in (
            original["commands"][:-1],
            list(reversed(original["commands"])),
            [
                {
                    **original["commands"][0],
                    "name": "not-a-required-command",
                    "argv": ["true"],
                }
            ],
        ):
            self.receipt = {**copy.deepcopy(original), "commands": changed}
            self.save()
            with self.subTest(count=len(changed)), self.assertRaises(EvidenceError):
                self.verify()

    def test_record_deadline_command_identity_and_after_source_are_checked(self):
        for field, value in (
            ("timeout_seconds", 999999),
            ("command", ["true"]),
            ("after", {**self.before, "dirty": True}),
            ("job", "other-job"),
            ("exit_code", True),
        ):
            self.build_receipt()
            self.change_record(0, lambda record: record.__setitem__(field, value))
            with self.subTest(field=field), self.assertRaises(EvidenceError):
                self.verify()

    def test_test_commands_need_retained_nonempty_success(self):
        index = next(
            index
            for index, spec in enumerate(qualification.command_plan(self.evidence))
            if spec.minimum_tests
        )
        entry = self.receipt["commands"][index]["record"]
        record = json.loads((self.evidence / entry["path"]).read_text())
        (self.evidence / record["log_file"]).write_bytes(
            b"all selected tests were skipped\n"
        )

        def update(record):
            data = (self.evidence / record["log_file"]).read_bytes()
            record["log_sha256"] = digest(data)
            record["log_bytes"] = len(data)

        self.change_record(index, update)
        with self.assertRaisesRegex(EvidenceError, "nonempty tests"):
            self.verify()

    def test_whole_checkout_dirty_state_is_not_limited_to_selected_nine_paths(self):
        (self.root / "outside-selected-files.txt").write_text(
            "changed source outside the selected digest list"
        )
        with self.assertRaisesRegex(EvidenceError, "dirty"):
            self.verify()
        self.git("checkout", "--", "outside-selected-files.txt")
        (self.root / "untracked-input.txt").write_text("untracked input")
        with self.assertRaisesRegex(EvidenceError, "dirty"):
            self.verify()

    def test_index_flags_cannot_hide_modified_source(self):
        for flag in ("--assume-unchanged", "--skip-worktree"):
            self.git("update-index", flag, "outside-selected-files.txt")
            with (
                self.subTest(flag=flag),
                self.assertRaisesRegex(EvidenceError, "index|assume-unchanged"),
            ):
                self.verify()
            self.git(
                "update-index",
                "--no-assume-unchanged",
                "--no-skip-worktree",
                "outside-selected-files.txt",
            )

    def test_runtime_binary_evidence_cannot_be_omitted(self):
        runtime_path = self.evidence / "runtime-binaries.json"
        value = json.loads(runtime_path.read_text())
        value["records"] = []
        runtime_path.write_bytes(canonical(value))
        self.receipt["runtime"] = inventory_entry(self.evidence, runtime_path.name)
        self.save()
        with self.assertRaisesRegex(EvidenceError, "build records are incomplete"):
            self.verify()

    def test_merge_uses_actual_ordered_parents_and_recomputed_tree(self):
        original = self.context["sourceSha"]
        (self.root / "source-change").write_text("source")
        self.git("add", ".")
        self.git("commit", "-qm", "source change")
        source = self.git("rev-parse", "HEAD")
        self.git("checkout", "--detach", original)
        (self.root / "base-change").write_text("base")
        self.git("add", ".")
        self.git("commit", "-qm", "base change")
        base = self.git("rev-parse", "HEAD")
        tree = self.git("merge-tree", "--write-tree", base, source)
        merge = self.git(
            "commit-tree", tree, "-p", base, "-p", source, input="fixture merge\n"
        )
        self.git("checkout", "--detach", merge)
        self.bind_context(source=source, base=base)
        self.build_receipt()
        self.verify()
        wrong = self.git(
            "commit-tree", tree, "-p", source, "-p", base, input="wrong parents\n"
        )
        self.git("checkout", "--detach", wrong)
        with self.assertRaisesRegex(EvidenceError, "ordered"):
            self.bind_context(source=source, base=base)
        wrong_tree = self.git("rev-parse", base + "^{tree}")
        wrong = self.git(
            "commit-tree", wrong_tree, "-p", base, "-p", source, input="wrong tree\n"
        )
        self.git("checkout", "--detach", wrong)
        with self.assertRaisesRegex(EvidenceError, "recomputed merge"):
            self.bind_context(source=source, base=base)

    def test_actual_execution_owner_records_deadline_and_clean_source(self):
        script = Path(qualification.__file__).with_name("hepta_ci_exec.py")
        destination = self.root / "scripts/hepta_ci_exec.py"
        destination.parent.mkdir()
        shutil.copyfile(script, destination)
        self.git("add", ".")
        self.git("commit", "-qm", "actual recorder fixture")
        self.bind_context()
        code = "import unittest; exec('class Fixture(unittest.TestCase):\\n def test_actual_assertion(self): self.assertEqual(2+2,4)'); unittest.main()"
        spec = qualification.CommandSpec(
            "fixture-actual-unittest", (sys.executable, "-c", code), 30, 1
        )
        output = self.evidence / "actual-recorder.json"
        result = subprocess.run(
            [
                sys.executable,
                str(destination),
                "--output",
                str(output),
                "--minimum-tests",
                "1",
                "--timeout-seconds",
                "30",
                "--",
                *spec.argv,
            ],
            cwd=self.root / "codex-rs",
            env={
                **os.environ,
                "SOURCE_SHA": self.context["sourceSha"],
                "TESTED_SHA": self.context["candidateSha"],
                "BASE_SHA": "",
                "HEPTA_CI_LANE": "source-head",
                "GITHUB_RUN_ID": "1234",
                "GITHUB_RUN_ATTEMPT": "2",
                "GITHUB_JOB": "exact-head",
            },
            capture_output=True,
        )
        self.assertEqual(
            result.returncode, 0, result.stdout.decode() + result.stderr.decode()
        )
        qualification.verify_record(
            self.evidence,
            inventory_entry(self.evidence, output.name),
            spec,
            self.context,
            self.before,
            self.root,
        )


if __name__ == "__main__":
    unittest.main()
