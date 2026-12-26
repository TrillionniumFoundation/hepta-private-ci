"""Coverage, immutable-source, helper relocation, and required fan-in regressions."""

import copy
import json
import os
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import patch

import hepta_ci_archive as archive


class ArchiveCoverageTests(unittest.TestCase):
    def test_inventory_uses_nextest_filters_and_ignore_policy(self):
        value = {
            "rust-suites": {
                "binary": {
                    "testcases": {
                        "run": {
                            "ignored": False,
                            "filter-match": {"status": "matches"},
                        },
                        "ignored": {
                            "ignored": True,
                            "filter-match": {"status": "matches"},
                        },
                        "other-shard": {
                            "ignored": False,
                            "filter-match": {"status": "mismatch"},
                        },
                    }
                }
            }
        }
        self.assertEqual(archive.inventory(value), [["binary", "run"]])

    def test_partition_union_is_exact_and_disjoint(self):
        whole = [["binary", str(index)] for index in range(16)]
        parts = [whole[index::4] for index in range(4)]
        archive.validate_coverage(whole, parts)
        for changed in (
            parts[:3],
            [[], *parts[1:]],
            [parts[0] + parts[1][:1], *parts[1:]],
            [parts[0][1:], *parts[1:]],
            [parts[0] + [["unknown", "test"]], *parts[1:]],
        ):
            with self.subTest(parts=changed), self.assertRaises(ValueError):
                archive.validate_coverage(whole, changed)


class ArchiveWorkflowTests(unittest.TestCase):
    def bootstrap(self, needs, full):
        root = Path(__file__).resolve().parents[1]
        workflow = (root / ".github/workflows/hepta-scoped-native.yml").read_text()
        block = workflow.split(
            "name: Require both preparation and every execution shard\n", 1
        )[1]
        block = block.split("        run: |\n", 1)[1].split("      - name:", 1)[0]
        command = "\n".join(line[10:] for line in block.splitlines())
        return subprocess.run(
            ["bash", "-euc", command],
            cwd=root,
            env={
                **os.environ,
                "NEEDS": json.dumps(needs),
                "FULL_WORKSPACE": full,
                "PYTHONPATH": str(root / "scripts"),
            },
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
        )

    def test_real_workflow_rejects_a_failed_or_missing_matrix_before_admission(self):
        needs = {"prepare": {"result": "success"}, "shard": {"result": "success"}}
        for full in ("true", "false"):
            self.assertEqual(self.bootstrap(needs, full).returncode, 0)
        for result in ("failure", "cancelled", "skipped"):
            with self.subTest(result=result):
                self.assertNotEqual(
                    self.bootstrap(
                        {**needs, "shard": {"result": result}}, "true"
                    ).returncode,
                    0,
                )
        self.assertNotEqual(
            self.bootstrap({"prepare": {"result": "success"}}, "true").returncode, 0
        )

    def test_real_workflow_requires_an_explicit_archive_decision(self):
        needs = {"prepare": {"result": "success"}, "shard": {"result": "success"}}
        for full in ("", "TRUE", "0"):
            with self.subTest(full=full):
                self.assertNotEqual(self.bootstrap(needs, full).returncode, 0)


