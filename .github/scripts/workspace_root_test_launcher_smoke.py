#!/usr/bin/env python3
"""Exercise the workspace launcher with real libtest, cmd, and PowerShell."""

import argparse
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest

import run_bazel_with_buildbuddy


ROOT = Path(__file__).resolve().parents[2]
PROBES = ("workspace_root_test_probe", "workspace_root_test_list_probe")
TESTS = {"alternate", "fail_on_env", "keep", "substring_target"}
GLOBAL_SKIPS = (
    "suite::code_mode::code_mode_can_call_hidden_dynamic_tools,"
    "tests::windows_tests::conpty_ctrl_c_interrupts_powershell_foreground_child"
)


def build_msvc_probes() -> dict[str, Path]:
    env = {**os.environ, "RUNNER_OS": "Windows", "BUILDBUDDY_API_KEY": ""}
    flags = (
        "--config=ci-windows-cross",
        "--platforms=//:windows_x86_64_msvc",
        "--compilation_mode=opt",
    )
    targets = [f"//bazel/rules/testing:{name}" for name in PROBES]
    subprocess.run(
        run_bazel_with_buildbuddy.bazel_command("build", *flags, *targets, env=env),
        cwd=ROOT,
        env=env,
        check=True,
    )
    outputs = {}
    for command in (
        ("cquery", *flags, "--output=files", f"set({' '.join(targets)})"),
        ("info", *flags, "execution_root"),
    ):
        outputs[command[0]] = subprocess.run(
            run_bazel_with_buildbuddy.bazel_command(*command, env=env),
            cwd=ROOT,
            env=env,
            check=True,
            stdout=subprocess.PIPE,
            text=True,
        ).stdout.strip()
    files = {
        Path(path).stem: Path(outputs["info"]) / path
        for path in outputs["cquery"].splitlines()
        if path.endswith(".exe")
    }
    if set(files) != set(PROBES):
        raise RuntimeError(f"Bazel must report exactly the two probes: {files}")
    return files


