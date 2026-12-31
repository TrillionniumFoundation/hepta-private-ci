"""Keep frozen JSON/log evidence out of both Starlark formatter entry points."""

import importlib.util
import os
from pathlib import Path
import sys
import unittest
from unittest.mock import patch


SPEC = importlib.util.spec_from_file_location(
    "starlark_format_target", Path(__file__).with_name("format.py")
)
FMT = importlib.util.module_from_spec(SPEC)
sys.modules[SPEC.name] = FMT
SPEC.loader.exec_module(FMT)


class StarlarkScopeTests(unittest.TestCase):
    def test_full_and_changed_routes_keep_sources_and_exclude_evidence(self):
        sources = [
            "BUILD",
            "WORKSPACE",
            "MODULE.bazel",
            "src/BUILD.bazel",
            "templates/BUILD.oss",
            "templates/WORKSPACE.in",
            "rules/test.BUILD.bazel",
            "rules/test.MODULE.bazel",
            "rules/example.bzl",
            "rules/example.sky",
            "templates/example.bzl.in",
            "templates/example.sky.oss",
        ]
        evidence = [
            "research/hcsn_continuation_20261228/editing/native_bridge/build_1/BUILD.json",
            "research/hcsn_continuation_20261228/editing/native_bridge/build_2/BUILD.json",
            "research/ndu/history/persistent_context_transport_source_v1/BUILD.stdout.log",
            "research/ndu/history/persistent_context_transport_source_v2/BUILD.stdout.log",
            "tools/hcsn/reflected_normalized_bp_20261222/qualification/BUILD.json",
            "evidence/WORKSPACE.jsonl",
            "evidence/BUILD.stdout.log.gz",
            "evidence/rules.bzl.json",
            "evidence/rules.sky.jsonl.gz",
        ]
        paths = sources + evidence
        expected = tuple(sorted(sources))
        with patch.object(
            FMT.subprocess,
            "check_output",
            return_value=b"\0".join(os.fsencode(path) for path in paths) + b"\0",
        ):
            full = FMT.buildifier_formatter_group(check=True)
        (changed,) = FMT.scoped_formatter_groups(paths, check=True)
        self.assertEqual(full.commands[0].args[4:], expected)
        self.assertEqual(changed.commands[0].args, full.commands[0].args)

    def test_evidence_only_change_does_not_launch_buildifier(self):
        self.assertEqual(
            FMT.scoped_formatter_groups(
                ["research/BUILD.json", "research/BUILD.stdout.log"], check=True
            ),
            (),
        )


if __name__ == "__main__":
    unittest.main()
