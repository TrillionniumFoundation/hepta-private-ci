"""Exercise scoped test execution against a real, dependency-free workspace."""

import contextlib
import importlib.util
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest
import xml.etree.ElementTree as ET
from unittest.mock import patch

SPEC = importlib.util.spec_from_file_location(
    "run_nextest", Path(__file__).with_name("run-nextest.py")
)
RUNNER = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(RUNNER)


class FilterMetadataStrategyTests(unittest.TestCase):
    def test_graph_words_inside_matchers_do_not_become_dependencies(self):
        for expression in (
            "test(deps) | test(rdeps)",
            r"test(/deps\(opaque\)|rdeps\(opaque\)/) & !test(/never/)",
            r"test(~left\)right) | test(#a\,b*)",
            r"test(=unicode\u{4e00})",
            "not (package(hepta-nextest-fixture) - test(absent)) + none()",
        ):
            with self.subTest(expression=expression):
                self.assertTrue(RUNNER.graph_free_filter(expression))

    def test_graph_expansion_unknown_and_opaque_syntax_keep_full_metadata(self):
        for expression in (
            "deps(hepta-nextest-fixture)",
            "test(actual_test) | rdeps(hepta-nextest-fixture)",
            "default()",
            "future_predicate(actual_test)",
            "test(actual_test))",
            "test(actual_test) &",
            "test(/unterminated)",
            r"test(invalid\q)",
            r"test(invalid\u{110000})",
            "test(a,b)",
            "!" * 1000 + "all()",
            "(" * 1000 + "all()" + ")" * 1000,
            "test(" + "a" * 16385 + ")",
        ):
            with self.subTest(expression=expression):
                self.assertFalse(RUNNER.graph_free_filter(expression))

    def test_filter_flag_forms_multiple_filters_and_test_arguments(self):
        for args in (
            ["-E", "test(actual_test)"],
            ["-Etest(actual_test)"],
            ["-E=test(actual_test)"],
            ["--filterset", "test(actual_test)"],
            ["--filterset=test(actual_test)"],
        ):
            with self.subTest(args=args):
                self.assertEqual(RUNNER.filtersets(args), ["test(actual_test)"])
        self.assertEqual(RUNNER.filtersets(["--", "-E", "deps(opaque)"]), [])
        self.assertIsNone(RUNNER.filtersets(["-E"]))
        self.assertIsNone(RUNNER.filtersets(["--filterset", "--"]))
        self.assertEqual(
            RUNNER.filtersets(["-Etest(actual_test)", "--filterset=deps(opaque)"]),
            ["test(actual_test)", "deps(opaque)"],
        )

    def test_planned_inventory_rejects_nonplanner_arguments_before_building(self):
        for args in (
            [],
            ["--workspace"],
            ["--locked"],
            ["--locked", "-p", "name", "--features", "extra"],
            ["--locked", "-p", "name", "-p", "name"],
            ["--locked", "-p", "*"],
        ):
            with self.subTest(args=args), self.assertRaises(ValueError):
                RUNNER.planned_inventory("must-not-be-written.json", args)

    def test_planned_inventory_accepts_only_the_existing_selected_v8_feature(self):
        with tempfile.TemporaryDirectory() as directory:
            allowed = (
                ["--locked", "-p", "codex-v8-poc", "--features", "codex-v8-poc/sandbox"],
                ["--locked", "-p", "consumer", "-p", "codex-v8-poc", "--features", "codex-v8-poc/sandbox"],
                ["--locked", "--workspace", "--features", "codex-v8-poc/sandbox"],
            )
            for index, args in enumerate(allowed):
                with self.subTest(args=args), patch.object(RUNNER, "invoke", return_value=0) as invoke:
                    self.assertEqual(RUNNER.planned_inventory(Path(directory) / str(index), args), 0)
                    self.assertEqual(invoke.call_args.args[0], args)
                    self.assertEqual(
                        invoke.call_args.args[1],
                        ["list", "--list-type", "binaries-only", "--message-format", "json"],
                    )
            rejected = (
                ["--locked", "-p", "consumer", "--features", "codex-v8-poc/sandbox"],
                ["--locked", "-p", "codex-v8-poc", "--features", "sandbox"],
                ["--locked", "-p", "codex-v8-poc", "--features", "codex-v8-poc/sandbox,other"],
                ["--locked", "--workspace", "--all-features"],
                ["--locked", "-p", "codex-v8-poc", "--features", "codex-v8-poc/sandbox", "--lib"],
            )
            for args in rejected:
                with self.subTest(args=args), self.assertRaises(ValueError):
                    RUNNER.planned_inventory(Path(directory) / "rejected", args)
            self.assertFalse((Path(directory) / "rejected").exists())


    def test_hash_partition_inventory_keeps_full_scope_and_existing_v8_feature(self):
        with tempfile.TemporaryDirectory() as directory:
            for feature in ([], ["--features", "codex-v8-poc/sandbox"]):
                for index in range(1, 5):
                    selectors = ["--locked", "--workspace", *feature]
                    args = [*selectors, "--partition", f"hash:{index}/4"]
                    output = Path(directory) / f"{bool(feature)}-{index}.json"
                    with self.subTest(args=args), patch.object(RUNNER, "invoke", return_value=0) as invoke:
                        self.assertEqual(RUNNER.planned_inventory(output, args), 0)
                        self.assertEqual(invoke.call_args.args[0], selectors)
                        self.assertEqual(invoke.call_args.args[1],
                            ["list", "--list-type", "binaries-only", "--message-format", "json"])
                        self.assertEqual(args[-2:], ["--partition", f"hash:{index}/4"])

    def test_hash_partition_inventory_rejects_malformed_or_narrowed_scope(self):
        rejected = [
            ["--locked", "-p", "consumer", "--partition", "hash:1/4"],
            ["--locked", "--workspace", "--partition", "hash:0/4"],
            ["--locked", "--workspace", "--partition", "hash:4/2"],
            ["--locked", "--workspace", "--partition", "hash:1/1"],
            ["--locked", "--workspace", "--partition", "hash:1/5"],
            ["--locked", "--workspace", "--partition", "count:1/4"],
            ["--locked", "--workspace", "--partition", "hash:1/4", "--partition", "hash:2/4"],
            ["--locked", "--workspace", "--partition"],
            ["--locked", "--workspace", "--partition=hash:1/4"],
            ["--locked", "--workspace", "--features", "other", "--partition", "hash:1/4"],
        ]
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory) / "rejected.json"
            for args in rejected:
                with self.subTest(args=args), self.assertRaises(ValueError):
                    RUNNER.planned_inventory(output, args)
                self.assertFalse(output.exists())

    def test_native_planner_keeps_hash_partition_on_actual_test_command(self):
        import json
        from scripts import hepta_ci_native_binaries as native
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            checkout = root / "checkout"
            target = root / "target"
            checkout.mkdir()
            target.mkdir()
            harness = target / "original-test"
            harness.write_bytes(b"unit-test executable fixture")
            harness.chmod(0o755)
            inventory = {
                "rust-build-meta": {"target-directory": str(target), "non-test-binaries": {}},
                "rust-binaries": {"original-test": {"binary-path": str(harness)}},
            }
            actual = []
            stages = []
            command = ["just", "test", "--locked", "--workspace", "--features",
                       "codex-v8-poc/sandbox", "--partition", "hash:2/4"]
            def process(argv, **kwargs):
                actual.append(argv)
                if argv[:3] == ["cargo", "nextest", "list"]:
                    kwargs["stdout"].write(json.dumps(inventory).encode())
                    return 0
                self.assertEqual(argv[:3], ["cargo", "nextest", "run"])
                return 17
            def stage(_root, _tested, argv, _record, _environment):
                stages.append(argv)
                if argv[:2] == ["just", "test-planned-binaries"]:
                    return RUNNER.planned_inventory(argv[2], argv[3:])
                self.assertEqual(argv, command)
                return RUNNER.run(argv[2:])
            with (
                patch.object(native, "stage", side_effect=stage),
                patch.object(RUNNER.subprocess, "call", side_effect=process),
                patch.dict(os.environ, {}, clear=True),
            ):
                status = native.run_planned_tests(checkout, command, "a" * 40, root / "run.json")
            self.assertEqual(status, 17)
            self.assertEqual(stages[0][3:], command[2:])
            self.assertEqual(stages[1], command)
            self.assertEqual(actual[0], ["cargo", "nextest", "list", "--list-type",
                "binaries-only", "--message-format", "json", "--locked", "--workspace",
                "--features", "codex-v8-poc/sandbox"])
            self.assertEqual(actual[1], ["cargo", "nextest", "run", "--no-fail-fast", *command[2:]])