class WorkspaceLauncherSmokeTest(unittest.TestCase):
    probes: dict[str, Path]
    powershell: str
    cmd: str

    def setUp(self) -> None:
        temporary = TemporaryDirectory(prefix="workspace launcher ")
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        self.runfiles = self.root / "run files"
        self.temp = self.root / "test temp"
        self.temp.mkdir()
        self.proxy_log = self.root / "powershell.log"
        self.proxy_dir = self.root / "proxy bin"
        self.proxy_dir.mkdir()
        shutil.copy2(self.probes[PROBES[1]], self.proxy_dir / "powershell.exe")
        marker = self.runfiles / "_main/codex-rs/utils/cargo-bin/repo_root.marker"
        marker.parent.mkdir(parents=True)
        marker.write_bytes(b"")
        for name, binary in self.probes.items():
            destination = self.runfiles / "_main" / f"{name}.exe"
            shutil.copy2(binary, destination)
        self.env = dict(os.environ)
        for key in (
            "CODEX_BAZEL_TEST_SKIP_FILTERS",
            "TESTBRIDGE_TEST_ONLY",
            "TEST_TOTAL_SHARDS",
            "TEST_SHARD_INDEX",
            "RULES_RUST_TEST_TOTAL_SHARDS",
            "RULES_RUST_TEST_SHARD_INDEX",
            "CODEX_LAUNCHER_FORCE_FAILURE",
            "CODEX_LAUNCHER_LIST_FAIL",
            "CODEX_LAUNCHER_FORCE_NEGATIVE_EXIT",
        ):
            self.env.pop(key, None)
        self.env.update(
            {
                "RUNFILES_DIR": str(self.runfiles),
                "TEST_SRCDIR": str(self.runfiles),
                "TEST_WORKSPACE": "_main",
                "TEST_TMPDIR": str(self.temp),
                "TEST_SHARD_STATUS_FILE": str(self.root / "shard.status"),
                "PATH": str(self.proxy_dir) + os.pathsep + self.env["PATH"],
                "CODEX_LAUNCHER_REAL_POWERSHELL": self.powershell,
                "CODEX_LAUNCHER_POWERSHELL_LOG": str(self.proxy_log),
            }
        )

    def invoke(
        self,
        filters=None,
        arguments=(),
        extra_env=None,
        probe=PROBES[0],
        expected_code=0,
        powershell_calls=0,
    ) -> subprocess.CompletedProcess[str]:
        env = self.env.copy()
        if filters is not None:
            env["CODEX_BAZEL_TEST_SKIP_FILTERS"] = filters
        env.update(extra_env or {})
        template = (ROOT / "workspace_root_test_launcher.bat.tpl").read_text()
        for token, value in {
            "__WORKSPACE_ROOT_MARKER__": "codex-rs/utils/cargo-bin/repo_root.marker",
            "__TEST_BIN__": f"{probe}.exe",
            "__RUNFILE_ENV_EXPORTS__": "",
            "__WORKSPACE_ROOT_SETUP__": 'cd /d "%workspace_root%" || exit /b 1',
        }.items():
            template = template.replace(token, value)
        launcher = self.root / "launcher.bat"
        launcher.write_text(template, encoding="utf-8", newline="\r\n")
        self.proxy_log.unlink(missing_ok=True)
        result = subprocess.run(
            [self.cmd, "/d", "/c", launcher.name, *arguments],
            cwd=self.root,
            env=env,
            capture_output=True,
            text=True,
            timeout=60,
        )
        diagnostic = result.stdout + result.stderr
        self.assertEqual(result.returncode, expected_code, diagnostic)
        calls = (
            self.proxy_log.read_text().splitlines() if self.proxy_log.exists() else []
        )
        self.assertEqual(calls, ["powershell"] * powershell_calls, diagnostic)
        self.assertEqual(list(self.temp.glob("workspace_root_test_sharding_*")), [])
        return result

    def assert_passed(self, result, expected, ignored=True) -> None:
        passed = set(re.findall(r"^test (\S+) \.\.\. ok$", result.stdout, re.MULTILINE))
        self.assertEqual(passed, expected, result.stdout + result.stderr)
        if ignored:
            self.assertIn("test ignored_case ... ignored", result.stdout)

    def test_literal_skip_substrings_and_empty_segments(self) -> None:
        cases = (
            (None, TESTS),
            ("", TESTS),
            (",,,", TESTS),
            (GLOBAL_SKIPS, TESTS),
            ("KEEP", TESTS),
            ("substring", TESTS - {"substring_target"}),
            (",substring,,alternate,", {"keep", "fail_on_env"}),
            ("substring,substring", TESTS - {"substring_target"}),
            (",".join(["q"] * 512), TESTS),
        )
        for filters, expected in cases:
            with self.subTest(filters=filters):
                self.assert_passed(self.invoke(filters), expected)

    def test_argument_and_testbridge_precedence_is_unchanged(self) -> None:
        result = self.invoke("ignored_case", arguments=("--ignored",))
        self.assert_passed(result, {"ignored_case"}, ignored=False)
        result = self.invoke("keep", arguments=("--list", "--format", "terse"))
        self.assertEqual(
            set(re.findall(r"^(\S+): test$", result.stdout, re.MULTILINE)),
            TESTS | {"ignored_case"},
        )
        result = self.invoke("keep", extra_env={"TESTBRIDGE_TEST_ONLY": "keep"})
        self.assert_passed(result, {"keep"}, ignored=False)

    def test_failure_status_and_temporary_cleanup(self) -> None:
        result = self.invoke(
            GLOBAL_SKIPS,
            extra_env={"CODEX_LAUNCHER_FORCE_FAILURE": "1"},
            expected_code=1,
        )
        self.assertIn("INTENTIONAL_TEST_FAILURE", result.stdout + result.stderr)
        self.assertIn("1 failed", result.stdout)
        result = self.invoke(
            GLOBAL_SKIPS,
            extra_env={"CODEX_LAUNCHER_FORCE_NEGATIVE_EXIT": "1"},
            expected_code=1,
        )
        self.assertIn("INTENTIONAL_NEGATIVE_EXIT", result.stderr)

    def test_zero_and_overridden_shard_counts_use_native_skips(self) -> None:
        for extra_env in (
            {"TEST_TOTAL_SHARDS": "0"},
            {"TEST_TOTAL_SHARDS": "2", "RULES_RUST_TEST_TOTAL_SHARDS": "0"},
        ):
            with self.subTest(extra_env=extra_env):
                self.assert_passed(
                    self.invoke(GLOBAL_SKIPS, extra_env=extra_env), TESTS
                )

    def test_shards_keep_real_powershell_selection(self) -> None:
        seen = set()
        for index in range(2):
            expected = set()
            for name in TESTS:
                digest = 2166136261
                for byte in name.encode():
                    digest = ((digest ^ byte) * 16777619) & 0xFFFFFFFF
                if digest % 2 == index:
                    expected.add(name)
            result = self.invoke(
                GLOBAL_SKIPS,
                extra_env={"TEST_TOTAL_SHARDS": "2", "TEST_SHARD_INDEX": str(index)},
                powershell_calls=2,
            )
            self.assert_passed(result, expected, ignored=False)
            self.assertTrue((self.root / "shard.status").is_file())
            seen |= expected
        self.assertEqual(seen, TESTS)

    def test_missing_shard_index_fails_before_listing(self) -> None:
        result = self.invoke(
            GLOBAL_SKIPS,
            extra_env={"TEST_TOTAL_SHARDS": "2"},
            expected_code=1,
        )
        self.assertIn("SHARD_INDEX must be set", result.stderr)

    def test_complex_and_oversized_filters_keep_real_powershell(self) -> None:
        for filters in ("two words", 'quote"here', "bang!", "%PATH%", "λ", "x" * 1025):
            with self.subTest(filters=filters):
                self.assert_passed(self.invoke(filters, powershell_calls=2), TESTS)
        self.assert_passed(self.invoke("x" * 1024), TESTS)

    def test_benchmarks_remain_excluded_by_original_selection(self) -> None:
        result = self.invoke(GLOBAL_SKIPS, probe=PROBES[1], powershell_calls=2)
        self.assertIn("BENCH_FALLBACK_TEST_RAN", result.stdout)

    def test_failed_list_is_reported_and_cleaned_up(self) -> None:
        result = self.invoke(
            GLOBAL_SKIPS,
            probe=PROBES[1],
            extra_env={"CODEX_LAUNCHER_LIST_FAIL": "1"},
            expected_code=1,
        )
        self.assertIn("INTENTIONAL_LIST_FAILURE", result.stderr)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--bazel-msvc", action="store_true", required=True)
    parser.parse_args()
    if os.name != "nt":
        parser.error("the launcher contract requires native Windows execution")
    powershell = shutil.which("powershell.exe")
    cmd = shutil.which("cmd.exe")
    if not powershell or not cmd:
        parser.error("native cmd.exe and Windows PowerShell are required")
    WorkspaceLauncherSmokeTest.powershell = powershell
    WorkspaceLauncherSmokeTest.cmd = cmd
    WorkspaceLauncherSmokeTest.probes = {
        name: path.resolve(strict=True) for name, path in build_msvc_probes().items()
    }
    unittest.main(argv=[sys.argv[0]])
