#!/usr/bin/env python3
"""Controller guards and retained-log checks; mocks never represent native work."""

import json
import os
from pathlib import Path
import shutil
import tempfile
import unittest
from unittest.mock import patch

import hepta_agentd_postprocess_ubuntu as target


def environment():
    return {"GITHUB_REPOSITORY": target.REPOSITORY, "GITHUB_REF": target.BRANCH,
            "GITHUB_EVENT_NAME": "push", "RUNNER_ENVIRONMENT": "github-hosted",
            "GITHUB_RUN_ATTEMPT": "1", "GITHUB_SHA": "a" * 40}


def production():
    return {"commit": target.PRODUCTION, "tree": target.PRODUCTION_TREE,
            "parents": ["6b2307479b6213e1b64a1da1e2cd11a25d4557c6"], "dirty": False}


def delta():
    return b"".join(b"A\0" + path.encode() + b"\0" for path in sorted(target.ADDED_PATHS))


class PostprocessOnlyControls(unittest.TestCase):
    def test_exact_hosted_activation_and_attempt_are_required(self):
        self.assertEqual(target.context(environment(), "linux"), "a" * 40)
        for key, value in [("GITHUB_REF", "refs/heads/main"), ("GITHUB_REPOSITORY", "other/repo"),
                           ("GITHUB_EVENT_NAME", "workflow_dispatch"), ("RUNNER_ENVIRONMENT", "self-hosted"),
                           ("GITHUB_RUN_ATTEMPT", "2"), ("GITHUB_SHA", "not-a-sha")]:
            with self.subTest(key=key), self.assertRaises(ValueError):
                target.context({**environment(), key: value}, "linux")
        with self.assertRaises(ValueError):
            target.context(environment(), "darwin")

    def test_clean_exact_original_commit_tree_and_parent_are_binding(self):
        target.production_identity(production())
        for key, value in [("commit", "a" * 40), ("tree", "b" * 40),
                           ("parents", []), ("dirty", True)]:
            with self.subTest(key=key), self.assertRaises(ValueError):
                target.production_identity({**production(), key: value})

    def test_exact_five_additions_are_accepted(self):
        target.scope_rows(delta())

    def test_extra_missing_modified_renamed_or_malformed_delta_is_refused(self):
        cases = [delta() + b"A\0codex-rs/changed.rs\0", delta().split(b"\0", 2)[2],
                 delta().replace(b"A\0", b"M\0", 1), delta().replace(b"A\0", b"R100\0", 1), delta()[:-1]]
        for value in cases:
            with self.subTest(delta=value[:80]), self.assertRaises(ValueError):
                target.scope_rows(value)

    def test_fixed_bytes_deletion_and_symlink_do_not_pass(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            path = root / "source"
            path.write_bytes(b"original")
            expected = target.pin(path)["git_blob"]
            target.fixed_files(root, {"source": expected})
            path.write_bytes(b"replaced")
            with self.assertRaises(ValueError):
                target.fixed_files(root, {"source": expected})
            path.unlink()
            with self.assertRaises(ValueError):
                target.fixed_files(root, {"source": expected})
            (root / "other").write_bytes(b"original")
            path.symlink_to(root / "other")
            with self.assertRaises(ValueError):
                target.fixed_files(root, {"source": expected})

    def test_real_archived_27_and_original_failure_remain_bound(self):
        result = target.archived_inputs(Path(target.__file__).resolve().parents[1])
        self.assertEqual(result["rust_tests_in_original_commands"], 27)
        self.assertEqual(result["original_workflow_status"], "failure")
        self.assertEqual(result["rust_tests_rerun"], 0)
        self.assertFalse(result["fix_fmt_started_in_original_job"])

    def test_changed_original_log_fails_before_posthoc_import(self):
        original = Path(target.__file__).resolve().parents[1]
        manifest_path = Path(target.PREFIX) / "singular_count_fix/SOURCE_MANIFEST.json"
        manifest = json.loads((original / manifest_path).read_text())
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            names = {row["path"] for row in manifest["files"]} | set(target.CONTROL_PINS)
            for name in names:
                path = root / name
                path.parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(original / name, path)
            log = next(row["path"] for row in manifest["files"] if row["path"].endswith(".log") and "06-native-model-only" in row["path"])
            with (root / log).open("ab") as stream:
                stream.write(b"changed")
            with patch.object(target.importlib, "import_module") as imported, self.assertRaises(ValueError):
                target.archived_inputs(root)
            imported.assert_not_called()

    def run_fixture(self, fix_status):
        with tempfile.TemporaryDirectory() as directory:
            base = Path(directory)
            control, output, source = (base / name for name in ("control", "evidence", "production"))
            for path in (control, output, source / "codex-rs"):
                path.mkdir(parents=True, exist_ok=True)
            original_tools = control / target.PREFIX / "terminal/original/TOOLS.json"
            original_tools.parent.mkdir(parents=True)
            versions = {"rustc": "rustc 1.96.0", "cargo": "cargo 1.96.0", "just": "just 1.51.0", "uv": "uv 0.11.3"}
            original_tools.write_text(json.dumps(versions))
            controller = {"commit": "a" * 40, "tree": "c" * 40, "parents": [target.CONTROL_PARENT], "dirty": False}
            state = {"source": production(), "control_source": controller, "locks": {"lock": "original"}, "started_monotonic": 0}
            (output / "SOURCE.json").write_text(json.dumps(state))
            dispatched = []
            def command_output(command, **kwargs):
                if command[0] == "git":
                    return delta()
                return versions[command[0]]
            def postprocess(_output, name, command, _state):
                dispatched.append((name, command))
                return {"status": fix_status if name == "01-fix" else "passed"}
            old = Path.cwd()
            try:
                with patch.object(target, "paths", return_value=(control, output, source)), \
                     patch.object(target.execution, "identity", side_effect=[controller, production()]), \
                     patch.object(target.execution, "git", return_value=target.FORMAT_BASE), \
                     patch.object(target, "fixed_files"), \
                     patch.object(target, "archived_inputs", return_value={"unchanged_locks": state["locks"]}), \
                     patch.object(target.subprocess, "check_output", side_effect=command_output), \
                     patch.object(target.full, "postprocess", side_effect=postprocess):
                    code = target.run(output, source, environment())
                return code, dispatched, (output / "RUN_COMPLETE.json").exists()
            finally:
                os.chdir(old)

    def test_fix_failure_blocks_format_and_complete_marker(self):
        code, dispatched, complete = self.run_fixture("failed")
        self.assertEqual(code, 1)
        self.assertEqual(dispatched, [("01-fix", target.FIX)])
        self.assertFalse(complete)

    def test_only_successful_fix_then_format_are_dispatched_without_tests(self):
        code, dispatched, complete = self.run_fixture("passed")
        self.assertEqual(code, 0)
        self.assertEqual(dispatched, [("01-fix", target.FIX), ("02-fmt", target.FMT)])
        self.assertTrue(complete)
        self.assertTrue(all(command[:2] in (["just", "fix"], ["just", "fmt"]) for _, command in dispatched))

    def test_missing_source_record_cannot_be_collected_as_success(self):
        with tempfile.TemporaryDirectory() as directory:
            base = Path(directory)
            control, output, source = (base / name for name in ("control", "evidence", "production"))
            for path in (control, source):
                path.mkdir()
            with patch.object(target, "paths", return_value=(control, output, source)):
                self.assertEqual(target.collect(output, source), 1)
            self.assertEqual(json.loads((output / "SUMMARY.json").read_text())["status"], "not_started")


if __name__ == "__main__":
    unittest.main()
