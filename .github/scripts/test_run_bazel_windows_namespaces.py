#!/usr/bin/env python3
"""Exercise the launcher's actual PowerShell blocks with ordinary fake tests."""

import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest


REPO_ROOT = Path(__file__).resolve().parents[2]
POWERSHELL = shutil.which("powershell.exe")
if os.name != "nt" and POWERSHELL is None:
    POWERSHELL = shutil.which("pwsh")
CONTROL_ENV = (
    "CODEX_BAZEL_REQUIRED_TEST_NAMESPACES",
    "CODEX_BAZEL_TEST_SKIP_FILTERS",
    "HAS_SHARDS",
    "TOTAL_SHARDS",
    "SHARD_INDEX",
    "TESTBRIDGE_TEST_ONLY",
    "RULES_RUST_TEST_TOTAL_SHARDS",
    "RULES_RUST_TEST_SHARD_INDEX",
    "TEST_TOTAL_SHARDS",
    "TEST_SHARD_INDEX",
    "TEST_SHARD_STATUS_FILE",
    "TEST_SRCDIR",
    "TEST_WORKSPACE",
    "RUST_TEST_THREADS",
)


def powershell_commands(template):
    commands = []
    lines = iter(template.splitlines())
    for line in lines:
        if line != "powershell.exe -NoProfile -ExecutionPolicy Bypass -Command ^":
            continue
        parts = []
        for line in lines:
            value = line.strip()
            continued = value.endswith("^")
            if continued:
                value = value[:-1].rstrip()
            if not value.startswith('"'):
                break
            if not value.endswith('"'):
                raise ValueError("PowerShell command fragment is not quoted")
            parts.append(value[1:-1].replace("%%", "%"))
            if not continued:
                break
        commands.append(" ".join(parts))
    if len(commands) != 2:
        raise ValueError("Expected the discovery and execution command blocks")
    return commands


