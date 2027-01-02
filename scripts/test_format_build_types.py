"""Exercise JSON/build-language separation with the original real buildifier."""

from dataclasses import replace
import importlib.util
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

SPEC = importlib.util.spec_from_file_location(
    "repo_format_build_types_target", Path(__file__).with_name("format.py")
)
FMT = importlib.util.module_from_spec(SPEC)
sys.modules[SPEC.name] = FMT
SPEC.loader.exec_module(FMT)
BUILDIFIER = FMT.REPO_ROOT / "tools" / "buildifier"


class BuildLanguageTypeTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix="build type space' ")
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name).resolve()
        # Admit the complete immutable inputs before switching the fixture root.
        # The original per-record drift and new-neighbor checks remain active.
        for relative in (
            FMT.verified_verbatim_fixture_paths() | FMT.verified_frozen_snapshot_paths()
        ):
            target = self.root / relative
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes((FMT.REPO_ROOT / relative).read_bytes())
        (self.root / "tools").mkdir()
        shutil.copyfile(BUILDIFIER, self.root / "tools" / "buildifier")
        subprocess.run(["git", "init", "-q", str(self.root)], check=True)
        patcher = patch.object(FMT, "REPO_ROOT", self.root)
        patcher.start()
        self.addCleanup(patcher.stop)
        self.json_names = (
            "BUILD.json",
            "WORKSPACE.JSON",
            "MODULE.bazel.json",
            "rules.bzl.json",
            "config.sky.JSON",
        )
        self.retained = {}
        for name in self.json_names:
            value = b'{ "status": false, "missing": null, "original": [3, 1, 3] }\n'
            target = self.root / name
            target.write_bytes(value)
            self.retained[target] = value

    def run_group(self, group):
        # The dataclass's default cwd was created before the fixture root patch.
        # Keep every emitted argv intact and run only in this temporary Git tree.
        isolated = replace(
            group,
            commands=tuple(
                replace(command, cwd=self.root) for command in group.commands
            ),
        )
        return FMT.run_formatter_group(isolated)

    def assert_reports_unchanged(self):
        self.assertEqual(
            {path: path.read_bytes() for path in self.retained}, self.retained
        )
        for path in self.retained:
            self.assertIs(json.loads(path.read_bytes())["status"], False)

    def test_scoped_and_full_build_inventory_preserve_json_and_format_starlark(self):
        names = ("BUILD.bazel", "WORKSPACE", "rules.bzl.generated", "config.sky")
        for scoped in (True, False):
            with self.subTest(scoped=scoped):
                for name in names:
                    (self.root / name).write_bytes(
                        b'filegroup(name="actual",srcs=["b","a"])\n'
                    )
                if scoped:
                    groups = FMT.scoped_formatter_groups(
                        [*names, *self.json_names], check=False
                    )
                    self.assertEqual([g.name for g in groups], ["Bazel/Starlark"])
                    (group,) = groups
                else:
                    group = FMT.buildifier_formatter_group(check=False)
                result = self.run_group(group)
                self.assertEqual(result.returncode, 0, result.output)
                self.assert_reports_unchanged()
                for name in names:
                    self.assertNotEqual(
                        (self.root / name).read_bytes(),
                        b'filegroup(name="actual",srcs=["b","a"])\n',
                    )
                checked = self.run_group(
                    FMT.buildifier_formatter_group(check=True, paths=list(names))
                )
                self.assertEqual(checked.returncode, 0, checked.output)

    def test_json_only_changes_do_not_construct_a_starlark_command(self):
        self.assertEqual(
            FMT.scoped_formatter_groups(list(self.json_names), check=False), ()
        )
        self.assert_reports_unchanged()

    def test_real_starlark_parse_failure_still_fails_and_retains_json(self):
        (self.root / "BUILD.bazel").write_bytes(b"filegroup(\n")
        (group,) = FMT.scoped_formatter_groups(
            ["BUILD.bazel", *self.json_names], check=True
        )
        result = self.run_group(group)
        self.assertNotEqual(result.returncode, 0, result.output)
        self.assert_reports_unchanged()

    def test_scoped_and_full_build_inventory_preserve_logs_and_format_starlark(self):
        logs = (
            "BUILD.stdout.log",
            "BUILD.stderr.LOG",
            "WORKSPACE.trace.log",
            "rules.bzl.stdout.log",
            "config.sky.stderr.log",
        )
        names = ("BUILD.bazel", "WORKSPACE.generated", "BUILD.log.bazel", "rules.bzl")
        for scoped in (True, False):
            with self.subTest(scoped=scoped):
                retained = {}
                for index, name in enumerate(logs):
                    data = (
                        b"build stdout: original diagnostic\n"
                        if index % 2
                        else b'filegroup(name="original",srcs=["b","a"])\n'
                    )
                    target = self.root / name
                    target.write_bytes(data)
                    retained[target] = data
                for name in names:
                    (self.root / name).write_bytes(
                        b'filegroup(name="actual",srcs=["b","a"])\n'
                    )
                if scoped:
                    (group,) = FMT.scoped_formatter_groups(
                        [*names, *logs, *self.json_names], check=False
                    )
                else:
                    group = FMT.buildifier_formatter_group(check=False)
                self.assertEqual(list(group.commands[0].args[4:]), sorted(names))
                result = self.run_group(group)
                self.assertEqual(result.returncode, 0, result.output)
                self.assertEqual(
                    {path: path.read_bytes() for path in retained}, retained
                )
                self.assert_reports_unchanged()
                for name in names:
                    self.assertNotEqual(
                        (self.root / name).read_bytes(),
                        b'filegroup(name="actual",srcs=["b","a"])\n',
                    )
                checked = self.run_group(
                    FMT.buildifier_formatter_group(
                        check=True, paths=[*names, *logs, *self.json_names]
                    )
                )
                self.assertEqual(checked.returncode, 0, checked.output)
                self.assertEqual(
                    {path: path.read_bytes() for path in retained}, retained
                )

    def test_log_only_changes_are_ignored_but_real_starlark_errors_still_fail(self):
        name = "BUILD.stdout.log"
        log = self.root / name
        original = b"preserved stdout: unexpected EOF\n"
        log.write_bytes(original)
        self.assertEqual(FMT.scoped_formatter_groups([name], check=False), ())
        (self.root / "BUILD.bazel").write_bytes(b"filegroup(\n")
        (group,) = FMT.scoped_formatter_groups(["BUILD.bazel", name], check=True)
        result = self.run_group(group)
        self.assertNotEqual(result.returncode, 0, result.output)
        self.assertEqual(log.read_bytes(), original)


if __name__ == "__main__":
    unittest.main()