@unittest.skipUnless(
    shutil.which("cargo") and shutil.which("cargo-nextest"),
    "requires Cargo and nextest",
)
class ScopedNextestTests(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory(prefix="hepta-nextest-test-")
        self.addCleanup(self.directory.cleanup)
        self.root = Path(self.directory.name)
        (self.root / "src").mkdir()
        (self.root / "Cargo.toml").write_text(
            '[package]\nname="hepta-nextest-fixture"\nversion="0.1.0"\nedition="2024"\n[features]\nnegative=[]\n[workspace]\n'
        )
        (self.root / "src/lib.rs").write_text(
            '#[test]\nfn actual_test() { assert!(!cfg!(feature = "negative")); }\n'
        )
        self.commands = []
        actual_call = subprocess.call

        def observe(command, **kwargs):
            self.commands.append(command[:])
            with (self.root / "output.log").open("ab") as output:
                kwargs.setdefault("stdout", output)
                kwargs.setdefault("stderr", output)
                return actual_call(command, **kwargs)

        self.stack = contextlib.ExitStack()
        self.addCleanup(self.stack.close)
        self.stack.enter_context(contextlib.chdir(self.root))
        self.stack.enter_context(
            patch.dict(
                os.environ,
                {
                    "CARGO_TARGET_DIR": str(self.root / "target"),
                    "NEXTEST_PROFILE": "default",
                    "HEPTA_NEXTTEST_FULL_METADATA": "0",
                },
            )
        )
        self.stack.enter_context(
            patch.object(RUNNER.subprocess, "call", side_effect=observe)
        )

    def test_scoped_test_reaches_real_nextest_and_propagates_feature_failure(self):
        self.assertEqual(
            RUNNER.run(["-p", "hepta-nextest-fixture", "--offline", "--lib"]), 0
        )
        self.assertIn("--cargo-metadata", self.commands[-1])
        self.assertIn("1 test run: 1 passed", (self.root / "output.log").read_text())
        self.assertNotEqual(
            RUNNER.run(
                [
                    "-p",
                    "hepta-nextest-fixture",
                    "--offline",
                    "--lib",
                    "--features",
                    "negative",
                ]
            ),
            0,
        )
        self.assertIn("1 failed", (self.root / "output.log").read_text())

    def test_pure_test_filter_uses_scoped_metadata_and_no_tests_is_an_error(self):
        self.assertNotEqual(
            RUNNER.run(
                [
                    "-p",
                    "hepta-nextest-fixture",
                    "--offline",
                    "--lib",
                    "-E",
                    "test(absent)",
                ]
            ),
            0,
        )
        self.assertIn("--cargo-metadata", self.commands[-1])
        self.assertIn("no tests to run", (self.root / "output.log").read_text())

    def test_explicit_manifest_runs_the_selected_workspace_and_preserves_failures(self):
        alternate = self.root / "alternate"
        (alternate / "src").mkdir(parents=True)
        manifest = alternate / "Cargo.toml"
        manifest.write_text(
            '[package]\nname="hepta-nextest-alternate-fixture"\nversion="0.1.0"\nedition="2024"\n[features]\nnegative=[]\n[workspace]\n'
        )
        (alternate / "src/lib.rs").write_text(
            '#[test]\nfn alternate_test() { assert!(!cfg!(feature = "negative")); }\n'
        )
        for manifest_args in (
            ["--manifest-path", str(manifest)],
            [f"--manifest-path={manifest}"],
        ):
            with self.subTest(manifest_args=manifest_args):
                args = [
                    "-p",
                    "hepta-nextest-alternate-fixture",
                    *manifest_args,
                    "--offline",
                    "--lib",
                    "--retries",
                    "0",
                ]
                self.assertEqual(RUNNER.run(args), 0)
                self.assertIn("--cargo-metadata", self.commands[-1])
                self.assertNotEqual(RUNNER.run([*args, "--features", "negative"]), 0)
                self.assertIn("--cargo-metadata", self.commands[-1])
        output = (self.root / "output.log").read_text()
        self.assertIn("hepta-nextest-alternate-fixture", output)
        self.assertIn("1 failed", output)

    def test_explicit_manifest_junit_uses_workspace_store(self):
        alternate = self.root / "alternate"
        (alternate / "src").mkdir(parents=True)
        (alternate / ".config").mkdir()
        (alternate / "Cargo.toml").write_text(
            '[package]\nname="junit-location-fixture"\nversion="0.1.0"\nedition="2024"\n[workspace]\n'
        )
        (alternate / "src/lib.rs").write_text("#[test]\nfn actual_test() {}\n")
        (alternate / ".config/nextest.toml").write_text(
            '[profile.location.junit]\npath="junit.xml"\nreport-name="workspace-location"\n'
        )
        self.assertEqual(
            RUNNER.run(
                [
                    "--manifest-path",
                    str(alternate / "Cargo.toml"),
                    "-p",
                    "junit-location-fixture",
                    "--offline",
                    "--lib",
                    "--profile",
                    "location",
                ]
            ),
            0,
        )
        # The compiler target remains self.root/target. Nextest's default
        # store is rooted in the selected workspace, not CARGO_TARGET_DIR.
        junit = alternate / "target/nextest/location/junit.xml"
        self.assertTrue(junit.is_file())
        report = ET.parse(junit).getroot()
        self.assertEqual(report.get("name"), "workspace-location")
        self.assertEqual(report.get("tests"), "1")
        self.assertEqual(report.get("failures"), "0")
        self.assertFalse((self.root / "target/nextest/location/junit.xml").exists())

    def test_pure_filters_preserve_real_selection_and_feature_failure(self):
        for option in (
            ["-E", "package(hepta-nextest-fixture) & test(actual_test)"],
            ["-Etest(/actual_test|deps\\(opaque\\)/)"],
            ["-E=test(actual_test)"],
            ["--filterset=test(actual_test) & !test(absent)"],
        ):
            with self.subTest(option=option):
                args = ["-p", "hepta-nextest-fixture", "--offline", "--lib", *option]
                self.assertEqual(RUNNER.run(args), 0)
                self.assertIn("--cargo-metadata", self.commands[-1])
                with patch.dict(os.environ, {"HEPTA_NEXTTEST_FULL_METADATA": "1"}):
                    self.assertEqual(RUNNER.run(args), 0)
                self.assertNotIn("--cargo-metadata", self.commands[-1])
        self.assertEqual(
            (self.root / "output.log").read_text().count("1 test run: 1 passed"), 8
        )
        self.assertNotEqual(
            RUNNER.run(
                [
                    "-p",
                    "hepta-nextest-fixture",
                    "--offline",
                    "--features",
                    "negative",
                    "-Etest(actual_test)",
                ]
            ),
            0,
        )
        self.assertIn("--cargo-metadata", self.commands[-1])
        self.assertIn("1 failed", (self.root / "output.log").read_text())

    def test_dependency_opaque_and_config_filters_keep_normal_metadata(self):
        for expression, expected_success in (
            ("deps(hepta-nextest-fixture)", True),
            ("rdeps(hepta-nextest-fixture) & test(actual_test)", True),
            ("default()", True),
            ("future_predicate(actual_test)", False),
            ("test(actual_test))", False),
        ):
            with self.subTest(expression=expression):
                status = RUNNER.run(
                    [
                        "-p",
                        "hepta-nextest-fixture",
                        "--offline",
                        "--lib",
                        "-E",
                        expression,
                    ]
                )
                self.assertEqual(status == 0, expected_success)
                self.assertNotIn("--cargo-metadata", self.commands[-1])
        config = self.root / ".config/nextest.toml"
        config.parent.mkdir()
        config.write_text(
            '[profile.default]\ndefault-filter = "deps(hepta-nextest-fixture)"\n'
        )
        self.assertEqual(
            RUNNER.run(
                [
                    "-p",
                    "hepta-nextest-fixture",
                    "--offline",
                    "-Etest(actual_test)",
                ]
            ),
            0,
        )
        self.assertNotIn("--cargo-metadata", self.commands[-1])

    def test_explicit_manifest_preserves_nextest_workspace_selection(self):
        for manifest_option in (
            ["--manifest-path", str(self.root / "Cargo.toml")],
            [f"--manifest-path={self.root / 'Cargo.toml'}"],
        ):
            self.assertEqual(
                RUNNER.run(
                    ["-p", "hepta-nextest-fixture", "--offline", *manifest_option]
                ),
                0,
            )
            self.assertIn("--cargo-metadata", self.commands[-1])
        for args in (
            ["--manifest-path"],
            ["--manifest-path", "--", "actual_test"],
            ["--manifest-path", "--offline"],
        ):
            with self.subTest(args=args):
                self.assertNotEqual(
                    RUNNER.run(["-p", "hepta-nextest-fixture", *args]), 0
                )
                self.assertNotIn("--cargo-metadata", self.commands[-1])

    def test_reused_metadata_is_forwarded_and_full_path_can_be_forced(self):
        metadata = self.root / "provided.json"
        with metadata.open("wb") as output:
            self.assertEqual(
                subprocess.call(
                    [
                        "cargo",
                        "metadata",
                        "--no-deps",
                        "--offline",
                        "--format-version=1",
                    ],
                    stdout=output,
                ),
                0,
            )
        self.assertEqual(
            RUNNER.run(
                [
                    "-p",
                    "hepta-nextest-fixture",
                    "--offline",
                    "--cargo-metadata",
                    str(metadata),
                    "--",
                    "actual_test",
                    "--exact",
                ]
            ),
            0,
        )
        self.assertEqual(self.commands[-1].count("--cargo-metadata"), 1)
        with patch.dict(os.environ, {"HEPTA_NEXTTEST_FULL_METADATA": "1"}):
            self.assertEqual(
                RUNNER.run(["-p", "hepta-nextest-fixture", "--offline"]), 0
            )
        self.assertNotIn("--cargo-metadata", self.commands[-1])

    def test_planned_list_uses_the_same_native_metadata_strategy(self):
        self.assertEqual(
            RUNNER.run(["-p", "hepta-nextest-fixture", "--offline", "--lib"]), 0
        )
        for full in ("0", "1"):
            output = self.root / f"inventory-{full}.json"
            with patch.dict(os.environ, {"HEPTA_NEXTTEST_FULL_METADATA": full}):
                self.assertEqual(
                    RUNNER.planned_inventory(
                        output, ["--locked", "-p", "hepta-nextest-fixture"]
                    ),
                    0,
                )
            self.assertEqual("--cargo-metadata" in self.commands[-1], full == "0")
            self.assertIn('"rust-binaries"', output.read_text())


if __name__ == "__main__":
    unittest.main()
