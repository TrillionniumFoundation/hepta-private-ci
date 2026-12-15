#!/usr/bin/env python3
"""Normal filesystem and recording-command tests; never clean the host."""

from __future__ import annotations

import copy
import importlib.util
import io
import json
import os
import sys
import tempfile
import types
import unittest
from contextlib import redirect_stdout, redirect_stderr
from pathlib import Path
from unittest import mock

import hepta_runner_disk as disk


class RunnerDiskTests(unittest.TestCase):
    def setUp(self) -> None:
        temporary = tempfile.TemporaryDirectory(prefix="hepta-runner-disk-test-")
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name).resolve()
        self.workspace = self.root / "workspace"
        self.runner_temp = self.root / "runner-temp"
        self.home = self.root / "home"
        for path in (self.workspace, self.runner_temp, self.home):
            path.mkdir()
        self.roots = tuple(
            self.root / "sdks" / name for name in ("android", "ghc", "ghcup")
        )
        for path in self.roots:
            path.mkdir(parents=True)
        self.env = {
            "GITHUB_ACTIONS": "true",
            "RUNNER_ENVIRONMENT": "github-hosted",
            "RUNNER_OS": "Linux",
            "GITHUB_WORKSPACE": str(self.workspace),
            "RUNNER_TEMP": str(self.runner_temp),
            "HOME": str(self.home),
            "PATH": "",
        }
        self.commands = []
        self.checkpoints = []
        for patcher in (
            mock.patch.object(disk.sys, "platform", "linux"),
            mock.patch.object(disk, "CLEANUP_ROOTS", self.roots),
            mock.patch.object(disk, "mount_points", return_value=(Path("/"),)),
            mock.patch.object(disk.shutil, "which", return_value=None),
        ):
            patcher.start()
            self.addCleanup(patcher.stop)
        self.usage = mock.patch.object(
            disk.shutil, "disk_usage", return_value=self.free_space(12 * 1024**3)
        ).start()
        self.addCleanup(mock.patch.stopall)
        self.command = mock.patch.object(
            disk, "record_command", side_effect=self.record
        ).start()

    @staticmethod
    def free_space(free: int):
        return types.SimpleNamespace(
            total=64 * 1024**3, used=64 * 1024**3 - free, free=free
        )

    def record(self, command):
        self.commands.append(list(command))
        return {"command": list(command), "exit_code": 0, "stdout": "", "stderr": ""}

    def phase(self, phase="prepare"):
        return disk.run_phase(
            phase,
            self.env,
            lambda report: self.checkpoints.append(copy.deepcopy(report)),
        )

    def removals(self):
        return [
            command for command in self.commands if command[:3] == ["sudo", "-n", "rm"]
        ]

    def test_preparation_records_capacity_and_fixed_nonfollowing_removals(self):
        report, code = self.phase()
        self.assertEqual(code, 0)
        self.assertEqual(report["status"], "passed")
        self.assertEqual(set(report["snapshots"]), {"before", "after"})
        self.assertEqual(
            report["capacity"]["locations"], {"workspace": True, "temp": True}
        )
        self.assertEqual(
            self.removals(),
            [
                [
                    "sudo",
                    "-n",
                    "rm",
                    "-rf",
                    "--one-file-system",
                    "--preserve-root=all",
                    "--",
                    str(path),
                ]
                for path in self.roots
            ],
        )
        self.assertEqual(self.checkpoints[0]["snapshots"].keys(), {"before"})
        self.assertFalse(self.checkpoints[0]["cleanup"])
        self.assertEqual(self.checkpoints[-1], report)
        self.assertTrue(
            all(path.is_dir() for path in self.roots), "commands are recording-only"
        )

    def test_other_hosts_do_not_inspect_or_clean_filesystems(self):
        changes = (
            {"GITHUB_ACTIONS": "false"},
            {"RUNNER_ENVIRONMENT": "self-hosted"},
            {"RUNNER_ENVIRONMENT": ""},
            {"RUNNER_OS": "Windows"},
        )
        for change in changes:
            with self.subTest(change=change):
                report, code = disk.run_phase("prepare", {**self.env, **change})
                self.assertEqual((report["status"], code), ("skipped", 0))
        with mock.patch.object(disk.sys, "platform", "darwin"):
            report, code = self.phase()
            self.assertEqual((report["status"], code), ("skipped", 0))
        self.usage.assert_not_called()
        self.command.assert_not_called()

    def test_workspace_nested_in_sdk_is_preserved(self):
        workspace = self.roots[0] / "checkout"
        workspace.mkdir()
        self.env["GITHUB_WORKSPACE"] = str(workspace)
        report, code = self.phase()
        self.assertEqual(code, 0)
        self.assertIn("overlaps required path", report["cleanup"][0]["skip_reason"])
        self.assertNotIn(
            str(self.roots[0]), [command[-1] for command in self.removals()]
        )

    def test_runner_temp_nested_in_sdk_is_preserved(self):
        self.env["RUNNER_TEMP"] = str(self.roots[1])
        report, code = self.phase()
        self.assertEqual(code, 0)
        self.assertIn("overlaps required path", report["cleanup"][1]["skip_reason"])

    def test_cargo_rustup_v8_and_target_bindings_are_preserved(self):
        for key in (
            "CARGO_HOME",
            "RUSTUP_HOME",
            "RUSTY_V8_ARCHIVE",
            "RUSTY_V8_SRC_BINDING_PATH",
            "CARGO_TARGET_DIR",
        ):
            with self.subTest(key=key):
                self.commands.clear()
                env = {**self.env, key: str(self.roots[0] / "required-input")}
                report, code = disk.run_phase("prepare", env)
                self.assertEqual(code, 0)
                self.assertIn(
                    "overlaps required path", report["cleanup"][0]["skip_reason"]
                )
                self.assertNotIn(
                    str(self.roots[0]), [command[-1] for command in self.removals()]
                )

    def test_resolved_required_executable_is_preserved(self):
        executable = self.roots[0] / "pwsh"
        executable.write_text("fixture", encoding="utf-8")
        with mock.patch.object(
            disk.shutil,
            "which",
            side_effect=lambda tool, **_: str(executable) if tool == "pwsh" else None,
        ):
            report, code = self.phase()
        self.assertEqual(code, 0)
        self.assertIn("overlaps required path", report["cleanup"][0]["skip_reason"])

    def test_symlink_sdk_root_is_not_followed(self):
        root = self.roots[0]
        root.rmdir()
        root.symlink_to(self.workspace, target_is_directory=True)
        report, code = self.phase()
        self.assertEqual(code, 0)
        self.assertIn("symlink component", report["cleanup"][0]["skip_reason"])
        self.assertTrue(self.workspace.is_dir())
        self.assertNotIn(str(root), [command[-1] for command in self.removals()])

    def test_symlink_parent_is_not_followed(self):
        alias = self.root / "sdk-alias"
        alias.symlink_to(self.roots[0].parent, target_is_directory=True)
        with mock.patch.object(disk, "CLEANUP_ROOTS", (alias / "android",)):
            report, code = self.phase()
        self.assertEqual(code, 0)
        self.assertIn("symlink component", report["cleanup"][0]["skip_reason"])
        self.assertFalse(self.removals())

    def test_mount_root_and_nested_mount_are_retained(self):
        for mounted in (self.roots[0], self.roots[0] / "mounted-child"):
            with self.subTest(mounted=mounted):
                self.commands.clear()
                with mock.patch.object(
                    disk, "mount_points", return_value=(Path("/"), mounted)
                ):
                    report, code = self.phase()
                self.assertEqual(code, 0)
                self.assertIn(
                    "contains mounted directory", report["cleanup"][0]["skip_reason"]
                )
                self.assertNotIn(
                    str(self.roots[0]), [command[-1] for command in self.removals()]
                )

    def test_missing_sdk_does_not_block_other_fixed_directories(self):
        self.roots[0].rmdir()
        report, code = self.phase()
        self.assertEqual(code, 0)
        self.assertEqual(report["cleanup"][0]["skip_reason"], "not installed")
        self.assertEqual(len(self.removals()), 2)

    def test_non_directory_sdk_path_is_retained(self):
        self.roots[0].rmdir()
        self.roots[0].write_text("fixture", encoding="utf-8")
        report, code = self.phase()
        self.assertEqual(code, 0)
        self.assertIn("not a directory", report["cleanup"][0]["skip_reason"])
        self.assertEqual(len(self.removals()), 2)

    def test_non_allowlisted_cleanup_path_is_rejected(self):
        with self.assertRaisesRegex(ValueError, "fixed SDK list"):
            disk.cleanup_skip_reason(self.workspace, (), ())
        self.command.assert_not_called()

    def test_path_is_rechecked_after_size_observation(self):
        with mock.patch.object(disk, "CLEANUP_ROOTS", (self.roots[0],)):
            with mock.patch.object(
                disk,
                "cleanup_skip_reason",
                side_effect=(None, "directory binding changed"),
            ) as check:
                report, code = self.phase()
        self.assertEqual(code, 0)
        self.assertEqual(check.call_count, 2)
        self.assertEqual(
            report["cleanup"][0]["skip_reason"], "directory binding changed"
        )
        self.assertEqual(len(self.commands), 1)
        self.assertEqual(self.commands[0][:3], ["sudo", "-n", "du"])
        self.assertFalse(self.removals())

    def test_failed_size_diagnostic_is_retained_without_faking_cleanup_failure(self):
        def execute(command):
            result = self.record(command)
            if command[2] == "du":
                result.update(exit_code=1, stderr="diagnostic unavailable")
            return result

        self.command.side_effect = execute
        report, code = self.phase()
        self.assertEqual(code, 0)
        self.assertEqual(report["cleanup"][0]["size_before"]["exit_code"], 1)
        self.assertEqual(len(self.removals()), 3)

    def test_failed_removal_stops_and_keeps_before_after_and_error(self):
        def execute(command):
            result = self.record(command)
            if command[2] == "rm":
                result.update(exit_code=7, stderr="fixture removal failure")
            return result

        self.command.side_effect = execute
        report, code = self.phase()
        self.assertEqual(code, 1)
        self.assertEqual(report["status"], "failed")
        self.assertIn("removal failed", report["error"])
        self.assertEqual(set(report["snapshots"]), {"before", "after"})
        self.assertEqual(len(self.removals()), 1)
        self.assertEqual(report["cleanup"][0]["removal"]["exit_code"], 7)
        self.assertEqual(self.checkpoints[-1], report)

    def test_each_location_must_meet_capacity_floor_even_on_same_device(self):
        for low in ("workspace", "temp"):
            with self.subTest(low=low):
                high = self.free_space(disk.MIN_FREE_BYTES)
                small = self.free_space(disk.MIN_FREE_BYTES - 1)
                self.usage.side_effect = [
                    high,
                    high,
                    small if low == "workspace" else high,
                    small if low == "temp" else high,
                ]
                report, code = self.phase()
                self.assertEqual(code, 1)
                self.assertFalse(report["capacity"]["locations"][low])
                other = "temp" if low == "workspace" else "workspace"
                self.assertTrue(report["capacity"]["locations"][other])
                self.assertEqual(len(report["snapshots"]["after"]["filesystems"]), 1)
                self.assertIn("less than 6 GiB", report["error"])

    def test_exact_capacity_floor_is_accepted(self):
        self.usage.return_value = self.free_space(disk.MIN_FREE_BYTES)
        report, code = self.phase()
        self.assertEqual(code, 0)
        self.assertTrue(report["capacity"]["passed"])

    def test_separate_devices_remain_separate_diagnostics(self):
        locations = {"workspace": self.workspace, "temp": self.runner_temp}
        with mock.patch.object(
            Path,
            "stat",
            autospec=True,
            side_effect=lambda path: types.SimpleNamespace(
                st_dev=11 if path == self.workspace else 22
            ),
        ):
            observed = disk.disk_snapshot(locations)
        self.assertEqual(set(observed["filesystems"]), {"11", "22"})
        self.assertEqual(observed["filesystems"]["11"]["locations"], ["workspace"])
        self.assertEqual(observed["filesystems"]["22"]["locations"], ["temp"])

    def test_after_tests_only_observes_and_does_not_reapply_prepare_floor(self):
        target = self.workspace / "codex-rs" / "target"
        target.mkdir(parents=True)
        (target / "fixture").write_text("artifact", encoding="utf-8")
        self.usage.return_value = self.free_space(1)
        report, code = self.phase("after-tests")
        self.assertEqual(code, 0)
        self.assertEqual(set(report["snapshots"]), {"after-tests"})
        self.assertNotIn("capacity", report)
        self.assertEqual(self.commands, [["du", "-sk", "--", str(target)]])
        self.assertFalse(self.removals())

    def test_invalid_location_fails_before_any_cleanup(self):
        for value in ("", "relative", str(self.root / "missing"), "/"):
            with self.subTest(value=value):
                report, code = disk.run_phase(
                    "prepare", {**self.env, "GITHUB_WORKSPACE": value}
                )
                self.assertEqual(code, 1)
                self.assertIn("GITHUB_WORKSPACE", report["error"])
        self.command.assert_not_called()

    def test_missing_mount_information_is_not_permission_to_clean(self):
        with mock.patch.object(
            disk, "mount_points", side_effect=OSError("missing mount metadata")
        ):
            report, code = self.phase()
        self.assertEqual(code, 1)
        self.assertEqual(set(report["snapshots"]), {"before", "after"})
        self.assertIn("missing mount metadata", report["error"])
        self.command.assert_not_called()

    def test_cli_writes_complete_report_for_success_and_capacity_failure(self):
        for free, expected in ((disk.MIN_FREE_BYTES, 0), (disk.MIN_FREE_BYTES - 1, 1)):
            with self.subTest(free=free):
                output = self.runner_temp / f"disk-{free}.json"
                self.usage.return_value = self.free_space(free)
                with (
                    mock.patch.dict(os.environ, self.env, clear=True),
                    redirect_stdout(io.StringIO()),
                ):
                    code = disk.main(["--phase", "prepare", "--output", str(output)])
                report = json.loads(output.read_text(encoding="utf-8"))
                self.assertEqual(code, expected)
                self.assertEqual(
                    report["status"], "passed" if expected == 0 else "failed"
                )
                self.assertEqual(set(report["snapshots"]), {"before", "after"})
                self.assertEqual(report["capacity"]["passed"], expected == 0)

    def test_cli_does_not_accept_arbitrary_cleanup_roots(self):
        with redirect_stderr(io.StringIO()), self.assertRaises(SystemExit) as raised:
            disk.main(
                [
                    "--phase",
                    "prepare",
                    "--output",
                    str(self.runner_temp / "unused.json"),
                    "--cleanup-root",
                    str(self.workspace),
                ]
            )
        self.assertEqual(raised.exception.code, 2)
        self.command.assert_not_called()


class RunnerDiskScopeTests(unittest.TestCase):
    def test_helper_and_workflow_changes_require_full_native_scope(self):
        root = Path(__file__).resolve().parents[2]
        spec = importlib.util.spec_from_file_location(
            "hepta_ci_scope_for_disk_test", root / "scripts" / "hepta_ci_scope.py"
        )
        scope = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(scope)
        for path in (
            ".github/scripts/hepta_runner_disk.py",
            ".github/scripts/test_hepta_runner_disk.py",
            ".github/workflows/blocking-ci.yml",
        ):
            with self.subTest(path=path):
                selected = scope.select([path])
                self.assertTrue(selected["native"])
                self.assertTrue(selected["full_repo"])


if __name__ == "__main__":
    unittest.main()
