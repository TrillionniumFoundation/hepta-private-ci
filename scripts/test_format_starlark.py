"""Keep scientific build receipts outside the Starlark formatter's inputs."""

import importlib.util
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch


SPEC = importlib.util.spec_from_file_location(
    "repo_format_starlark_target", Path(__file__).with_name("format.py")
)
FMT = importlib.util.module_from_spec(SPEC)
sys.modules[SPEC.name] = FMT
SPEC.loader.exec_module(FMT)


class StarlarkInputTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory(prefix="starlark-inputs-")
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name).resolve()
        patcher = patch.object(FMT, "REPO_ROOT", self.root)
        patcher.start()
        self.addCleanup(patcher.stop)
        self.git("init", "-q")
        self.git("config", "user.name", "Formatter Regression")
        self.git("config", "user.email", "formatter@localhost")
        self.write("README.md", b"fixture\n")
        self.git("add", ".")
        self.git("commit", "-qm", "base")

    def git(self, *args):
        return subprocess.check_output(["git", *args], cwd=self.root)

    def write(self, name, value):
        path = self.root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(value)

    def populate(self):
        sources = [
            "BUILD",
            "bazel/BUILD.bazel",
            "bazel/WORKSPACE",
            "bazel/WORKSPACE.bazel",
            "MODULE.bazel",
            "third_party/lib.BUILD.bazel",
            "bazel/tool.MODULE.bazel",
            "bazel/rules.bzl",
            "bazel/template.bzl.tpl",
            "bazel/rules.sky",
            "bazel/template.sky.tpl",
            "research/source copy/BUILD.bazel",
        ]
        receipts = {
            "research/native_bridge/build_1/BUILD.json": b'{"exit_code": 0}\n',
            "research/native_bridge/build_2/BUILD.json": b'{"exit_code": 1}\n',
            "research/source/BUILD.stdout.log": b"original process output\n",
            "tools/hcsn/qualification/BUILD.json": b'{"native": false}\n',
            "research/WORKSPACE.json": b'{"source": "original"}\n',
            "research/WORKSPACE.stderr.log": b"original error output\n",
            "MODULE.bazel.lock": b'{"lockFileVersion": 7}\n',
        }
        for name in sources:
            self.write(name, b'filegroup(name = "fixture")\n')
        for name, value in receipts.items():
            self.write(name, value)
        self.git("add", "bazel", "research/native_bridge")
        return sorted(sources), receipts

    def selected_paths(self, group):
        self.assertEqual(group.name, "Bazel/Starlark")
        self.assertEqual(len(group.commands), 1)
        command = group.commands[0]
        self.assertIn("-mode=check", command.args)
        return list(command.args[command.args.index("-lint=off") + 1 :])

    def test_full_git_inventory_preserves_receipts_and_keeps_build_sources(self):
        sources, receipts = self.populate()

        group = FMT.buildifier_formatter_group(check=True)

        self.assertEqual(self.selected_paths(group), sources)
        self.assertEqual(
            {name: (self.root / name).read_bytes() for name in receipts}, receipts
        )

    def test_changed_paths_share_the_same_starlark_scope_as_full_inventory(self):
        sources, receipts = self.populate()

        groups = FMT.scoped_formatter_groups(FMT.changed_paths(), check=True)

        self.assertEqual(len(groups), 1)
        self.assertEqual(self.selected_paths(groups[0]), sources)
        self.assertEqual(
            {name: (self.root / name).read_bytes() for name in receipts}, receipts
        )

    def test_receipt_only_repository_never_starts_buildifier_without_filenames(self):
        self.write("research/BUILD.json", b'{"exit_code": 0}\n')
        self.write("research/WORKSPACE.log", b"original bytes\n")

        group = FMT.buildifier_formatter_group(check=True)

        self.assertEqual(group.commands, ())
        with patch.object(FMT.subprocess, "run") as runner:
            self.assertEqual(
                FMT.run_formatter_group(group),
                FMT.FormatterResult("Bazel/Starlark", "", 0),
            )
        runner.assert_not_called()
        self.assertEqual(
            FMT.scoped_formatter_groups(FMT.changed_paths(), check=True), ()
        )


if __name__ == "__main__":
    unittest.main()
