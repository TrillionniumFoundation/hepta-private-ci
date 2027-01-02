"""Preserve the retired NDU exact lane inside blocking CI.

Git trees and dependency plans are real. Native tools are stand-ins for command,
exit and source-guard regressions; these tests do not qualify NDU Rust.
"""

import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import tomllib
import unittest

ROOT = Path(__file__).resolve().parents[1]
WORKFLOW = ROOT / ".github/workflows/blocking-ci.yml"
PACKAGE = "codex-hepta-ndu"
STEP = "Preserve the selected NDU native contract"
NATIVE_INPUTS = (
    "codex-rs/hepta-ndu/src/output_portfolio.rs",
    "codex-rs/hepta-types/src/topology.rs",
    "codex-rs/hepta-contracts/src/lib.rs",
    "codex-rs/Cargo.toml",
    "codex-rs/Cargo.lock",
    "codex-rs/rust-toolchain.toml",
    "codex-rs/.cargo/config.toml",
    ".cargo/config.toml",
    "codex-rs/rustfmt.toml",
    "rustfmt.toml",
    "qa/meta-network-scale/check_cell_codex_boundary.py",
    "qa/meta-network-scale/test_cell_codex_boundary.py",
    "qa/meta-network-scale/scale_matrix.py",
    "qa/meta-network-scale/test_scale_matrix.py",
    "docs/learning/CELL_EXECUTION_BENCHMARK_MATRIX.json",
    ".github/workflows/hepta-cell-codex-boundary.yml",
    ".github/workflows/hepta-p5-scale-evidence-exact.yml",
    "scripts/test_hepta_ndu_portfolio_ci.py",
    ".github/workflows/blocking-ci.yml",
)


def native_step():
    job = WORKFLOW.read_text(encoding="utf-8").split("  hepta-scoped:\n", 1)[1]
    job = re.split(r"(?m)^  [a-z][a-z-]*:\n", job, maxsplit=1)[0]
    match = re.search(r"(?m)^      - name: " + re.escape(STEP) + r"\n", job)
    if match is None:
        raise AssertionError("the existing scoped job has no NDU native contract")
    following = re.search(r"(?m)^      - ", job[match.end() :])
    end = match.end() + following.start() if following else len(job)
    return job[match.start() : end]


def native_shell():
    lines = native_step().split("        run: |\n", 1)[1].splitlines()
    if not all(not line or line.startswith("          ") for line in lines):
        raise AssertionError("unexpected native workflow shell indentation")
    return "\n".join(line[10:] if line else "" for line in lines) + "\n"


class NduPortfolioNativeWorkflowTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.directory = Path(directory.name).resolve()
        self.repo = self.directory / "source"
        self.repo.mkdir()
        self.bin = self.directory / "bin"
        self.bin.mkdir()
        self.env = {
            **os.environ,
            "PATH": str(self.bin) + os.pathsep + os.environ["PATH"],
            "PYTHONDONTWRITEBYTECODE": "1",
            "GIT_CONFIG_GLOBAL": os.devnull,
            "GIT_CONFIG_NOSYSTEM": "1",
        }
        self.git("init", "-q")
        self.git("config", "user.name", "NDU Workflow Fixture")
        self.git("config", "user.email", "ndu-workflow@example.invalid")
        self.git("config", "commit.gpgsign", "false")
        self.write(
            "codex-rs/Cargo.toml",
            '[workspace]\nresolver = "2"\nmembers = '
            '["hepta-types", "hepta-contracts", "hepta-ndu", "hepta-unrelated"]\n',
        )
        for folder in (
            "hepta-types",
            "hepta-contracts",
            "hepta-ndu",
            "hepta-unrelated",
        ):
            text = (
                f'[package]\nname = "codex-{folder}"\nversion = "0.0.0"\n'
                'edition = "2024"\n'
            )
            if folder == "hepta-ndu":
                text += (
                    '[dependencies]\ncodex-hepta-types = { path = "../hepta-types" }\n'
                    'codex-hepta-contracts = { path = "../hepta-contracts" }\n'
                )
            self.write(f"codex-rs/{folder}/Cargo.toml", text)
            self.write(f"codex-rs/{folder}/src/lib.rs", "pub fn fixture() {}\n")
        toolchain = (ROOT / "codex-rs/rust-toolchain.toml").read_text(encoding="utf-8")
        self.pin = tomllib.loads(toolchain)["toolchain"]["channel"]
        self.write("codex-rs/rust-toolchain.toml", toolchain)
        for name in (
            "hepta_ci_scope.py",
            "hepta_ci_dependencies.py",
            "hepta_ci_module_paths.py",
            "hepta_ci_runtime_binaries.py",
            "hepta_ci_exec.py",
        ):
            self.write(
                "scripts/" + name, (ROOT / "scripts" / name).read_text(encoding="utf-8")
            )
        self.base = self.commit()
        self.write("codex-rs/hepta-ndu/src/output_portfolio.rs", "// candidate\n")
        self.head = self.commit()
        tool = """import json, os, pathlib, sys
name = pathlib.Path(sys.argv[0]).name
phase = sys.argv[1] if name == "cargo" else name
with open(os.environ["TOOL_CALLS"], "a", encoding="utf-8") as stream:
    stream.write(json.dumps({"tool": name, "args": sys.argv[1:], "cwd": os.getcwd()}) + "\\n")
if name == "rustc":
    print("rustc " + os.environ["FIXTURE_RUST_VERSION"] + " (workflow fixture)")
elif name == "just":
    passed = int(os.environ.get("FIXTURE_PASSED", "1"))
    print("Summary [0.001s] " + str(passed) + " tests run: " + str(passed) + " passed")
raise SystemExit(int(os.environ.get("FAIL_" + phase.upper(), "0")))
"""
        for name in ("cargo", "just", "rustc"):
            target = self.bin / name
            target.write_text("#!" + sys.executable + "\n" + tool, encoding="utf-8")
            target.chmod(0o755)

    def write(self, path, text):
        target = self.repo / path
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(text, encoding="utf-8")

    def git(self, *args):
        return subprocess.run(
            ["git", *args],
            cwd=self.repo,
            env=self.env,
            text=True,
            capture_output=True,
            check=True,
            timeout=20,
        ).stdout.strip()

    def commit(self):
        self.git("add", "-A")
        self.git("commit", "-qm", "exact NDU workflow fixture")
        return self.git("rev-parse", "HEAD")

    def cli(self, script, *args):
        return subprocess.run(
            [sys.executable, str(self.repo / "scripts" / script), *args],
            cwd=self.repo,
            env=self.env,
            text=True,
            capture_output=True,
            check=True,
            timeout=30,
        )

    def impact(self, base, head, *, index=0, output=None):
        args = [
            "--root",
            str(self.repo),
            "--base",
            base,
            "--tested",
            head,
            "--shard-count",
            "4",
            "--shard-index",
            str(index),
        ]
        if output is not None:
            args.extend(["--output", str(output)])
        return json.loads(self.cli("hepta_ci_dependencies.py", *args).stdout)

    def run_native(self, label, *, index=0, changes=None):
        records = self.directory / label
        records.mkdir()
        self.impact(
            self.base, self.head, index=index, output=records / "cargo-impact.json"
        )
        env = {
            **self.env,
            "RUNNER_TEMP": str(records),
            "SOURCE_SHA": self.head,
            "TESTED_SHA": self.head,
            "BASE_SHA": self.base,
            "HEPTA_CI_LANE": "source-head",
            "SHARD_INDEX": str(index),
            "TOOL_CALLS": str(records / "calls.jsonl"),
            "FIXTURE_RUST_VERSION": self.pin,
            **(changes or {}),
        }
        result = subprocess.run(
            ["bash", "-c", native_shell()],
            cwd=self.repo,
            env=env,
            text=True,
            capture_output=True,
            timeout=30,
        )
        calls_path = records / "calls.jsonl"
        calls = (
            [json.loads(line) for line in calls_path.read_text().splitlines()]
            if calls_path.exists()
            else []
        )
        return result, records, calls

    def test_pull_request_scope_covers_native_dependency_inputs(self):
        trigger = (
            WORKFLOW.read_text().split("\non:\n", 1)[1].split("\nconcurrency:", 1)[0]
        )
        self.assertIn("  pull_request: {}", trigger)
        self.assertNotIn("paths", trigger)
        # The aggregate replaces the removed standalone workflow. Its old name
        # must also retain the shared-CI fallback if someone reintroduces it.
        for path in (*NATIVE_INPUTS, ".github/workflows/hepta-ndu-portfolio-exact.yml"):
            with self.subTest(path=path):
                base = self.git("rev-parse", "HEAD")
                target = self.repo / path
                previous = target.read_text() if target.exists() else ""
                self.write(path, previous + "\n# changed native boundary\n")
                head = self.commit()
                selection = json.loads(
                    self.cli("hepta_ci_scope.py", "--base", base, "--head", head).stdout
                )
                self.assertEqual(selection["source_head"], head)
                self.assertEqual(selection["paths"], [path])
                self.assertTrue(selection["scope"]["native"])
                self.assertIn(PACKAGE, self.impact(base, head)["packages"])
                assignments = [
                    self.impact(base, head, index=index)["execution_shard"]["packages"]
                    for index in range(4)
                ]
                self.assertEqual(
                    sum(PACKAGE in packages for packages in assignments), 1
                )
        self.assertIn(
            "python3 -m unittest -v scripts.test_hepta_ndu_portfolio_ci",
            WORKFLOW.read_text(),
        )
        base = self.git("rev-parse", "HEAD")
        self.write("scripts/test_hepta_unrelated_policy.py", "# unrelated policy\n")
        head = self.commit()
        selection = json.loads(
            self.cli("hepta_ci_scope.py", "--base", base, "--head", head).stdout
        )
        self.assertFalse(selection["scope"]["native"])
        self.assertFalse(selection["scope"]["full_repo"])

    def test_native_checks_are_exact_source_bound_and_fail_on_zero_tests(self):
        step = native_step()
        for binding in (
            "SOURCE_SHA: ${{ github.event.pull_request.head.sha || github.sha }}",
            "TESTED_SHA: ${{ github.event.pull_request.head.sha || github.sha }}",
            "HEPTA_CI_LANE: source-head",
            "SHARD_INDEX: ${{ matrix.shard }}",
        ):
            self.assertIn(binding, step)
        self.assertNotIn("continue-on-error", step)
        result, records, calls = self.run_native("passed")
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertEqual(
            [call["args"] for call in calls if call["tool"] == "cargo"],
            [
                ["fmt", "-p", PACKAGE, "--", "--check"],
                [
                    "clippy",
                    "--locked",
                    "-p",
                    PACKAGE,
                    "--all-targets",
                    "--",
                    "-D",
                    "clippy::correctness",
                ],
            ],
        )
        self.assertEqual(
            [call["args"] for call in calls if call["tool"] == "just"],
            [
                [
                    "test",
                    "--locked",
                    "-p",
                    PACKAGE,
                    "--lib",
                    "--no-tests=fail",
                    "--retries",
                    "0",
                ]
            ],
        )
        for phase in ("fmt", "test", "clippy"):
            report = json.loads((records / f"impact-ndu-{phase}.json").read_text())
            self.assertEqual(report["status"], "passed")
            self.assertEqual(report["source_sha"], self.head)
            self.assertEqual(report["tested_sha"], self.head)
            self.assertEqual(report["before"], report["after"])
            self.assertFalse(report["before"]["dirty"])
        for label, changes, record, status in (
            ("zero", {"FIXTURE_PASSED": "0"}, "test", "failed"),
            ("fmt-failed", {"FAIL_FMT": "23"}, "fmt", "failed"),
            ("test-failed", {"FAIL_JUST": "24"}, "test", "failed"),
            ("clippy-failed", {"FAIL_CLIPPY": "25"}, "clippy", "failed"),
            ("wrong-source", {"SOURCE_SHA": self.base}, "fmt", "rejected"),
        ):
            with self.subTest(label=label):
                result, records, _ = self.run_native(label, changes=changes)
                self.assertNotEqual(result.returncode, 0)
                report = json.loads((records / f"impact-ndu-{record}.json").read_text())
                self.assertEqual(report["status"], status)
                if label == "zero":
                    self.assertEqual(report["observed_passed_tests"], 0)
                    self.assertEqual(report["minimum_tests"], 1)
        result, records, calls = self.run_native("unassigned", index=1)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertEqual(calls, [])
        self.assertEqual(list(records.glob("impact-ndu-*.json")), [])

    def test_native_compiler_version_matches_repository_pin(self):
        self.assertRegex(self.pin, r"^\d+\.\d+\.\d+$")
        result, _, calls = self.run_native("matching-pin")
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertEqual(calls[0]["tool"], "rustc")
        self.assertEqual(calls[0]["args"], ["--version"])
        self.assertTrue(
            all(call["cwd"] == str(self.repo / "codex-rs") for call in calls)
        )
        result, records, calls = self.run_native(
            "wrong-pin", changes={"FIXTURE_RUST_VERSION": "0.0.0"}
        )
        self.assertNotEqual(result.returncode, 0)
        self.assertIn(
            "NDU compiler differs from the exact repository pin", result.stderr
        )
        self.assertEqual([call["tool"] for call in calls], ["rustc"])
        self.assertEqual(list(records.glob("impact-ndu-*.json")), [])


if __name__ == "__main__":
    unittest.main()
