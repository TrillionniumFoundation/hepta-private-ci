"""Tests for real helper artifact selection and nextest's unchanged invocation."""

import copy
import importlib.util
import json
import os
from pathlib import Path
import tempfile
import unittest
from unittest import mock

SPEC = importlib.util.spec_from_file_location(
    "run_nextest_native_helper_tests", Path(__file__).with_name("run-nextest.py")
)
RUNNER = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(RUNNER)


class NativeHelperSelectionTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory(prefix="hepta-native-helper-unit-")
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name)
        self.workspace = self.root / "codex-rs"
        self.workspace.mkdir()
        self.file_patch = mock.patch.object(
            RUNNER, "__file__", str(self.root / "scripts/run-nextest.py")
        )
        self.file_patch.start()
        self.addCleanup(self.file_patch.stop)

    def test_selection_preserves_scoped_packages_and_reused_builds(self):
        cases = [
            (["-p", "codex-hepta-neuron"], True),
            (["-pcodex-hepta-neuron"], True),
            (["--package=codex-hepta-neuron"], True),
            (["-p", "codex-hepta-infer-core"], False),
            (["-p", "codex-hepta-infer-core", "--", "-pcodex-hepta-neuron"], False),
            (["-p", "codex-hepta-*"], True),
            (["-p", "path+file:///repo#codex-hepta-neuron@0.0.0"], True),
            (["--workspace"], True),
            (["--workspace", "--exclude", "codex-hepta-neuron"], False),
            (["-p", "codex-hepta-neuron", "--help"], False),
            (["--archive-file=prior.tar.zst"], False),
            (["--binaries-metadata", "prior.json"], False),
            (
                ["-p", "codex-hepta-neuron", "--target", "aarch64-pc-windows-msvc"],
                False,
            ),
        ]
        with mock.patch.object(RUNNER.sys, "platform", "linux"):
            for args, expected in cases:
                with self.subTest(args=args):
                    self.assertEqual(
                        RUNNER.native_helper_requested(args, self.workspace), expected
                    )

    def test_thread_reservations_keep_graph_free_metadata_strict(self):
        def document(value, expression="package(codex-hepta-neuron)"):
            return {
                "profile": {
                    "default": {
                        "overrides": [{"filter": expression, "threads-required": value}]
                    }
                }
            }

        for value in (1, 4, "num-test-threads"):
            with self.subTest(value=value):
                self.assertTrue(RUNNER.graph_free_config_document(document(value)))
        for value in (0, -1, True, False, "all", "4", "deps(other)", {"count": 1}):
            with self.subTest(value=value):
                self.assertFalse(RUNNER.graph_free_config_document(document(value)))
        self.assertFalse(
            RUNNER.graph_free_config_document(
                document("num-test-threads", "deps(other)")
            )
        )

    def test_manifest_and_platform_boundaries_are_preserved(self):
        with mock.patch.object(RUNNER.sys, "platform", "linux"):
            self.assertFalse(RUNNER.native_helper_requested([], self.root))
            self.assertTrue(
                RUNNER.native_helper_requested(
                    ["--manifest-path", "codex-rs/Cargo.toml", "-pcodex-hepta-neuron"],
                    self.root,
                )
            )
            self.assertFalse(
                RUNNER.native_helper_requested(
                    ["--manifest-path", "../elsewhere/Cargo.toml"],
                    self.workspace,
                )
            )
        with mock.patch.object(RUNNER.sys, "platform", "win32"):
            self.assertFalse(RUNNER.native_helper_requested([], self.workspace))
            self.assertTrue(
                RUNNER.native_helper_requested(
                    ["--target=x86_64-unknown-linux-gnu", "-pcodex-hepta-neuron"],
                    self.workspace,
                )
            )

    def test_build_preserves_cargo_resources_and_does_not_rewrite_test_args(self):
        args = [
            "-pcodex-hepta-neuron",
            "--cargo-profile=ci-test",
            "--profile",
            "local",
            "-j2",
            "--target",
            "aarch64-unknown-linux-gnu",
            "--target-dir",
            "target with spaces",
            "--locked",
            "--offline",
            "--config",
            "build.incremental=false",
            "--features",
            "qualification-owned-file-read",
            "-E",
            "test(cell_joint_generation)",
            "--",
            "--ignored",
        ]
        original = args[:]
        command = RUNNER.native_helper_build_command(args, self.workspace)
        self.assertEqual(args, original)
        self.assertEqual(command[:2], ["cargo", "build"])
        self.assertIn(RUNNER.JOINT_HELPER_PACKAGE, command)
        for option, value in [
            ("--profile", "ci-test"),
            ("-j", "2"),
            ("--target", "aarch64-unknown-linux-gnu"),
            ("--target-dir", "target with spaces"),
            ("--config", "build.incremental=false"),
        ]:
            self.assertEqual(command[command.index(option) + 1], value)
        self.assertIn("--locked", command)
        self.assertIn("--offline", command)
        self.assertNotIn("local", command)
        self.assertNotIn("--features", command)
        self.assertNotIn("-E", command)
        self.assertNotIn("--ignored", command)
        default = RUNNER.native_helper_build_command([], self.workspace)
        self.assertEqual(default[-2:], ["--profile", "test"])
        release = RUNNER.native_helper_build_command(["--release"], self.workspace)
        self.assertIn("--release", release)
        self.assertNotIn("--profile", release)


class NativeHelperArtifactTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory(prefix="hepta-helper-artifact-unit-")
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name)
        self.source = self.root / "original.rs"
        self.source.write_text("fn main() {}\n")
        self.executable = self.root / "compiler-reported-output"
        self.executable.write_bytes(b"unit artifact path fixture")
        self.artifact = {
            "reason": "compiler-artifact",
            "target": {
                "name": RUNNER.JOINT_HELPER_BINARY,
                "kind": ["bin"],
                "src_path": str(self.source),
            },
            "profile": {"test": False},
            "executable": str(self.executable),
        }
        self.finished = {"reason": "build-finished", "success": True}

    def encode(self, messages):
        return "".join(json.dumps(message) + "\n" for message in messages)

    def test_accepts_only_the_original_successful_non_test_binary(self):
        metadata = self.encode([self.artifact, self.finished])
        self.assertEqual(
            RUNNER.native_helper_executable(metadata, self.source), str(self.executable)
        )
        mutations = [
            (
                "source",
                lambda row: row["target"].update(src_path=str(self.root / "other.rs")),
            ),
            ("kind", lambda row: row["target"].update(kind=["example"])),
            ("test harness", lambda row: row["profile"].update(test=True)),
            ("missing executable", lambda row: row.pop("executable")),
            (
                "relative executable",
                lambda row: row.update(executable="guessed-target"),
            ),
            (
                "absent executable",
                lambda row: row.update(executable=str(self.root / "absent")),
            ),
            ("other name", lambda row: row["target"].update(name="other-binary")),
        ]
        for label, mutate in mutations:
            with self.subTest(label=label):
                artifact = copy.deepcopy(self.artifact)
                mutate(artifact)
                with self.assertRaises(ValueError):
                    RUNNER.native_helper_executable(
                        self.encode([artifact, self.finished]), self.source
                    )

    def test_rejects_missing_failed_duplicate_and_oversized_metadata(self):
        messages = [
            [],
            [self.artifact],
            [self.artifact, {"reason": "build-finished", "success": False}],
            [self.artifact, self.artifact, self.finished],
            [self.artifact, self.finished, self.finished],
            [[], self.finished],
        ]
        for rows in messages:
            with self.subTest(rows=rows), self.assertRaises(ValueError):
                RUNNER.native_helper_executable(self.encode(rows), self.source)
        with mock.patch.object(RUNNER, "MAX_HELPER_METADATA_BYTES", 4):
            with self.assertRaises(ValueError):
                RUNNER.native_helper_executable(" " * 5, self.source)

    def test_nextest_receives_observed_path_and_original_environment(self):
        command = ["cargo", "nextest", "run", "--no-fail-fast", "-pcodex-hepta-neuron"]
        args = ["-pcodex-hepta-neuron", "--cargo-profile=ci-test", "-j2"]
        calls = []

        def call(argv, **kwargs):
            calls.append((argv[:], kwargs))
            if argv[:2] == ["cargo", "build"]:
                kwargs["stdout"].write(self.encode([self.artifact, self.finished]))
                return 0
            return 7

        with (
            mock.patch.object(RUNNER, "native_helper_requested", return_value=True),
            mock.patch.object(
                RUNNER,
                "native_helper_executable",
                wraps=lambda text, source: RUNNER_NATIVE_EXECUTABLE(text, self.source),
            ),
            mock.patch.object(RUNNER.subprocess, "call", side_effect=call),
            mock.patch.dict(
                os.environ, {"CARGO_BUILD_JOBS": "2", "NEXTEST_PROFILE": "local"}
            ),
        ):
            before = os.environ.copy()
            self.assertEqual(RUNNER.call_nextest(command, args), 7)
            self.assertEqual(os.environ.copy(), before)
        self.assertEqual(len(calls), 2)
        self.assertEqual(calls[1][0], command)
        environment = calls[1][1]["env"]
        self.assertEqual(environment["CARGO_BUILD_JOBS"], "2")
        self.assertEqual(environment["NEXTEST_PROFILE"], "local")
        for prefix in ("CARGO_BIN_EXE_", "NEXTEST_BIN_EXE_"):
            for name in ("hepta-joint-propose", "hepta_joint_propose"):
                self.assertEqual(environment[prefix + name], str(self.executable))

    def test_failed_helper_build_stops_before_nextest(self):
        command = ["cargo", "nextest", "run"]
        with (
            mock.patch.object(RUNNER, "native_helper_requested", return_value=True),
            mock.patch.object(RUNNER.subprocess, "call", return_value=13) as call,
        ):
            self.assertEqual(RUNNER.call_nextest(command, []), 13)
        self.assertEqual(call.call_count, 1)
        self.assertEqual(call.call_args.args[0][:2], ["cargo", "build"])

    def test_unrelated_invocation_keeps_original_call_shape(self):
        command = ["cargo", "nextest", "run", "-pcodex-hepta-infer-core"]
        with (
            mock.patch.object(RUNNER, "native_helper_requested", return_value=False),
            mock.patch.object(RUNNER.subprocess, "call", return_value=6) as call,
        ):
            self.assertEqual(RUNNER.call_nextest(command, []), 6)
        call.assert_called_once_with(command)


RUNNER_NATIVE_EXECUTABLE = RUNNER.native_helper_executable

if __name__ == "__main__":
    unittest.main()
