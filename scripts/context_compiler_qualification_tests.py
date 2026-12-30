#!/usr/bin/env python3
"""Exercise receipt gating with local exit-status fixtures, never network commands."""

from __future__ import annotations

import importlib.util
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

SPEC = importlib.util.spec_from_file_location(
    "context_qualification",
    Path(__file__).with_name("context_compiler_qualification.py"),
)
assert SPEC is not None and SPEC.loader is not None
qualification = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(qualification)


class QualificationGateTests(unittest.TestCase):
    def run_fixture(
        self,
        exits: list[tuple[str, int, bool]],
        *,
        expected_head: str = "1" * 40,
        initial_status: str = "",
        final_status: str = "",
    ) -> tuple[int, dict]:
        with tempfile.TemporaryDirectory(
            prefix="context-receipt-fixture-"
        ) as directory:
            fixture = Path(directory)
            manifest = fixture / "manifest.json"
            manifest.write_text("{}\n", encoding="utf-8")
            specs = [
                {
                    "name": name,
                    "cwd": fixture,
                    "argv": [sys.executable, "-c", f"raise SystemExit({exit_code})"],
                    "required": required,
                }
                for name, exit_code, required in exits
            ]
            output = fixture / "receipt"
            with (
                patch.multiple(
                    qualification,
                    ROOT=fixture,
                    CODEX_RS=fixture,
                    MANIFEST=manifest,
                    TRUTH_FILES=(manifest,),
                ),
                patch.object(qualification, "command_specs", return_value=specs),
                patch.object(
                    qualification,
                    "git_output",
                    side_effect=["1" * 40, "2" * 40, initial_status, final_status],
                ),
                patch.object(
                    qualification, "tool_version", return_value={"fixture": True}
                ),
                patch.object(
                    sys,
                    "argv",
                    [
                        "context_compiler_qualification.py",
                        "--expected-head",
                        expected_head,
                        "--output-dir",
                        str(output),
                    ],
                ),
            ):
                exit_code = qualification.main()
            receipt = json.loads(
                (output / "context-compiler-qualification-receipt.json").read_text()
            )
            return exit_code, receipt

    def test_failed_advisory_blocks_even_if_old_metadata_marks_it_optional(self):
        exit_code, receipt = self.run_fixture(
            [("native", 0, True), ("cargo-advisories", 17, False)]
        )
        self.assertEqual(exit_code, 1)
        self.assertEqual(receipt["status"], "failed")
        self.assertEqual(receipt["commands"][1]["exitCode"], 17)
        self.assertFalse(receipt["commands"][1]["required"])
        self.assertTrue(receipt["commands"][1]["logSha256"])

    def test_clean_matching_head_with_successful_commands_passes(self):
        exit_code, receipt = self.run_fixture([("native", 0, True)])
        self.assertEqual(exit_code, 0)
        self.assertEqual(receipt["status"], "passed")
        self.assertTrue(receipt["worktree"]["cleanAfter"])

    def test_head_mismatch_dirty_tree_and_empty_command_set_fail(self):
        cases = [
            ([("native", 0, True)], {"expected_head": "3" * 40}),
            ([("native", 0, True)], {"initial_status": " M src.rs"}),
            ([("native", 0, True)], {"final_status": " M src.rs"}),
            ([], {}),
        ]
        for commands, options in cases:
            with self.subTest(options=options, command_count=len(commands)):
                exit_code, receipt = self.run_fixture(commands, **options)
                self.assertEqual(exit_code, 1)
                self.assertEqual(receipt["status"], "failed")

    def test_real_advisory_command_remains_required(self):
        matches = [
            s for s in qualification.command_specs() if s["name"] == "cargo-advisories"
        ]
        self.assertEqual(len(matches), 1)
        self.assertTrue(matches[0]["required"])
        self.assertEqual(
            matches[0]["argv"], ["cargo", "deny", "--locked", "check", "advisories"]
        )

    def test_native_cli_helper_is_built_before_selected_unit_tests(self):
        specs = qualification.command_specs()
        names = [spec["name"] for spec in specs]
        self.assertEqual(names.count("native-test-helpers"), 1)
        helper = specs[names.index("native-test-helpers")]
        self.assertEqual(helper["cwd"], qualification.CODEX_RS)
        self.assertEqual(
            helper["argv"],
            ["cargo", "build", "--locked", "-p", "codex-cli", "--bin", "codex"],
        )
        self.assertLess(names.index("native-test-helpers"), names.index("unit-tests"))


if __name__ == "__main__":
    unittest.main()
