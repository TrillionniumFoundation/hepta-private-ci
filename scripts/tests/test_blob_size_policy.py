"""Exercise the actual Git blob policy, including pinned historical assets."""

import hashlib
import json
import importlib.util
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

CHECKER = Path(__file__).resolve().parents[1] / "check_blob_size.py"
LIMIT = 512000


class BlobSizePolicyTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.repo = self.root / "repo"
        self.repo.mkdir()
        self.git("init", "-q")
        self.git("config", "user.name", "Blob policy fixture")
        self.git("config", "user.email", "blob-policy@example.invalid")
        (self.repo / "baseline.txt").write_text("fixture\n")
        self.git("add", ".")
        self.git("commit", "-qm", "baseline")
        self.base = self.git("rev-parse", "HEAD").strip()
        self.allowlist = self.root / "allowlist.txt"
        self.allowlist.write_text("")

    def git(self, *args):
        return subprocess.check_output(
            ["git", *args], cwd=self.repo, text=True, stderr=subprocess.PIPE
        )

    def commit_asset(self, content, path="evidence.gz"):
        (self.repo / path).write_bytes(content)
        self.git("add", "--", path)
        self.git("commit", "-qm", "asset")
        return self.git("rev-parse", "HEAD").strip()

    def check(self, head):
        return subprocess.run(
            [
                sys.executable,
                "-B",
                str(CHECKER),
                "--base",
                self.base,
                "--head",
                head,
                "--max-bytes",
                str(LIMIT),
                "--allowlist",
                str(self.allowlist),
            ],
            cwd=self.repo,
            text=True,
            capture_output=True,
            check=False,
        )

    def pin(self, content, path="evidence.gz"):
        digest = hashlib.sha256(content).hexdigest()
        return f"sha256:{digest} {path}\n"

    def test_original_limit_accepts_boundary_and_refuses_one_extra_byte(self):
        head = self.commit_asset(b"x" * LIMIT)
        self.assertEqual(self.check(head).returncode, 0)
        head = self.commit_asset(b"x" * (LIMIT + 1))
        self.assertEqual(self.check(head).returncode, 1)

    def test_exact_binary_pin_preserves_asset_without_allowing_changed_bytes(self):
        original = b"\0" + b"a" * LIMIT
        head = self.commit_asset(original)
        self.allowlist.write_text(self.pin(original))
        self.assertEqual(self.check(head).returncode, 0)
        changed = b"\0" + b"b" + b"a" * (LIMIT - 1)
        head = self.commit_asset(changed)
        self.assertEqual(self.check(head).returncode, 1)
        # Hashing the current worktree instead of the requested revision would
        # incorrectly allow this changed commit after the original is restored.
        (self.repo / "evidence.gz").write_bytes(original)
        self.assertEqual(self.check(head).returncode, 1)

    def test_same_bytes_at_an_unlisted_path_are_refused(self):
        original = b"\0" + b"x" * LIMIT
        head = self.commit_asset(original, "other.gz")
        self.allowlist.write_text(self.pin(original))
        self.assertEqual(self.check(head).returncode, 1)

    def test_pin_uses_requested_head_even_if_worktree_has_different_bytes(self):
        original = b"\0" + b"x" * LIMIT
        head = self.commit_asset(original)
        self.allowlist.write_text(self.pin(original))
        (self.repo / "evidence.gz").write_bytes(b"changed worktree")
        self.assertEqual(self.check(head).returncode, 0)

    def test_legacy_exact_asset_entry_remains_supported_without_a_prefix_match(self):
        original = b"\0" + b"x" * LIMIT
        head = self.commit_asset(original)
        self.allowlist.write_text("# existing asset\nevidence.gz\n")
        self.assertEqual(self.check(head).returncode, 0)
        head = self.commit_asset(original, "evidence.gz.copy")
        self.assertEqual(self.check(head).returncode, 1)

    def test_malformed_or_conflicting_pins_fail_closed(self):
        original = b"\0" + b"x" * LIMIT
        head = self.commit_asset(original)
        for policy in (
            "sha256:short evidence.gz\n",
            "sha256:" + "f" * 64 + "\n",
            self.pin(original) + "evidence.gz\n",
            "evidence.gz\n" + self.pin(original),
        ):
            with self.subTest(policy=policy):
                self.allowlist.write_text(policy)
                self.assertNotEqual(self.check(head).returncode, 0)

    def test_pin_preserves_exact_paths_with_spaces(self):
        original = b"\0" + b"x" * LIMIT
        head = self.commit_asset(original, "historical evidence.gz")
        self.allowlist.write_text(self.pin(original, "historical evidence.gz"))
        self.assertEqual(self.check(head).returncode, 0)

    def test_sampled_summary_preserves_full_cli_output_and_rejection(self):
        content = b"x" * (LIMIT + 1)
        for index in range(25):
            (self.repo / f"oversized-{index:02d}.bin").write_bytes(content)
        self.git("add", ".")
        self.git("commit", "-qm", "many oversized assets")
        head = self.git("rev-parse", "HEAD").strip()
        summary = self.root / "summary.md"
        with mock.patch.dict(os.environ, {"GITHUB_STEP_SUMMARY": str(summary)}):
            result = self.check(head)
        self.assertEqual(result.returncode, 1)
        self.assertIn("oversized-00.bin", result.stdout)
        self.assertIn("oversized-24.bin", result.stdout)
        self.assertIn("Checked 25 changed file(s)", result.stdout)
        rendered = summary.read_text()
        self.assertIn("Violations: `25`", rendered)
        self.assertIn("Showing 20 of 25 violations.", rendered)
        self.assertNotIn("oversized-24.bin", rendered)
        self.assertLess(len(rendered.encode("utf-8")), 32768)

    def test_bulk_inventory_matches_original_git_queries_for_real_changes(self):
        # Include duplicate objects, literal path separators, mode-only changes,
        # binary modifications, and a rename treated as delete plus addition.
        (self.repo / "baseline.txt").write_bytes(b"\0changed")
        names = ["space asset.txt", "tab\tasset.txt", "line\nasset.txt", "測試.txt"]
        for name in names:
            (self.repo / name).write_bytes(b"same text\n")
        self.git("add", ".")
        self.git("commit", "-qm", "mixed source changes")
        self.git("mv", "space asset.txt", "renamed asset.txt")
        self.git("update-index", "--chmod=+x", "tab\tasset.txt")
        self.git("commit", "-qm", "rename and mode change")
        head = self.git("rev-parse", "HEAD").strip()

        spec = importlib.util.spec_from_file_location(
            "blob_policy_bulk_fixture", CHECKER
        )
        checker = importlib.util.module_from_spec(spec)
        sys.modules[spec.name] = checker
        self.addCleanup(sys.modules.pop, spec.name)
        spec.loader.exec_module(checker)
        previous = Path.cwd()
        try:
            os.chdir(self.repo)
            expected = [
                checker.ChangedBlob(
                    path=path,
                    size_bytes=checker.blob_size(head, path),
                    is_allowlisted=False,
                    is_binary=checker.is_binary_change(self.base, head, path),
                )
                for path in checker.get_changed_paths(self.base, head)
            ]
            self.assertEqual(
                checker.collect_changed_blobs(self.base, head, {}), expected
            )
            self.assertEqual(checker.collect_changed_blobs(head, head, {}), [])
        finally:
            os.chdir(previous)

    def test_full_report_retains_all_rows_when_summary_is_sampled(self):
        for index in range(25):
            (self.repo / f"oversized-{index:02d}.bin").write_bytes(b"x" * (LIMIT + 1))
        self.git("add", ".")
        self.git("commit", "-qm", "full report source-bound assets")
        head = self.git("rev-parse", "HEAD").strip()
        report = self.root / "complete-report.json"
        summary = self.root / "summary.md"
        with mock.patch.dict(os.environ, {"GITHUB_STEP_SUMMARY": str(summary)}):
            result = subprocess.run(
                [
                    sys.executable,
                    "-B",
                    str(CHECKER),
                    "--base",
                    self.base,
                    "--head",
                    head,
                    "--max-bytes",
                    str(LIMIT),
                    "--allowlist",
                    str(self.allowlist),
                    "--report",
                    str(report),
                ],
                cwd=self.repo,
                text=True,
                capture_output=True,
                check=False,
            )
        self.assertEqual(result.returncode, 1, result.stderr)
        receipt = json.loads(report.read_text())
        self.assertEqual(receipt["base"], self.base)
        self.assertEqual(receipt["head"], head)
        self.assertEqual(receipt["max_bytes"], LIMIT)
        self.assertEqual(receipt["changed_file_count"], 25)
        self.assertEqual(receipt["violation_count"], 25)
        self.assertEqual(
            {row["path"] for row in receipt["blobs"]},
            {f"oversized-{index:02d}.bin" for index in range(25)},
        )
        self.assertEqual(receipt["violations"], receipt["blobs"])
        self.assertIn("oversized-24.bin", result.stdout)
        self.assertNotIn("oversized-24.bin", summary.read_text())
        self.assertIn("Showing 20 of 25 violations.", summary.read_text())

    def test_oversized_pinned_asset_remains_visible_in_bounded_summary(self):
        original = b"\0" + b"x" * LIMIT
        head = self.commit_asset(original)
        self.allowlist.write_text(self.pin(original))
        summary = self.root / "summary.md"
        with mock.patch.dict(os.environ, {"GITHUB_STEP_SUMMARY": str(summary)}):
            result = self.check(head)
        self.assertEqual(result.returncode, 0, result.stderr)
        rendered = summary.read_text()
        self.assertIn("evidence.gz", rendered)
        self.assertIn("allowlisted", rendered)
        self.assertIn("Showing 1 of 1 oversized allowlisted files.", rendered)
        self.assertLess(len(rendered.encode("utf-8")), 32768)