class ArchiveIdentityTests(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        self.root = Path(self.directory.name) / "source"
        self.root.mkdir()
        self.git("init", "-q")
        self.git("config", "user.email", "archive@example.invalid")
        self.git("config", "user.name", "Archive fixture")
        (self.root / "input").write_text("frozen\n")
        self.git("add", "input")
        self.git("commit", "-qm", "fixture")
        self.sha = self.git("rev-parse", "HEAD")
        self.tree = self.git("rev-parse", "HEAD^{tree}")
        self.output = Path(self.directory.name) / "archive"
        self.results = Path(self.directory.name) / "results"
        self.tests = [["binary", str(index)] for index in range(4)]
        self.manifest = {
            "schema": archive.SCHEMA,
            "tested_sha": self.sha,
            "base_sha": self.sha,
            "tree": self.tree,
            "inventory": self.tests,
            "partitions": [[test] for test in self.tests],
            "packages": [],
            "helpers": [],
        }
        archive.write_json(self.output / archive.MANIFEST, self.manifest)
        self.digest = archive.runtime.file_digest(self.output / archive.MANIFEST)
        self.receipts = []
        for index in range(4):
            self.receipts.append(
                {
                    "index": index,
                    "manifest_sha256": self.digest,
                    "command_record": {
                        "source_sha": self.sha,
                        "tested_sha": self.sha,
                        "base_sha": self.sha,
                        "lane": "source-head",
                        "status": "passed",
                        "exit_code": 0,
                        "command_exit_code": 0,
                        "timed_out": False,
                        "output_limit_exceeded": False,
                        "minimum_tests": 1,
                        "observed_passed_tests": 1,
                        "observed_failed_tests": 0,
                        "before": {
                            "commit": self.sha,
                            "tree": self.tree,
                            "dirty": False,
                        },
                        "after": {
                            "commit": self.sha,
                            "tree": self.tree,
                            "dirty": False,
                        },
                        "command": [
                            "just",
                            "test",
                            "--partition",
                            f"hash:{index + 1}/4",
                        ],
                    },
                }
            )
        self.write_receipts(self.receipts)
        self.needs = {"prepare": {"result": "success"}, "shard": {"result": "success"}}

    def git(self, *args):
        return subprocess.check_output(
            ["git", "-C", str(self.root), *args], text=True
        ).strip()

    def write_receipts(self, receipts):
        for index, receipt in enumerate(receipts):
            archive.write_json(self.results / f"shard-{index}.json", receipt)

    def verify(self, needs=None):
        archive.verify_results(
            self.root,
            self.sha,
            self.sha,
            self.output,
            self.results,
            self.needs if needs is None else needs,
        )

    def test_complete_execution_receipts_pass(self):
        self.verify()

    def test_prepare_or_one_matrix_failure_cannot_pass(self):
        for name in self.needs:
            for result in ("failure", "cancelled", "skipped"):
                changed = copy.deepcopy(self.needs)
                changed[name]["result"] = result
                with (
                    self.subTest(name=name, result=result),
                    self.assertRaises(ValueError),
                ):
                    self.verify(changed)
        for changed in (
            {},
            {"prepare": {"result": "success"}},
            {**self.needs, "extra": {"result": "success"}},
        ):
            with self.subTest(needs=changed), self.assertRaises(ValueError):
                self.verify(changed)

    def test_missing_duplicate_and_foreign_partition_receipts_fail(self):
        (self.results / "shard-3.json").unlink()
        with self.assertRaisesRegex(ValueError, "four execution"):
            self.verify()
        self.write_receipts(self.receipts)
        for key, value in (("index", 0), ("manifest_sha256", "another-archive")):
            changed = copy.deepcopy(self.receipts)
            changed[3][key] = value
            self.write_receipts(changed)
            with self.subTest(key=key), self.assertRaises(ValueError):
                self.verify()

    def test_success_status_requires_real_completed_test_counts_and_identity(self):
        for key, value in (
            ("source_sha", "a" * 40),
            ("tested_sha", "b" * 40),
            ("base_sha", "c" * 40),
            ("lane", "base-merge"),
            ("status", "running"),
            ("exit_code", 1),
            ("command_exit_code", -9),
            ("timed_out", True),
            ("output_limit_exceeded", True),
            ("minimum_tests", 0),
            ("observed_passed_tests", 0),
            ("observed_passed_tests", 2),
            ("observed_passed_tests", True),
            ("observed_failed_tests", 1),
            ("after", {"commit": self.sha, "tree": self.tree, "dirty": True}),
            ("before", {"commit": self.sha, "tree": "d" * 40, "dirty": False}),
            ("command", ["just", "test", "--partition", "hash:1/4"]),
        ):
            changed = copy.deepcopy(self.receipts)
            changed[3]["command_record"][key] = value
            self.write_receipts(changed)
            with self.subTest(key=key), self.assertRaises(ValueError):
                self.verify()

    def test_archive_cannot_be_reused_by_another_revision_or_dirty_checkout(self):
        with self.assertRaises(ValueError):
            archive.load_manifest(self.root, self.sha, "a" * 40, self.output)
        (self.root / "input").write_text("changed\n")
        with self.assertRaises(subprocess.CalledProcessError):
            archive.load_manifest(self.root, self.sha, self.sha, self.output)

    def test_wrong_tree_in_manifest_is_rejected(self):
        archive.write_json(
            self.output / archive.MANIFEST, {**self.manifest, "tree": "b" * 40}
        )
        with self.assertRaisesRegex(ValueError, "identity"):
            self.verify()

    def test_output_cannot_pollute_the_source_checkout(self):
        with self.assertRaises(ValueError):
            archive.external_directory(self.root, self.root / "output")

    def test_corrupt_archive_fails_before_any_discovery_or_execution(self):
        (self.output / archive.ARCHIVE).write_bytes(b"archive")
        archive.write_json(
            self.output / archive.MANIFEST, {**self.manifest, "archive_sha256": "bad"}
        )
        with patch.object(archive, "list_tests") as discovery:
            with self.assertRaisesRegex(ValueError, "archive bytes"):
                archive.run_shard(
                    self.root, self.sha, self.sha, self.output, self.results, 0
                )
            discovery.assert_not_called()

    def test_relocation_requires_exact_helper_set_path_and_bytes(self):
        target = self.output / "target"
        binary = target / "debug/helper"
        binary.parent.mkdir(parents=True)
        binary.write_bytes(b"actual helper")
        helper = {
            "package": "owner",
            "target": "helper",
            "relative_path": "debug/helper",
            "sha256": archive.runtime.file_digest(binary),
        }
        manifest = {**self.manifest, "helpers": [helper]}
        plan = [{"package": "owner", "binaries": ["helper"]}]
        with patch.object(archive.runtime, "binary_plan", return_value=plan):
            relocated = archive.relocated_helpers(manifest, target)
            self.assertEqual(relocated[0]["path"], str(binary))
            for changed in (
                [],
                [helper, helper],
                [{**helper, "target": "other"}],
                [{**helper, "relative_path": "../outside"}],
                [{**helper, "sha256": "different"}],
            ):
                with self.subTest(helpers=changed), self.assertRaises(ValueError):
                    archive.relocated_helpers({**manifest, "helpers": changed}, target)


class ArchiveNativeBindingTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.root = Path(self.temporary.name) / "source"
        self.workspace = self.root / "codex-rs"
        self.target = Path(self.temporary.name) / "extracted" / "target"
        self.old_workspace = Path("/original/source/codex-rs")
        self.old_target = self.old_workspace / "target"
        owner = self.workspace / "linux-sandbox"
        (owner / "src").mkdir(parents=True)
        (owner / "Cargo.toml").write_text("[package]\nname='codex-linux-sandbox'\n")
        (owner / "src/main.rs").write_text("fn main() {}\n")
        paths = ("debug/codex-linux-sandbox", "debug/deps/first", "debug/deps/unselected")
        for name in paths:
            path = self.target / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(("binding-only fixture: " + name).encode())
            path.chmod(0o755)
        self.package_id = "original-codex-linux-sandbox-id"
        self.cargo = {
            "workspace_root": str(self.old_workspace),
            "target_directory": str(self.old_target),
            "workspace_members": [self.package_id],
            "packages": [{
                "id": self.package_id, "name": "codex-linux-sandbox",
                "manifest_path": str(self.old_workspace / "linux-sandbox/Cargo.toml"),
                "targets": [{
                    "name": "codex-linux-sandbox", "kind": ["bin"],
                    "src_path": str(self.old_workspace / "linux-sandbox/src/main.rs"),
                }],
            }],
        }
        self.binaries = {
            "rust-build-meta": {
                "target-directory": str(self.old_target),
                "non-test-binaries": {self.package_id: [{
                    "name": "codex-linux-sandbox", "kind": "bin-exe",
                    "path": paths[0],
                }]},
            },
            "rust-binaries": {
                name: {"binary-path": str(self.old_target / name)} for name in paths[1:]
            },
        }
        self.manifest = {
            "packages": ["codex-linux-sandbox"],
            "helpers": [{
                "package": "codex-linux-sandbox", "package_id": self.package_id,
                "target": "codex-linux-sandbox",
                "source_path": str(self.old_workspace / "linux-sandbox/src/main.rs"),
                "path": str(self.old_target / paths[0]),
                "target_directory": str(self.old_target),
                "relative_path": paths[0],
                "sha256": archive.runtime.file_digest(self.target / paths[0]),
            }],
        }
        self.metadata = self.target / "nextest"
        archive.write_json(self.metadata / "cargo-metadata.json", self.cargo)
        archive.write_json(self.metadata / "binaries-metadata.json", self.binaries)

    def bind(self):
        with patch.dict(os.environ, {}, clear=True):
            return archive.archived_native_binding(self.root, self.manifest, self.target)

    def test_complete_graph_and_original_metadata_are_preserved(self):
        originals = {path: path.read_bytes() for path in self.metadata.iterdir()}
        bound, _, frozen = self.bind()
        self.assertEqual(len(bound["files"]), 3)
        self.assertIn(str(self.target / "debug/deps/unselected"), bound["files"])
        self.assertEqual(
            bound["environment"]["CARGO_BIN_EXE_codex_linux_sandbox"],
            str(self.target / "debug/codex-linux-sandbox"),
        )
        archive.verify_archived_native_binding(bound, frozen)
        self.assertEqual({path: path.read_bytes() for path in originals}, originals)

    def test_metadata_escape_or_incomplete_owner_set_is_rejected(self):
        for mutate in ("escape", "owner_set"):
            with self.subTest(mutate=mutate):
                value = copy.deepcopy(self.binaries)
                if mutate == "escape":
                    value["rust-binaries"]["debug/deps/first"]["binary-path"] = "/outside/test"
                else:
                    self.manifest["packages"] = []
                archive.write_json(self.metadata / "binaries-metadata.json", value)
                with self.assertRaises(ValueError):
                    self.bind()
                self.manifest["packages"] = ["codex-linux-sandbox"]
        archive.write_json(self.metadata / "binaries-metadata.json", self.binaries)

    def test_runtime_wrong_source_or_external_binding_is_rejected(self):
        self.manifest["helpers"][0]["source_path"] = "/outside/main.rs"
        with self.assertRaises(ValueError):
            self.bind()
        self.manifest["helpers"][0]["source_path"] = str(
            self.old_workspace / "linux-sandbox/src/main.rs"
        )
        with patch.dict(os.environ, {"CARGO_BIN_EXE_codex_linux_sandbox": "/external/bin"}, clear=True):
            with self.assertRaises(ValueError):
                archive.archived_native_binding(self.root, self.manifest, self.target)

    def test_file_or_metadata_mutation_is_rejected_before_reuse(self):
        bound, _, frozen = self.bind()
        binary = self.target / "debug/deps/unselected"
        original = binary.read_bytes()
        binary.write_bytes(original + b"changed")
        with self.assertRaises(ValueError):
            archive.verify_archived_native_binding(bound, frozen)
        binary.write_bytes(original)
        bound, _, frozen = self.bind()
        (self.metadata / "binaries-metadata.json").write_bytes(b"{}")
        with self.assertRaises(ValueError):
            archive.verify_archived_native_binding(bound, frozen)


class ArchiveShardIntegrationTests(unittest.TestCase):
    def setUp(self):
        ArchiveNativeBindingTests.setUp(self)
        self.output = Path(self.temporary.name) / "archive"
        self.results = Path(self.temporary.name) / "receipts"
        self.output.mkdir()
        self.archive_path = self.output / archive.ARCHIVE
        self.archive_path.write_bytes(b"unit-only archive identity; extraction is a fixture")
        self.metadata_template = {p.name: p.read_bytes() for p in self.metadata.iterdir()}
        self.binary_template = {
            p.relative_to(self.target).as_posix(): (p.read_bytes(), p.stat().st_mode & 0o777)
            for p in self.target.rglob("*") if p.is_file() and self.metadata not in p.parents
        }
        self.all_tests = [["fixture-suite", "test_" + str(i)] for i in range(4)]
        self.manifest.update(
            schema=archive.SCHEMA, inventory=self.all_tests,
            partitions=[[x] for x in self.all_tests],
            archive_sha256=archive.runtime.file_digest(self.archive_path),
        )
        self.git("init", "-q")
        self.git("config", "user.email", "archive-integration@example.invalid")
        self.git("config", "user.name", "Archive integration fixture")
        self.git("config", "commit.gpgsign", "false")
        self.git("add", ".")
        self.git("commit", "-qm", "fixed source fixture")
        self.sha = self.git("rev-parse", "HEAD")
        self.manifest.update(
            tested_sha=self.sha, base_sha=self.sha, tree=self.git("rev-parse", "HEAD^{tree}")
        )
        archive.write_json(self.output / archive.MANIFEST, self.manifest)
        self.before = {p.relative_to(self.root).as_posix(): p.read_bytes()
                       for p in self.root.rglob("*") if p.is_file() and ".git" not in p.parts}

    def git(self, *args):
        return subprocess.check_output(
            ["git", "-C", str(self.root), *args], text=True
        ).strip()

    def list_fixture(self, workspace, arguments):
        self.assertEqual(workspace, self.workspace)
        self.assertEqual(arguments[-2:], ["--partition", "hash:1/4"])
        extracted = Path(arguments[arguments.index("--extract-to") + 1])
        target = extracted / "target"
        for relative, (raw, mode) in self.binary_template.items():
            path = target / relative
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(raw)
            path.chmod(mode)
        for name, raw in self.metadata_template.items():
            path = target / "nextest" / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(raw)
        return {"rust-suites": {"fixture-suite": {"testcases": {
            "test_0": {"ignored": False, "filter-match": {"status": "matches"}}
        }}}}

    def test_shard_calls_current_executor_and_full_reuse_route(self):
        import importlib.util
        spec = importlib.util.spec_from_file_location(
            "archive_nextest_route", Path(archive.__file__).with_name("run-nextest.py")
        )
        nextest = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(nextest)
        expected_environment = {
            "SOURCE_SHA": self.sha, "TESTED_SHA": self.sha,
            "BASE_SHA": self.sha, "HEPTA_CI_LANE": "source-head",
        }
        seen = []

        def execution_boundary(command, log, *, timeout_seconds):
            self.assertEqual(timeout_seconds, 2100)
            self.assertEqual(command[0], "env")
            start = command.index("just")
            self.assertEqual(command[start:start + 2], ["just", "test"])
            args = command[start + 2:]
            self.assertEqual(args[-2:], ["--partition", "hash:1/4"])
            self.assertEqual(
                args[args.index("--workspace-remap") + 1], str(self.workspace)
            )
            assignments = dict(x.split("=", 1) for x in command[1:start])
            self.assertEqual(
                assignments["CARGO_BIN_EXE_codex_linux_sandbox"],
                str(self.results / "extracted-0/target/debug/codex-linux-sandbox"),
            )
            self.assertFalse(nextest.use_scoped_metadata(args, self.workspace))
            with patch.object(nextest.subprocess, "call", return_value=0) as dispatch:
                self.assertEqual(nextest.run(args), 0)
                dispatch.assert_called_once_with(
                    ["cargo", "nextest", "run", "--no-fail-fast", *args]
                )
            # The same reuse flags must NOT be admitted by the strict planner.
            with self.assertRaises(ValueError):
                nextest.planned_inventory(self.results / "must-not-exist.json", args)
            self.assertFalse((self.results / "must-not-exist.json").exists())
            seen.append(command)
            log.write_text("Summary 1 test run: 1 passed\n")
            passed, failed = archive.executor.observed_test_counts(log.read_text())
            return {
                "returncode": 0, "timed_out": False, "output_limit_exceeded": False,
                "observed_passed_tests": passed, "observed_failed_tests": failed,
            }

        previous = Path.cwd()
        try:
            os.chdir(self.root)
            with patch.dict(os.environ, expected_environment, clear=True), \
                 patch.object(archive.dependencies, "plan", return_value={
                     "full_workspace": True, "packages": self.manifest["packages"]
                 }) as plan, \
                 patch.object(archive, "list_tests", side_effect=self.list_fixture), \
                 patch.object(archive.executor, "execute_logged", side_effect=execution_boundary):
                status = archive.run_shard(
                    self.root, self.sha, self.sha, self.output, self.results, 0
                )
                plan.assert_called_once_with(self.root, self.sha, self.sha)
        finally:
            os.chdir(previous)
        self.assertEqual(status, 0)
        self.assertEqual(len(seen), 1)
        record = json.loads((self.results / "command-0.json").read_text())
        self.assertEqual(record["minimum_tests"], 1)
        self.assertEqual(record["observed_passed_tests"], 1)
        self.assertEqual(record["observed_failed_tests"], 0)
        self.assertEqual(record["before"], record["after"])
        self.assertEqual(record["before"]["commit"], self.sha)
        bound = json.loads((self.results / "native-bindings-0.json").read_text())
        self.assertEqual(len(bound["files"]), 3)
        self.assertIn(
            str(self.results / "extracted-0/target/debug/deps/unselected"), bound["files"]
        )
        for name, raw in self.metadata_template.items():
            self.assertEqual((self.results / "extracted-0/target/nextest" / name).read_bytes(), raw)
        self.assertEqual(
            {p.relative_to(self.root).as_posix(): p.read_bytes()
             for p in self.root.rglob("*") if p.is_file() and ".git" not in p.parts},
            self.before,
        )

    def test_shard_rejects_a_plan_with_a_different_owner_set_before_discovery(self):
        with patch.object(archive.dependencies, "plan", return_value={
            "full_workspace": True, "packages": []
        }), patch.object(archive, "list_tests") as discovery, \
                patch.object(archive.executor, "run") as execute:
            with self.assertRaisesRegex(ValueError, "complete Current workspace plan"):
                archive.run_shard(
                    self.root, self.sha, self.sha, self.output, self.results, 0
                )
        discovery.assert_not_called()
        execute.assert_not_called()


if __name__ == "__main__":
    unittest.main()
