"""Temporary-repository regressions for source-bound disk capacity admission."""

import contextlib
import importlib.util
import io
import json
import os
from pathlib import Path
import subprocess
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch


SCRIPT = Path(__file__).resolve().parents[1] / "hepta_ci_runner_disk.py"
spec = importlib.util.spec_from_file_location("disk_admission_under_test", SCRIPT)
disk = importlib.util.module_from_spec(spec)
spec.loader.exec_module(disk)


class DiskAdmissionTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.stack = contextlib.ExitStack()
        self.addCleanup(self.stack.close)
        self.root = Path(temporary.name).resolve()
        self.workspace = self.root / "checkout"
        self.workspace.mkdir()
        self.real_run = subprocess.run
        self.git("init", "-q")
        self.git("config", "user.name", "Disk admission regression")
        self.git("config", "user.email", "disk-admission@example.invalid")
        (self.workspace / "codex-rs").mkdir()
        (self.workspace / "codex-rs/source.txt").write_text("exact original source\n")
        self.historical = self.commit()
        (self.workspace / "scripts").mkdir()
        for name in disk.admission.DRIVER_FILES:
            (self.workspace / "scripts" / name).write_bytes(
                SCRIPT.with_name(name).read_bytes()
            )
        self.driver = self.commit()
        self.sdk_paths = tuple(self.root / f"sdk-{index}" for index in range(3))
        for path in self.sdk_paths:
            path.mkdir()
        self.receipt = self.root / "evidence" / "receipt.json"
        self.environment = {
            "GITHUB_ACTIONS": "true",
            "RUNNER_OS": "Linux",
            "RUNNER_ENVIRONMENT": "github-hosted",
            "GITHUB_WORKSPACE": str(self.workspace),
            "SOURCE_SHA": self.driver,
            "TESTED_SHA": self.driver,
            "DRIVER_SHA": self.driver,
        }
        self.stack.enter_context(patch.dict(os.environ, self.environment, clear=True))
        self.stack.enter_context(
            patch.object(disk.cleanup, "SDK_PATHS", self.sdk_paths)
        )
        self.stack.enter_context(
            patch.object(disk.cleanup, "mounted_paths", return_value=(Path("/"),))
        )
        original_lstat = Path.lstat

        def fixture_owner(path):
            metadata = original_lstat(path)
            if path in self.sdk_paths:
                fields = list(metadata)
                fields[4] = 0
                return os.stat_result(fields)
            return metadata

        self.stack.enter_context(patch.object(Path, "lstat", fixture_owner))
        self.free_bytes = 25 * disk.GIB
        self.gain_bytes = 10 * disk.GIB
        self.removals = []
        self.after_remove = None
        self.fail_removal_number = None
        self.password_required_for = None
        self.privileged_calls = []
        self.usage = self.stack.enter_context(
            patch.object(
                disk.shutil,
                "disk_usage",
                side_effect=lambda path: SimpleNamespace(free=self.free_bytes),
            )
        )

        def checked_command(arguments, **kwargs):
            if arguments[0] == "/usr/bin/sudo":
                self.privileged_calls.append(arguments)
                self.assertEqual(arguments[1:3], ["-n", "--"])
                if arguments[3] == self.password_required_for:
                    raise subprocess.CalledProcessError(
                        1, arguments, stderr="sudo: a password is required"
                    )
            if arguments[:4] == ["/usr/bin/sudo", "-n", "--", "/usr/bin/du"]:
                self.assertEqual(arguments[4:-1], ["-sB1", "--one-file-system", "--"])
                self.assertIn(Path(arguments[-1]), self.sdk_paths)
                return subprocess.CompletedProcess(
                    arguments, 0, stdout="4096\t" + arguments[-1] + "\n"
                )
            if tuple(arguments[:-1]) == disk.cleanup.REMOVE_COMMAND:
                target = Path(arguments[-1])
                self.assertIn(target, self.sdk_paths)
                if self.fail_removal_number == len(self.removals) + 1:
                    raise subprocess.CalledProcessError(1, arguments)
                target.rmdir()
                self.removals.append(str(target))
                self.free_bytes += self.gain_bytes
                if self.after_remove is not None:
                    self.after_remove()
                return subprocess.CompletedProcess(arguments, 0)
            return self.real_run(arguments, **kwargs)

        self.stack.enter_context(
            patch.object(subprocess, "run", side_effect=checked_command)
        )

    def git(self, *arguments):
        return self.real_run(
            ["git", "-C", str(self.workspace), *arguments],
            capture_output=True,
            text=True,
            check=True,
        ).stdout.strip()

    def commit(self):
        self.git("add", ".")
        self.git("commit", "-qm", "exact-source fixture")
        return self.git("rev-parse", "HEAD")

    def invoke(self, *arguments):
        with contextlib.redirect_stdout(io.StringIO()):
            code = disk.main(["--receipt", str(self.receipt), *arguments])
        return code, json.loads(self.receipt.read_text())

    def test_default_dry_run_does_not_delete_or_claim_reclaimed_capacity(self):
        self.free_bytes = 10 * disk.GIB
        code, report = self.invoke()
        self.assertEqual(code, 0)
        self.assertEqual(report["status"], "dry-run")
        self.assertFalse(report["apply"])
        self.assertFalse(report["sufficient"])
        self.assertEqual(report["observed_free_change_bytes"], 0)
        self.assertEqual(self.removals, [])
        self.assertTrue(all(path.is_dir() for path in self.sdk_paths))

    def test_sufficient_capacity_performs_zero_removals(self):
        code, report = self.invoke("--apply")
        self.assertEqual(code, 0)
        self.assertEqual(report["minimum_free_bytes"], 20 * disk.GIB)
        self.assertEqual(report["sdk_paths_reclaimed_or_planned"], [])
        self.assertEqual(self.removals, [])
        self.assertTrue(report["source_unchanged"])

    def test_sufficient_capacity_admits_without_touching_ineligible_sdks(self):
        target = self.sdk_paths[0]
        original_lstat = Path.lstat

        def not_root_owned(path):
            metadata = original_lstat(path)
            if path == target:
                fields = list(metadata)
                fields[4] = 1000
                return os.stat_result(fields)
            return metadata

        for obstacle in ("symlink", "mounted", "not-root-owned"):
            with self.subTest(obstacle=obstacle), contextlib.ExitStack() as stack:
                if obstacle == "symlink":
                    target.rmdir()
                    target.symlink_to(self.workspace, target_is_directory=True)
                    stack.callback(target.mkdir)
                    stack.callback(target.unlink)
                elif obstacle == "mounted":
                    stack.enter_context(
                        patch.object(
                            disk.cleanup, "mounted_paths", return_value=(target,)
                        )
                    )
                else:
                    stack.enter_context(patch.object(Path, "lstat", not_root_owned))
                code, report = self.invoke("--apply")
                self.assertEqual(code, 0)
                self.assertEqual(report["status"], "passed")
                self.assertTrue(report["sufficient"])
                self.assertTrue(report["source_unchanged"])
                self.assertEqual(report["after_free_bytes"], 25 * disk.GIB)
                self.assertEqual(report["sdk_paths_reclaimed_or_planned"], [])
                self.assertEqual(report["removed_sdk_roots"], [])
                self.assertEqual(self.privileged_calls, [])
                self.assertEqual(self.removals, [])

    def test_noninteractive_sudo_refusal_fails_with_receipt_and_no_removals(self):
        self.free_bytes = 10 * disk.GIB
        for executable in ("/usr/bin/du", "/usr/bin/rm"):
            with self.subTest(executable=executable):
                self.password_required_for = executable
                self.privileged_calls.clear()
                code, report = self.invoke("--apply")
                self.assertEqual(code, 1)
                self.assertEqual(report["status"], "failed")
                self.assertTrue(report["source_unchanged"])
                self.assertFalse(report["sufficient"])
                self.assertEqual(report["after_free_bytes"], 10 * disk.GIB)
                self.assertEqual(report["removed_sdk_roots"], [])
                self.assertEqual(self.removals, [])
                self.assertTrue(all(path.is_dir() for path in self.sdk_paths))
                self.assertEqual(self.privileged_calls[-1][3], executable)
                self.assertEqual(
                    len(self.privileged_calls), 1 if executable == "/usr/bin/du" else 2
                )

    def test_reaching_twenty_gib_stops_before_later_sdks(self):
        self.free_bytes = 10 * disk.GIB
        code, report = self.invoke("--apply")
        self.assertEqual(code, 0)
        self.assertEqual(self.removals, [str(self.sdk_paths[0])])
        self.assertEqual(report["after_free_bytes"], 20 * disk.GIB)
        self.assertEqual(
            report["removed_sdk_roots"],
            [{"path": str(self.sdk_paths[0]), "du_bytes": 4096}],
        )
        self.assertTrue(all(path.is_dir() for path in self.sdk_paths[1:]))

    def test_legacy_diagnostic_twelve_gib_remains_explicit(self):
        self.free_bytes = 12 * disk.GIB
        code, report = self.invoke("--apply", "--min-free-gib", "12")
        self.assertEqual(code, 0)
        self.assertEqual(report["target_free_bytes"], 12 * disk.GIB)
        self.assertEqual(self.removals, [])

    def test_cli_capacity_bounds_fail_before_side_effects(self):
        for value in ("7", "81"):
            with self.subTest(value=value), contextlib.redirect_stderr(io.StringIO()):
                with self.assertRaises(SystemExit) as error:
                    self.invoke("--apply", "--min-free-gib", value)
                self.assertEqual(error.exception.code, 2)
        self.assertFalse(self.receipt.exists())
        self.assertEqual(self.removals, [])

    def test_linux_environment_marker_cannot_replace_the_actual_host_check(self):
        with patch.object(disk.platform, "system", return_value="Darwin"):
            with self.assertRaisesRegex(RuntimeError, "actual Linux"):
                self.invoke("--apply")
        self.assertFalse(self.receipt.exists())
        self.assertEqual(self.removals, [])

    def test_exhausted_fixed_plan_fails_with_durable_receipt(self):
        self.free_bytes = 0
        self.gain_bytes = disk.GIB
        code, report = self.invoke("--apply")
        self.assertEqual(code, 1)
        self.assertEqual(report["status"], "failed")
        self.assertFalse(report["sufficient"])
        self.assertEqual(self.removals, list(map(str, self.sdk_paths)))
        self.assertEqual(report["after_free_bytes"], 3 * disk.GIB)
        self.assertTrue(report["source_unchanged"])

    def test_partial_failure_retains_actual_completed_removals_and_observation(self):
        self.free_bytes = 10 * disk.GIB
        self.gain_bytes = disk.GIB
        self.fail_removal_number = 2
        code, report = self.invoke("--apply")
        self.assertEqual(code, 1)
        self.assertEqual(
            report["sdk_paths_reclaimed_or_planned"], [str(self.sdk_paths[0])]
        )
        self.assertEqual(report["after_free_bytes"], 11 * disk.GIB)
        self.assertTrue(self.sdk_paths[1].is_dir())

    def test_all_sdk_guards_run_before_any_removal(self):
        self.free_bytes = 10 * disk.GIB
        self.sdk_paths[1].rmdir()
        self.sdk_paths[1].symlink_to(self.workspace, target_is_directory=True)
        code, report = self.invoke("--apply")
        self.assertEqual(code, 1)
        self.assertEqual(report["status"], "failed")
        self.assertEqual(self.removals, [])

    def test_external_build_filesystem_is_measured_and_other_disks_are_not_reclaimed(
        self,
    ):
        target = self.root / "separate-build-filesystem"
        target.mkdir()
        original_stat = Path.stat

        def target_device(path, **kwargs):
            metadata = original_stat(path, **kwargs)
            if path == target:
                fields = list(metadata)
                fields[2] += 10000
                return os.stat_result(fields)
            return metadata

        self.free_bytes = 10 * disk.GIB
        with (
            patch.dict(os.environ, {"CARGO_TARGET_DIR": str(target)}),
            patch.object(Path, "stat", target_device),
        ):
            code, report = self.invoke("--apply")
        self.assertEqual(code, 1)
        self.assertEqual(report["build_capacity"]["measured_path"], str(target))
        self.assertEqual(self.removals, [])
        self.assertEqual(len(report["sdk_paths_skipped"]), 3)
        self.assertTrue(
            all(call.args == (target,) for call in self.usage.call_args_list)
        )

    def test_build_alias_inside_sdk_is_protected(self):
        self.free_bytes = 10 * disk.GIB
        target = self.root / "external-build"
        target.mkdir()
        alias = self.sdk_paths[0] / "build-link"
        alias.symlink_to(target, target_is_directory=True)
        with patch.dict(os.environ, {"CARGO_TARGET_DIR": str(alias)}):
            code, report = self.invoke("--apply")
        self.assertEqual(code, 1)
        self.assertIn("overlaps", report["error"])
        self.assertEqual(self.removals, [])

    def test_lexical_workspace_inside_sdk_survives_canonical_source_binding(self):
        self.free_bytes = 10 * disk.GIB
        alias = self.sdk_paths[0] / "workspace-link"
        alias.symlink_to(self.workspace, target_is_directory=True)
        with patch.dict(os.environ, {"GITHUB_WORKSPACE": str(alias)}):
            code, report = self.invoke("--apply")
        self.assertEqual(code, 1)
        self.assertIn("overlaps", report["error"])
        self.assertEqual(self.removals, [])
        self.assertTrue(alias.is_symlink())

    def test_bad_source_identity_and_dirty_source_refuse_before_cleanup(self):
        with patch.dict(os.environ, {"SOURCE_SHA": "f" * 40, "TESTED_SHA": "f" * 40}):
            with self.assertRaises(ValueError):
                self.invoke("--apply")
        (self.workspace / "codex-rs/source.txt").write_text("dirty source\n")
        with self.assertRaises(subprocess.CalledProcessError):
            self.invoke("--apply")
        self.assertEqual(self.removals, [])
        self.assertFalse(self.receipt.exists())

    def test_historical_tested_tree_and_current_driver_keep_distinct_identities(self):
        self.git("checkout", "--detach", self.historical)
        with patch.dict(
            os.environ, {"SOURCE_SHA": self.historical, "TESTED_SHA": self.historical}
        ):
            code, report = self.invoke("--apply", "--min-free-gib", "12")
        self.assertEqual(code, 0)
        self.assertEqual(report["driver_sha"], self.driver)
        self.assertEqual(report["tested_sha"], self.historical)
        self.assertNotEqual(report["driver_sha"], report["tested_sha"])

    def test_driver_byte_mismatch_is_not_accepted_as_exact_driver(self):
        copied = self.root / "driver-copy"
        copied.mkdir()
        for name in disk.admission.DRIVER_FILES:
            (copied / name).write_bytes(SCRIPT.with_name(name).read_bytes())
        (copied / "hepta_ci_scoped_disk.py").write_text("changed driver\n")
        with self.assertRaisesRegex(ValueError, "driver bytes differ"):
            disk.admission.bind_source(self.workspace, copied, os.environ)

    def test_clean_checkout_switch_after_cleanup_still_fails_source_proof(self):
        self.free_bytes = 10 * disk.GIB
        self.after_remove = lambda: self.git("checkout", "--detach", self.historical)
        code, report = self.invoke("--apply")
        self.assertEqual(code, 1)
        self.assertFalse(report["source_unchanged"])
        self.assertEqual(self.git("status", "--porcelain", "--untracked-files=no"), "")

    def test_relative_receipts_and_symlink_redirection_into_source_are_rejected(self):
        for receipt in (Path("relative.json"), self.workspace / "receipt.json"):
            with self.subTest(receipt=str(receipt)), self.assertRaises(ValueError):
                disk.admission.validate_receipt(receipt, (self.workspace,))
        link = self.root / "source-link"
        link.symlink_to(self.workspace, target_is_directory=True)
        with self.assertRaises(ValueError):
            disk.admission.validate_receipt(link / "receipt.json", (self.workspace,))

    def test_atomic_receipt_failure_preserves_previous_file_and_removes_staging_file(
        self,
    ):
        self.receipt.parent.mkdir()
        original = '{"previous": true}\n'
        self.receipt.write_text(original)
        with patch.object(
            disk.admission.os, "replace", side_effect=OSError("fixture write failure")
        ):
            with self.assertRaises(OSError):
                disk.admission.write_receipt(
                    self.receipt, {"new": True}, (self.workspace,)
                )
        self.assertEqual(self.receipt.read_text(), original)
        self.assertEqual(list(self.receipt.parent.iterdir()), [self.receipt])


if __name__ == "__main__":
    unittest.main()