class BlobSizeSummaryTests(unittest.TestCase):
    def setUp(self):
        spec = importlib.util.spec_from_file_location(
            "blob_policy_summary_fixture", CHECKER
        )
        self.checker = importlib.util.module_from_spec(spec)
        sys.modules[spec.name] = self.checker
        self.addCleanup(sys.modules.pop, spec.name)
        spec.loader.exec_module(self.checker)
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.summary = Path(self.temp.name) / "summary.md"

    def test_large_multibyte_inventory_keeps_all_totals_and_bounds_summary(self):
        blobs = [
            self.checker.ChangedBlob(
                path=f"{index}/" + "測試資料" * 100 + "\n|`asset",
                size_bytes=LIMIT + 1,
                is_allowlisted=False,
                is_binary=True,
            )
            for index in range(22000)
        ]
        with mock.patch.dict(os.environ, {"GITHUB_STEP_SUMMARY": str(self.summary)}):
            self.checker.write_step_summary(LIMIT, blobs, blobs)
        rendered = self.summary.read_text()
        self.assertIn("Changed files checked: `22000`", rendered)
        self.assertIn("Violations: `22000`", rendered)
        self.assertIn("Showing 20 of 22000 violations.", rendered)
        self.assertEqual(len(blobs), 22000)
        self.assertLess(len(rendered.encode("utf-8")), 32768)

    def test_successful_large_inventory_has_totals_without_per_file_table(self):
        blobs = [
            self.checker.ChangedBlob(
                path=f"small-{index}.txt",
                size_bytes=1,
                is_allowlisted=False,
                is_binary=False,
            )
            for index in range(22000)
        ]
        with mock.patch.dict(os.environ, {"GITHUB_STEP_SUMMARY": str(self.summary)}):
            self.checker.write_step_summary(LIMIT, blobs, [])
        rendered = self.summary.read_text()
        self.assertIn("Changed files checked: `22000`", rendered)
        self.assertIn("Violations: `0`", rendered)
        self.assertIn("No violations were detected.", rendered)
        self.assertNotIn("| Path |", rendered)
        self.assertLess(len(rendered.encode("utf-8")), 1024)


if __name__ == "__main__":
    unittest.main()
