"""Reject ambiguous or changed native artifacts without guessing producers."""

import copy
import json
import os
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import patch

from scripts import hepta_ci_native_binaries as native


class NativeBindingTests(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        self.root = Path(self.directory.name)
        self.target = self.root / "target"
        self.target.mkdir()
        for name in ("worker-host", "test-elf"):
            path = self.target / name
            path.write_bytes(b"#!/bin/sh\nexit 0\n")
            path.chmod(0o755)
        self.document = {
            "rust-build-meta": {
                "target-directory": str(self.target),
                "non-test-binaries": {
                    "producer": [
                        {
                            "kind": "bin-exe",
                            "name": "worker-host",
                            "path": "worker-host",
                        }
                    ]
                },
            },
            "rust-binaries": {
                "consumer::test": {"binary-path": str(self.target / "test-elf")}
            },
        }

    def test_exact_aliases_survive_the_original_shell(self):
        bound = native.bind_inventory(self.document, {})
        expected = {
            "CARGO_BIN_EXE_worker-host": str(self.target / "worker-host"),
            "CARGO_BIN_EXE_worker_host": str(self.target / "worker-host"),
        }
        self.assertEqual(bound["environment"], expected)
        value = subprocess.check_output(
            ["sh", "-c", 'printf %s "$CARGO_BIN_EXE_worker_host"'],
            env=os.environ | expected,
            text=True,
        )
        self.assertEqual(value, expected["CARGO_BIN_EXE_worker_host"])
        self.assertEqual(native.bind_inventory(self.document, expected), bound)

    def test_duplicate_producers_and_aliases_reject_even_same_file(self):
        for name in ("worker-host", "worker_host"):
            document = copy.deepcopy(self.document)
            document["rust-build-meta"]["non-test-binaries"]["another-producer"] = [
                {"kind": "bin-exe", "name": name, "path": "worker-host"}
            ]
            with (
                self.subTest(name=name),
                self.assertRaisesRegex(ValueError, "multiple native producers"),
            ):
                native.bind_inventory(document, {})

    def test_external_bindings_missing_paths_and_symlinks_reject(self):
        for key in (
            "CARGO_BIN_EXE_worker-host",
            "CARGO_BIN_EXE_worker_host",
            "NEXTEST_BIN_EXE_worker-host",
            "CARGO_BIN_EXE_unbuilt",
        ):
            with self.subTest(key=key), self.assertRaises(ValueError):
                native.bind_inventory(self.document, {key: "/unrelated"})
        binary = self.document["rust-build-meta"]["non-test-binaries"]["producer"][0]
        (self.target / "alias").symlink_to(self.target / "worker-host")
        for path in (
            "alias",
            "absent",
            "../target/worker-host",
            str(self.target / "worker-host"),
        ):
            binary["path"] = path
            with self.subTest(path=path), self.assertRaises((OSError, ValueError)):
                native.bind_inventory(self.document, {})

    def test_library_only_inventory_and_both_binary_mutations(self):
        document = copy.deepcopy(self.document)
        document["rust-build-meta"]["non-test-binaries"] = {}
        self.assertEqual(native.bind_inventory(document, {})["environment"], {})
        for name in ("worker-host", "test-elf"):
            bound = native.bind_inventory(self.document, {})
            (self.target / name).write_bytes(b"#!/bin/sh\nexit 1\n")
            with (
                self.subTest(name=name),
                self.assertRaisesRegex(ValueError, "changed after inventory"),
            ):
                native.verify_files(bound)

    def test_run_preserves_argv_empty_mapping_failure_and_post_run_mutation(self):
        command = ["just", "test", "--locked", "-p", "consumer"]
        for outcome in (0, 100, "changed", "inventory"):
            calls = []
            output = self.root / f"{outcome}.json"
            document = copy.deepcopy(self.document)
            document["rust-build-meta"]["non-test-binaries"] = {}

            def execute(root, tested, argv, record, environment):
                calls.append(argv)
                if len(calls) == 1:
                    Path(argv[2]).write_text(json.dumps(document))
                    return 0
                if outcome == "changed":
                    (self.target / "test-elf").write_bytes(b"replaced")
                    return 0
                if outcome == "inventory":
                    Path(str(output) + ".native.json").write_text("{}")
                    return 0
                return outcome

            with (
                patch.object(native, "stage", side_effect=execute),
                patch.dict(os.environ, {}, clear=True),
            ):
                code = native.run_planned_tests(
                    self.root / "checkout", command, "a" * 40, output
                )
            self.assertEqual(
                calls,
                [
                    [
                        "just",
                        "test-planned-binaries",
                        str(output) + ".native.json",
                        *command[2:],
                    ],
                    command,
                ],
            )
            self.assertEqual(code, 2 if isinstance(outcome, str) else outcome)
            state = json.loads(Path(str(output) + ".bindings.json").read_text())
            self.assertEqual(state["status"], "passed" if outcome == 0 else "failed")


class CurrentRuntimeBindingTests(unittest.TestCase):
    def setUp(self):
        NativeBindingTests.setUp(self)
        self.workspace = self.root / "workspace"
        owner = self.workspace / "cli"
        (owner / "src").mkdir(parents=True)
        (owner / "Cargo.toml").write_text(
            '[package]\nname="codex-cli"\nversion="0.1.0"\n'
        )
        source = owner / "src/main.rs"
        source.write_text("fn main() {}\n")
        executable = self.target / "codex"
        executable.write_bytes(b"#!/bin/sh\nexit 0\n")
        executable.chmod(0o755)
        self.plan = [
            {"package": "codex-cli", "manifest": "cli/Cargo.toml", "binaries": ["codex"]}
        ]
        self.artifact = {
            "package": "codex-cli",
            "package_id": f"path+{owner.as_uri()}#codex-cli@0.1.0",
            "target": "codex",
            "source_path": str(source),
            "path": str(executable),
            "target_directory": str(self.target),
            "sha256": native.file_state(executable, self.target)["sha256"],
        }

    def bind(self, *, document=None, artifacts=None, plan=None, environment=None):
        return native.bind_inventory(
            self.document if document is None else document,
            {} if environment is None else environment,
            runtime_artifacts=[self.artifact] if artifacts is None else artifacts,
            runtime_plan=self.plan if plan is None else plan,
            workspace=self.workspace,
        )

    def test_default_rejects_environment_only_but_explicit_producer_is_bound(self):
        environment = {"CARGO_BIN_EXE_codex": self.artifact["path"]}
        with self.assertRaises(ValueError):
            native.bind_inventory(self.document, environment)
        bound = self.bind(environment=environment)
        self.assertEqual(bound["environment"]["CARGO_BIN_EXE_codex"], self.artifact["path"])
        self.assertEqual(bound["runtime_artifacts"], [self.artifact])
        self.assertIn(str(self.target / "test-elf"), bound["files"])
        native.verify_files(bound)
        (self.target / "codex").write_bytes(b"changed runtime binary")
        with self.assertRaisesRegex(ValueError, "changed after inventory"):
            native.verify_files(bound)

    def test_owner_target_hash_source_and_unknown_fields_reject(self):
        mutations = (
            ("package", "another-owner"),
            ("package_id", ""),
            ("target", "undeclared"),
            ("source_path", str(self.target / "test-elf")),
            ("sha256", "0" * 64),
            ("target_directory", str(self.root)),
            ("path", str(self.target / "absent")),
            ("untrusted", True),
        )
        for key, value in mutations:
            artifact = self.artifact | {key: value}
            with self.subTest(key=key), self.assertRaises((OSError, ValueError)):
                self.bind(artifacts=[artifact])
        for artifacts in ([], [self.artifact, self.artifact]):
            with self.subTest(artifacts=artifacts), self.assertRaises(ValueError):
                self.bind(artifacts=artifacts)
        for plan in (
            [],
            [self.plan[0] | {"package": "another-owner"}],
            [self.plan[0] | {"manifest": "../cli/Cargo.toml"}],
            [self.plan[0] | {"trusted": True}],
        ):
            with self.subTest(plan=plan), self.assertRaises(ValueError):
                self.bind(plan=plan)

    def test_overlap_requires_same_package_id_target_and_path(self):
        document = copy.deepcopy(self.document)
        binary = {"kind": "bin-exe", "name": "codex", "path": "codex"}
        document["rust-build-meta"]["non-test-binaries"][self.artifact["package_id"]] = [binary]
        self.assertEqual(
            self.bind(document=document)["environment"]["CARGO_BIN_EXE_codex"],
            self.artifact["path"],
        )
        for owner, name, path in (
            ("different-package", "codex", "codex"),
            (self.artifact["package_id"], "codex", "worker-host"),
        ):
            changed = copy.deepcopy(self.document)
            changed["rust-build-meta"]["non-test-binaries"][owner] = [
                {"kind": "bin-exe", "name": name, "path": path}
            ]
            with self.subTest(owner=owner, path=path), self.assertRaises(ValueError):
                self.bind(document=changed)

    def test_explicit_producer_does_not_authorize_unknown_or_changed_environment(self):
        for key, value in (
            ("CARGO_BIN_EXE_unknown", self.artifact["path"]),
            ("NEXTEST_BIN_EXE_unknown", self.artifact["path"]),
            ("CARGO_BIN_EXE_codex", "/unverified/codex"),
            ("NEXTEST_BIN_EXE_codex", "/unverified/codex"),
        ):
            with self.subTest(key=key), self.assertRaises(ValueError):
                self.bind(environment={key: value})
        bound = self.bind(environment={"NEXTEST_BIN_EXE_codex": self.artifact["path"]})
        self.assertEqual(bound["environment"]["CARGO_BIN_EXE_codex"], self.artifact["path"])

    def test_source_and_executable_aliases_remain_rejected(self):
        (self.target / "codex-alias").symlink_to(self.target / "codex")
        source = Path(self.artifact["source_path"])
        alias = source.with_name("alias.rs")
        alias.symlink_to(source)
        for artifact in (
            self.artifact | {"path": str(self.target / "codex-alias")},
            self.artifact | {"source_path": str(alias)},
        ):
            with self.subTest(artifact=artifact), self.assertRaises(ValueError):
                self.bind(artifacts=[artifact])


if __name__ == "__main__":
    unittest.main()
