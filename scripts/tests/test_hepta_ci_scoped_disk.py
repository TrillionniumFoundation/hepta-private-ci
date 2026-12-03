"""Offline guards for the fixed hosted SDK cleanup; real host SDKs are never used."""

import contextlib
import importlib.util
import io
import json
import os
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import patch


SCRIPT = Path(__file__).resolve().parents[1] / "hepta_ci_scoped_disk.py"
spec = importlib.util.spec_from_file_location("hepta_ci_scoped_disk", SCRIPT)
ci = importlib.util.module_from_spec(spec)
spec.loader.exec_module(ci)


class FixedPathsTests(unittest.TestCase):
    def test_only_the_original_three_sdk_paths_are_allowed(self):
        self.assertEqual(
            ci.SDK_PATHS,
            (
                Path("/usr/local/lib/android"),
                Path("/usr/share/dotnet"),
                Path("/opt/ghc"),
            ),
        )

    def test_cli_cannot_supply_a_path(self):
        with (
            contextlib.redirect_stderr(io.StringIO()),
            patch.object(ci, "collect_plan") as collect,
        ):
            with self.assertRaises(SystemExit) as exit:
                ci.main(["--apply", "/tmp/unapproved"])
        self.assertEqual(exit.exception.code, 2)
        collect.assert_not_called()


class GuardedCleanupTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.stack = contextlib.ExitStack()
        self.addCleanup(self.stack.close)
        self.root = Path(temp.name).resolve()
        self.paths = tuple(self.root / name for name in ("android", "dotnet", "ghc"))
        self.workspace = self.root / "repository"
        self.workspace.mkdir()
        self.mountinfo = self.root / "mountinfo"
        self.mountinfo.write_text("1 0 8:1 / / rw - ext4 /dev/root rw\n")
        self.stack.enter_context(patch.object(ci, "MOUNTINFO", self.mountinfo))
        for path in self.paths:
            path.mkdir()
            (path / "sdk-file").write_text("fixture SDK\n")
        self.environment = {
            "RUNNER_OS": "Linux",
            "RUNNER_ENVIRONMENT": "github-hosted",
            "GITHUB_ACTIONS": "true",
            "GITHUB_WORKSPACE": str(self.workspace),
        }
        self.stack.enter_context(patch.object(ci, "SDK_PATHS", self.paths))
        self.stack.enter_context(patch.dict(os.environ, self.environment, clear=True))
        real_lstat = Path.lstat
        self.non_root = set()

        def fixture_owner(path):
            metadata = real_lstat(path)
            if path in self.paths:
                fields = list(metadata)
                fields[4] = 1 if path in self.non_root else 0
                return os.stat_result(fields)
            return metadata

        # Exercise the root-ownership guard without requiring privileged tests.
        self.stack.enter_context(patch.object(Path, "lstat", fixture_owner))

    def workspaces(self):
        return ci.protected_workspaces(self.environment)

    def test_default_is_dry_run_and_never_starts_removal(self):
        output = io.StringIO()
        with (
            contextlib.redirect_stdout(output),
            patch.object(ci.subprocess, "run") as run,
        ):
            ci.main([])
        report = json.loads(output.getvalue())
        self.assertEqual(report["mode"], "dry-run")
        self.assertEqual(
            [row["path"] for row in report["planned"]], list(map(str, self.paths))
        )
        run.assert_not_called()
        self.assertTrue(all((path / "sdk-file").is_file() for path in self.paths))

    def test_all_three_environment_guards_are_mandatory(self):
        for name, invalid in (
            ("RUNNER_OS", "Windows"),
            ("RUNNER_ENVIRONMENT", "self-hosted"),
            ("GITHUB_ACTIONS", "false"),
        ):
            for value in (None, invalid):
                with self.subTest(name=name, value=value):
                    environment = dict(self.environment)
                    if value is None:
                        environment.pop(name)
                    else:
                        environment[name] = value
                    with self.assertRaises(ValueError):
                        ci.protected_workspaces(environment)

    def test_missing_relative_and_non_directory_workspaces_fail(self):
        not_directory = self.root / "file"
        not_directory.write_text("not a workspace")
        for workspace in (
            "",
            "relative",
            str(self.root / "missing"),
            str(not_directory),
        ):
            with self.subTest(workspace=workspace):
                with self.assertRaises((ValueError, OSError)):
                    ci.protected_workspaces(
                        {**self.environment, "GITHUB_WORKSPACE": workspace}
                    )

    def test_missing_sdks_are_omitted(self):
        for path in self.paths:
            (path / "sdk-file").unlink()
            path.rmdir()
        self.assertEqual(ci.collect_plan(self.workspaces()), [])

    def test_non_root_owned_directory_fails(self):
        self.non_root.add(self.paths[1])
        with self.assertRaisesRegex(ValueError, "owned by root"):
            ci.collect_plan(self.workspaces())

    def test_root_symlink_and_regular_file_fail_before_any_removal(self):
        path = self.paths[1]
        (path / "sdk-file").unlink()
        path.rmdir()
        for symlink in (False, True):
            with self.subTest(symlink=symlink):
                if symlink:
                    path.symlink_to(self.workspace, target_is_directory=True)
                else:
                    path.write_text("not a directory")
                with (
                    contextlib.redirect_stderr(io.StringIO()),
                    patch.object(ci.subprocess, "run") as run,
                ):
                    with self.assertRaises(SystemExit) as exit:
                        ci.main(["--apply"])
                self.assertEqual(exit.exception.code, 1)
                run.assert_not_called()
                self.assertTrue((self.paths[0] / "sdk-file").is_file())
                path.unlink()

    def test_parent_symlink_is_rejected_even_when_leaf_is_a_directory(self):
        alias = self.root / "alias"
        alias.symlink_to(self.root, target_is_directory=True)
        aliased = alias / self.paths[0].name
        with patch.object(ci, "SDK_PATHS", (aliased,)):
            with self.assertRaisesRegex(ValueError, "real path"):
                ci.collect_plan(self.workspaces())

    def test_both_directions_of_workspace_overlap_fail(self):
        nested = self.paths[0] / "repository"
        nested.mkdir()
        for workspace in (self.paths[0], nested, self.root):
            with self.subTest(workspace=str(workspace)):
                protected = ci.protected_workspaces(
                    {**self.environment, "GITHUB_WORKSPACE": str(workspace)}
                )
                with self.assertRaisesRegex(ValueError, "overlaps"):
                    ci.collect_plan(protected)

    def test_lexical_workspace_alias_inside_sdk_is_protected(self):
        alias = self.paths[0] / "workspace-link"
        alias.symlink_to(self.workspace, target_is_directory=True)
        protected = ci.protected_workspaces(
            {**self.environment, "GITHUB_WORKSPACE": str(alias)}
        )
        with self.assertRaisesRegex(ValueError, "overlaps"):
            ci.collect_plan(protected)

    def test_sdk_mounts_and_same_device_bind_mounts_are_rejected(self):
        for mount in (self.paths[0], self.paths[0] / "bound-workspace"):
            with self.subTest(mount=str(mount)):
                self.mountinfo.write_text(
                    "1 0 8:1 / / rw - ext4 /dev/root rw\n"
                    f"2 1 8:1 /repository {mount} rw - ext4 /dev/root rw\n"
                )
                with self.assertRaisesRegex(ValueError, "mount point"):
                    ci.collect_plan(self.workspaces())

    def test_mountinfo_escaped_paths_cannot_hide_sdk_submounts(self):
        for escaped in (
            r"space\040name",
            r"tab\011name",
            r"line\012name",
            r"slash\134name",
        ):
            with self.subTest(escaped=escaped):
                self.mountinfo.write_text(
                    "1 0 8:1 / / rw - ext4 /dev/root rw\n"
                    f"2 1 8:1 / {self.paths[0]}/{escaped} rw - ext4 /dev/root rw\n"
                )
                with self.assertRaisesRegex(ValueError, "mount point"):
                    ci.collect_plan(self.workspaces())

    def test_mount_table_must_be_readable_and_valid(self):
        for text in ("", "incomplete\n", "1 0 8:1 / relative rw - ext4 /dev/root rw\n"):
            with self.subTest(text=text):
                self.mountinfo.write_text(text)
                with self.assertRaises(ValueError):
                    ci.collect_plan(self.workspaces())
        self.mountinfo.unlink()
        with self.assertRaises(OSError):
            ci.collect_plan(self.workspaces())

    def test_new_mount_after_planning_stops_apply_before_removal(self):
        protected = self.workspaces()
        plan = ci.collect_plan(protected)
        self.mountinfo.write_text(
            "1 0 8:1 / / rw - ext4 /dev/root rw\n"
            f"2 1 8:1 /repository {self.paths[0]}/bound rw - ext4 /dev/root rw\n"
        )
        with patch.object(ci.subprocess, "run") as run:
            with self.assertRaisesRegex(ValueError, "mount point"):
                ci.apply_plan(plan, protected)
        run.assert_not_called()

    def test_changed_inode_and_forged_target_fail_before_removal(self):
        protected = self.workspaces()
        plan = ci.collect_plan(protected)
        self.paths[0].rename(self.root / "original-android")
        self.paths[0].mkdir()
        with patch.object(ci.subprocess, "run") as run:
            with self.assertRaisesRegex(ValueError, "changed after planning"):
                ci.apply_plan(plan, protected)
            with self.assertRaisesRegex(ValueError, "fixed allowlist"):
                ci.apply_plan([{"path": str(self.workspace)}], protected)
        run.assert_not_called()

    def test_apply_uses_one_filesystem_and_does_not_follow_nested_symlinks(self):
        protected = self.workspaces()
        plan = ci.collect_plan(protected)
        sentinel = self.workspace / "source.rs"
        sentinel.write_text("repository source must survive\n")
        (self.paths[0] / "outside").symlink_to(self.workspace, target_is_directory=True)
        real_run = subprocess.run
        commands = []

        def remove_fixture(command, *, check):
            self.assertTrue(check)
            self.assertEqual(
                command[:-1],
                [
                    "/usr/bin/sudo",
                    "--",
                    "/usr/bin/rm",
                    "-rf",
                    "--one-file-system",
                    "--",
                ],
            )
            self.assertIn(Path(command[-1]), self.paths)
            commands.append(command)
            # Drop only sudo for temporary directories owned by this test user.
            return real_run(command[2:], check=check)

        output = io.StringIO()
        with (
            contextlib.redirect_stdout(output),
            patch.object(ci.subprocess, "run", side_effect=remove_fixture),
        ):
            ci.main(["--apply"])
        planned, applied = map(json.loads, output.getvalue().splitlines())
        self.assertEqual(planned, {"mode": "apply", "planned": plan})
        self.assertEqual(applied, {"removed": list(map(str, self.paths))})
        self.assertEqual(len(commands), 3)
        self.assertTrue(all(not os.path.lexists(path) for path in self.paths))
        self.assertEqual(sentinel.read_text(), "repository source must survive\n")

    def test_removal_failure_propagates_and_stops_later_targets(self):
        protected = self.workspaces()
        plan = ci.collect_plan(protected)
        with patch.object(
            ci.subprocess, "run", side_effect=subprocess.CalledProcessError(1, ["rm"])
        ) as run:
            with self.assertRaises(subprocess.CalledProcessError):
                ci.apply_plan(plan, protected)
        self.assertEqual(run.call_count, 1)
        self.assertTrue(all(path.is_dir() for path in self.paths))

    def test_successful_command_cannot_claim_an_existing_directory_was_removed(self):
        protected = self.workspaces()
        with patch.object(ci.subprocess, "run") as run:
            with self.assertRaisesRegex(ValueError, "remains after removal"):
                ci.apply_plan(ci.collect_plan(protected), protected)
        self.assertEqual(run.call_count, 1)


if __name__ == "__main__":
    unittest.main()