@unittest.skipUnless(
    os.name == "nt" or POWERSHELL,
    "PowerShell is required for launcher behavior tests on non-Windows hosts",
)
class WindowsNamespaceLauncherTests(unittest.TestCase):
    def setUp(self):
        self.assertIsNotNone(
            POWERSHELL, "Windows launcher tests require powershell.exe"
        )
        temporary = tempfile.TemporaryDirectory(prefix="ordinary wrapper fixture ")
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        self.template = (REPO_ROOT / "workspace_root_test_launcher.bat.tpl").read_text()
        self.selection, self.execution = powershell_commands(self.template)
        self.env = os.environ.copy()
        for name in tuple(self.env):
            if name in CONTROL_ENV or name.startswith("RUNFILES_"):
                self.env.pop(name, None)
        self.log = self.root / "calls.jsonl"
        self.env["TEST_TMPDIR"] = str(self.root)
        self.env["TEMP_LIST"] = str(self.root / "discovered.txt")
        self.env["TEMP_SHARD_LIST"] = str(self.root / "selected.txt")
        self.env["WRAPPER_FAKE_LOG"] = str(self.log)
        self.env["WRAPPER_FAKE_EXIT"] = "0"
        program = (
            "import json, os, sys\n"
            "with open(os.environ['WRAPPER_FAKE_LOG'], 'a', encoding='utf-8') as log:\n"
            "    log.write(json.dumps({'args': sys.argv[1:], "
            "'threads': os.environ.get('RUST_TEST_THREADS')}) + '\\n')\n"
            "raise SystemExit(int(os.environ['WRAPPER_FAKE_EXIT']))\n"
        )
        if os.name == "nt":
            source = self.root / "ordinary_runner.py"
            source.write_text(program)
            runner = self.root / "ordinary_runner.cmd"
            runner.write_text(
                f'@echo off\n"{sys.executable}" "{source}" %*\nexit /b %errorlevel%\n'
            )
        else:
            runner = self.root / "ordinary_runner"
            runner.write_text(f"#!{sys.executable}\n{program}")
            runner.chmod(0o700)
        self.env["test_bin"] = str(runner)

    def invoke(self, command):
        return subprocess.run(
            [
                POWERSHELL,
                "-NoProfile",
                "-ExecutionPolicy",
                "Bypass",
                "-Command",
                command,
            ],
            env=self.env,
            capture_output=True,
            text=True,
            timeout=30,
            check=False,
        )

    def select(self, names, required="module_a::,module_b::", skipped=None):
        if required is None:
            self.env.pop("CODEX_BAZEL_REQUIRED_TEST_NAMESPACES", None)
            self.env.pop("RUST_TEST_THREADS", None)
        else:
            self.env["CODEX_BAZEL_REQUIRED_TEST_NAMESPACES"] = required
            # Match the optional Windows wrapper RunEnvironmentInfo from defs.bzl.
            self.env["RUST_TEST_THREADS"] = "1"
        if skipped is not None:
            self.env["CODEX_BAZEL_TEST_SKIP_FILTERS"] = skipped
        Path(self.env["TEMP_LIST"]).write_text(
            "".join(f"{name}: test\n" for name in names)
            + "ordinary::benchmark: benchmark\n"
        )
        result = self.invoke(self.selection)
        Path(self.env["TEMP_SHARD_LIST"]).write_text(result.stdout)
        return result

    def call_records(self):
        if not self.log.exists():
            return []
        return [json.loads(line) for line in self.log.read_text().splitlines()]

    def calls(self):
        return [record["args"] for record in self.call_records()]

    def thread_counts(self):
        return [record["threads"] for record in self.call_records()]

    def test_complete_roster_is_preserved_and_single_threaded(self):
        names = ["ordinary::kept", "module_b::case_two", "module_a::case_one"]
        selected = self.select(names)
        self.assertEqual(selected.returncode, 0, selected.stderr)
        self.assertEqual(selected.stdout.splitlines(), sorted(names))
        executed = self.invoke(self.execution)
        self.assertEqual(executed.returncode, 0, executed.stderr)
        self.assertEqual(
            self.calls(),
            [sorted(names) + ["--exact"]],
        )
        self.assertEqual(self.thread_counts(), ["1"])

    def test_missing_namespace_fails_before_any_runner_call(self):
        selected = self.select(["module_a::case_one", "ordinary::kept"])
        self.assertNotEqual(selected.returncode, 0)
        self.assertIn("no discovered tests", selected.stderr)
        self.assertEqual(self.calls(), [])

    def test_empty_roster_fails_before_any_runner_call(self):
        selected = self.select([])
        self.assertNotEqual(selected.returncode, 0)
        self.assertEqual(self.calls(), [])

    def test_namespace_contract_uses_discovery_before_skip_filters(self):
        selected = self.select(
            ["module_a::case_one", "module_b::case_two", "ordinary::kept"],
            skipped="module_b::",
        )
        self.assertEqual(selected.returncode, 0, selected.stderr)
        expected = ["module_a::case_one", "ordinary::kept"]
        self.assertEqual(selected.stdout.splitlines(), expected)
        executed = self.invoke(self.execution)
        self.assertEqual(executed.returncode, 0, executed.stderr)
        self.assertEqual(self.calls(), [expected + ["--exact"]])

    def test_namespace_contract_uses_discovery_before_sharding(self):
        self.env.update(HAS_SHARDS="1", TOTAL_SHARDS="2", SHARD_INDEX="0")
        selected = self.select(
            ["module_a::case_one", "module_b::case_two", "ordinary::kept"]
        )
        self.assertEqual(selected.returncode, 0, selected.stderr)
        self.assertEqual(selected.stdout.splitlines(), ["module_a::case_one"])
        executed = self.invoke(self.execution)
        self.assertEqual(executed.returncode, 0, executed.stderr)
        self.assertEqual(self.calls(), [["module_a::case_one", "--exact"]])

    def test_namespace_match_is_an_ordinal_prefix(self):
        for name in ("other_module_a::case_one", "Module_a::case_one"):
            with self.subTest(name=name):
                selected = self.select([name, "module_b::case_two"])
                self.assertNotEqual(selected.returncode, 0)
                self.assertEqual(self.calls(), [])

    def test_malformed_namespace_metadata_is_rejected(self):
        for required in ("module_a", "module_a::,"):
            with self.subTest(required=required):
                selected = self.select(["module_a::case_one"], required=required)
                self.assertNotEqual(selected.returncode, 0)
                self.assertIn(
                    "Invalid required Windows test namespace", selected.stderr
                )
                self.assertEqual(self.calls(), [])

    def test_unconfigured_selection_and_arguments_remain_unchanged(self):
        names = ["module_a::case_one", "module_b::case_two", "ordinary::kept"]
        selected = self.select(names, required=None, skipped="module_b::")
        self.assertEqual(selected.returncode, 0, selected.stderr)
        expected = ["module_a::case_one", "ordinary::kept"]
        self.assertEqual(selected.stdout.splitlines(), expected)
        executed = self.invoke(self.execution)
        self.assertEqual(executed.returncode, 0, executed.stderr)
        self.assertEqual(self.calls(), [expected + ["--exact"]])
        self.assertEqual(self.thread_counts(), [None])

    def test_unconfigured_empty_selection_keeps_legacy_behavior(self):
        selected = self.select([], required=None)
        self.assertEqual(selected.returncode, 0, selected.stderr)
        executed = self.invoke(self.execution)
        self.assertEqual(executed.returncode, 0, executed.stderr)
        self.assertEqual(self.calls(), [])

    def test_failed_batches_propagate_without_retry_or_roster_loss(self):
        names = ["module_a::case_one", "module_b::case_two"] + [
            f"ordinary::case_{number:03}_" + "x" * 100 for number in range(90)
        ]
        selected = self.select(names)
        self.assertEqual(selected.returncode, 0, selected.stderr)
        self.env["WRAPPER_FAKE_EXIT"] = "7"
        executed = self.invoke(self.execution)
        self.assertEqual(executed.returncode, 1, executed.stderr)
        calls = self.calls()
        self.assertGreater(len(calls), 1)
        self.assertEqual(
            [name for arguments in calls for name in arguments[:-1]],
            sorted(names),
        )
        self.assertEqual(
            [arguments[-1:] for arguments in calls],
            [["--exact"]] * len(calls),
        )
        self.assertEqual(self.thread_counts(), ["1"] * len(calls))

    def make_windows_dispatch_fixture(self, *, stage_helpers=False):
        source = self.root / "ordinary_runner.cs"
        binary = self.root / "ordinary_runner.exe"
        source.write_text(
            """using System;
using System.IO;
public class OrdinaryRunner {
    public static int Main(string[] args) {
        File.AppendAllText(Environment.GetEnvironmentVariable("WRAPPER_DISPATCH_LOG"),
            String.Join("\\t", args) + "\\n");
        File.AppendAllText(Environment.GetEnvironmentVariable("WRAPPER_DISPATCH_THREADS"),
            (Environment.GetEnvironmentVariable("RUST_TEST_THREADS") ?? "<unset>") + "\\n");
        string bundleLog = Environment.GetEnvironmentVariable("WRAPPER_DISPATCH_LAYOUT");
        if (!String.IsNullOrEmpty(bundleLog)) {
            string executable = System.Reflection.Assembly.GetExecutingAssembly().Location;
            string directory = Path.GetDirectoryName(executable);
            File.AppendAllText(bundleLog, executable + ((char)9)
                + File.Exists(Path.Combine(directory, "codex-command-runner.exe")).ToString()
                + ((char)9)
                + File.Exists(Path.Combine(directory, "codex-windows-sandbox-setup.exe")).ToString()
                + Environment.NewLine);
        }
        if (args.Length > 0 && args[0] == "--list") {
            Console.Write(Environment.GetEnvironmentVariable("WRAPPER_FAKE_LIST"));
            return 0;
        }
        int result;
        return Int32.TryParse(Environment.GetEnvironmentVariable("WRAPPER_FAKE_EXIT"),
            out result) ? result : 0;
    }
}
"""
        )
        self.env["WRAPPER_FAKE_CS"] = str(source)
        self.env["WRAPPER_FAKE_EXE"] = str(binary)
        compiled = self.invoke(
            "Add-Type -TypeDefinition "
            "([IO.File]::ReadAllText($env:WRAPPER_FAKE_CS)) "
            "-OutputAssembly $env:WRAPPER_FAKE_EXE -OutputType ConsoleApplication"
        )
        self.assertEqual(compiled.returncode, 0, compiled.stderr)
        marker = self.root / "repo_root.marker"
        marker.touch()
        manifest = self.root / "MANIFEST"
        manifest.write_text(
            f"fixture/repo_root.marker {marker}\nfixture/ordinary_runner.exe {binary}\n"
        )
        self.env["RUNFILES_MANIFEST_FILE"] = str(manifest)
        self.env["RUST_TEST_THREADS"] = "1"
        launcher = self.root / "launcher.bat"
        launcher.write_text(
            self.template.replace(
                "__WORKSPACE_ROOT_MARKER__", "fixture/repo_root.marker"
            )
            .replace("__TEST_BIN__", "fixture/ordinary_runner.exe")
            .replace("__RUNFILE_ENV_EXPORTS__", "rem ordinary fixture")
            .replace("__WORKSPACE_ROOT_SETUP__", "rem ordinary fixture")
            .replace(
                "__WINDOWS_SANDBOX_BUNDLE_SETUP__",
                "call :stage_windows_sandbox_helpers\nif errorlevel 1 exit /b 1"
                if stage_helpers
                else "rem no declared sandbox helper bundle",
            )
        )
        self.dispatch_log = self.root / "dispatch-calls.tsv"
        self.env["WRAPPER_DISPATCH_LOG"] = str(self.dispatch_log)
        self.dispatch_threads_log = self.root / "dispatch-threads.txt"
        self.env["WRAPPER_DISPATCH_THREADS"] = str(self.dispatch_threads_log)
        self.env["CODEX_BAZEL_REQUIRED_TEST_NAMESPACES"] = "module_a::,module_b::"
        self.env.pop("WRAPPER_DISPATCH_LAYOUT", None)
        if stage_helpers:
            self.env["CARGO_BIN_EXE_codex-command-runner"] = str(binary)
            self.env["CARGO_BIN_EXE_codex-windows-sandbox-setup"] = str(binary)
            self.bundle_log = self.root / "bundle-layout.tsv"
            self.env["WRAPPER_DISPATCH_LAYOUT"] = str(self.bundle_log)
        return launcher

    def dispatch(self, launcher, extra_args):
        return subprocess.run(
            [os.environ["COMSPEC"], "/d", "/c", str(launcher), *extra_args],
            env=self.env,
            capture_output=True,
            text=True,
            timeout=30,
            check=False,
        )

    def dispatch_calls(self):
        return [line.split("\t") for line in self.dispatch_log.read_text().splitlines()]

    @unittest.skipUnless(os.name == "nt", "cmd.exe dispatch is Windows-specific")
    def test_filtered_dispatch_checks_full_discovery_and_preserves_arguments(self):
        launcher = self.make_windows_dispatch_fixture()
        self.env["WRAPPER_FAKE_LIST"] = (
            "module_a::case_one: test\nmodule_b::case_two: test\nordinary::kept: test\n"
        )
        cases = (
            (["module_a::"], None),
            (["module_a::", "--test-threads=1"], None),
            (["module_a::", "--test-threads", "2"], None),
            ([], "module_a::"),
        )
        for extra_args, test_filter in cases:
            for exit_code in (0, 7):
                with self.subTest(
                    extra_args=extra_args, test_filter=test_filter, exit_code=exit_code
                ):
                    self.env.pop("TESTBRIDGE_TEST_ONLY", None)
                    for log in (self.dispatch_log, self.dispatch_threads_log):
                        if log.exists():
                            log.unlink()
                    if test_filter is not None:
                        self.env["TESTBRIDGE_TEST_ONLY"] = test_filter
                    self.env["WRAPPER_FAKE_EXIT"] = str(exit_code)
                    result = self.dispatch(launcher, extra_args)
                    self.assertEqual(result.returncode, exit_code, result.stderr)
                    expected = extra_args if test_filter is None else [test_filter]
                    self.assertEqual(
                        self.dispatch_calls(),
                        [["--list", "--format", "terse"], expected],
                    )
                    self.assertEqual(
                        self.dispatch_threads_log.read_text().splitlines(), ["1", "1"]
                    )

    @unittest.skipUnless(os.name == "nt", "cmd.exe dispatch is Windows-specific")
    def test_filtered_dispatch_cannot_bypass_missing_discovery_namespace(self):
        launcher = self.make_windows_dispatch_fixture()
        self.env["WRAPPER_FAKE_LIST"] = "module_a::case_one: test\n"
        result = self.dispatch(launcher, ["module_a::"])
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("no discovered tests", result.stderr)
        self.assertEqual(self.dispatch_calls(), [["--list", "--format", "terse"]])

    def assert_observed_bundle_was_removed(self, expected_observations):
        rows = [line.split("\t") for line in self.bundle_log.read_text().splitlines()]
        self.assertEqual(len(rows), expected_observations)
        for executable, runner_exists, setup_exists in rows:
            directory = Path(executable).parent
            self.assertEqual(directory.parent, self.root)
            self.assertTrue(directory.name.startswith("codex_test_windows_bundle_"))
            self.assertEqual((runner_exists, setup_exists), ("True", "True"))
            self.assertFalse(directory.exists())
        self.assertEqual(list(self.root.glob("codex_test_windows_bundle_*")), [])

    @unittest.skipUnless(os.name == "nt", "cmd.exe dispatch is Windows-specific")
    def test_declared_helper_bundle_cleans_up_after_success_and_failure(self):
        launcher = self.make_windows_dispatch_fixture(stage_helpers=True)
        self.env["WRAPPER_FAKE_LIST"] = (
            "module_a::case_one: test\nmodule_b::case_two: test\n"
        )
        original = self.root / "ordinary_runner.exe"
        original_sha = hashlib.sha256(original.read_bytes()).hexdigest()
        for exit_code in (0, 7):
            with self.subTest(exit_code=exit_code):
                for log in (
                    self.dispatch_log,
                    self.dispatch_threads_log,
                    self.bundle_log,
                ):
                    if log.exists():
                        log.unlink()
                self.env["WRAPPER_FAKE_EXIT"] = str(exit_code)
                result = self.dispatch(launcher, [])
                self.assertEqual(
                    result.returncode, 0 if exit_code == 0 else 1, result.stderr
                )
                self.assertEqual(
                    self.dispatch_calls(),
                    [
                        ["--list", "--format", "terse"],
                        ["module_a::case_one", "module_b::case_two", "--exact"],
                    ],
                )
                self.assert_observed_bundle_was_removed(2)
                self.assertEqual(
                    hashlib.sha256(original.read_bytes()).hexdigest(), original_sha
                )

    @unittest.skipUnless(os.name == "nt", "cmd.exe dispatch is Windows-specific")
    def test_missing_namespace_cleans_up_the_declared_helper_bundle(self):
        launcher = self.make_windows_dispatch_fixture(stage_helpers=True)
        self.env["WRAPPER_FAKE_LIST"] = "module_a::case_one: test\n"
        result = self.dispatch(launcher, [])
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("no discovered tests", result.stderr)
        self.assertEqual(self.dispatch_calls(), [["--list", "--format", "terse"]])
        self.assert_observed_bundle_was_removed(1)


if __name__ == "__main__":
    unittest.main()
