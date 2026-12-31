"""Exercise the blob gate against real divergent Git histories."""

from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from scripts import hepta_blob_range as ranges


POLICY = Path(__file__).resolve().parents[1] / "check_blob_size.py"


class BlobRangeTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.root = Path(self.temporary.name)
        self.repo = self.root / "repository"
        self.repo.mkdir()
        self.git("init", "--initial-branch=main")
        self.git("config", "user.name", "Blob range test")
        self.git("config", "user.email", "blob-range-test@example.invalid")
        self.git("config", "commit.gpgsign", "false")
        self.event_base = self.commit("initial.txt", "original\n")
        self.commit("research/large.json", "x" * 512001)
        self.git("checkout", "-b", "source")
        self.source = self.commit("feature.txt", "candidate\n")
        self.git("checkout", "main")
        self.base = self.commit("main-progress.txt", "base advanced again\n")
        self.git("merge", "--no-ff", "source", "-m", "prospective merge")
        self.tested = self.git("rev-parse", "HEAD")

    def git(self, *args, input=None):
        return subprocess.check_output(
            ["git", "--no-replace-objects", *args],
            cwd=self.repo,
            input=input,
            text=True,
            stderr=subprocess.PIPE,
        ).strip()

    def commit(self, path, contents):
        target = self.repo / path
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(contents)
        self.git("add", "--", path)
        self.git("commit", "-m", "add " + path)
        return self.git("rev-parse", "HEAD")

    def select(self, **changes):
        options = {
            "event": "pull_request",
            "event_base": self.event_base,
            "source": self.source,
            "tested": self.tested,
        }
        options.update(changes)
        return ranges.select_range(self.repo, **options)

    def policy(self, base, head):
        allowlist = self.root / "allowlist.txt"
        allowlist.write_text("")
        return subprocess.run(
            [
                sys.executable,
                "-I",
                "-B",
                str(POLICY),
                "--base",
                base,
                "--head",
                head,
                "--max-bytes",
                "512000",
                "--allowlist",
                str(allowlist),
            ],
            cwd=self.repo,
            capture_output=True,
            text=True,
            check=False,
        )

    def test_advanced_base_is_not_charged_to_proposed_change(self):
        before = self.policy(self.event_base, self.source)
        self.assertEqual(before.returncode, 1)
        self.assertIn("research/large.json: 512001 bytes > 512000 bytes", before.stdout)
        record = self.select()
        self.assertEqual(
            record,
            {
                "schema_version": 1,
                "event": "pull_request",
                "event_base_sha": self.event_base,
                "source_sha": self.source,
                "tested_sha": self.tested,
                "base_sha": self.base,
                "head_sha": self.tested,
                "base_refreshed": True,
                "merge_parents": [self.base, self.source],
                "merge_tree": self.git("rev-parse", "HEAD^{tree}"),
            },
        )
        result = self.policy(record["base_sha"], record["head_sha"])
        self.assertEqual((result.returncode, result.stderr), (0, ""))
        self.assertIn("Checked 1 changed file(s)", result.stdout)

    def test_new_large_source_blob_is_still_rejected(self):
        self.git("checkout", "source")
        self.source = self.commit("feature.bin", "y" * 512001)
        self.git("checkout", "--detach", self.base)
        self.git("merge", "--no-ff", self.source, "-m", "new proposal")
        self.tested = self.git("rev-parse", "HEAD")
        record = self.select()
        result = self.policy(record["base_sha"], record["head_sha"])
        self.assertEqual(result.returncode, 1)
        self.assertIn("feature.bin: 512001 bytes > 512000 bytes", result.stdout)
        self.assertNotIn("research/large.json", result.stdout)

    def test_source_modification_of_existing_large_blob_is_rejected(self):
        self.git("checkout", "source")
        self.source = self.commit("research/large.json", "z" * 512002)
        self.git("checkout", "--detach", self.base)
        self.git("merge", "--no-ff", self.source, "-m", "changed large blob")
        self.tested = self.git("rev-parse", "HEAD")
        record = self.select()
        result = self.policy(record["base_sha"], record["head_sha"])
        self.assertEqual(result.returncode, 1)
        self.assertIn("research/large.json: 512002 bytes > 512000 bytes", result.stdout)

    def test_renamed_large_blob_is_still_rejected(self):
        self.git("checkout", "source")
        self.git("mv", "research/large.json", "research/renamed.json")
        self.git("commit", "-m", "rename large blob")
        self.source = self.git("rev-parse", "HEAD")
        self.git("checkout", "--detach", self.base)
        self.git("merge", "--no-ff", self.source, "-m", "renamed proposal")
        self.tested = self.git("rev-parse", "HEAD")
        record = self.select()
        result = self.policy(record["base_sha"], record["head_sha"])
        self.assertEqual(result.returncode, 1)
        self.assertIn(
            "research/renamed.json: 512001 bytes > 512000 bytes", result.stdout
        )

    def test_unadvanced_base_remains_exact(self):
        record = self.select(event_base=self.base)
        self.assertEqual(
            (record["base_sha"], record["base_refreshed"]), (self.base, False)
        )

    def test_wrong_source_checkout_and_unknown_event_are_rejected(self):
        for changed in [
            {"source": self.base},
            {"tested": self.source},
            {"event": "workflow_dispatch"},
            {"source": "main"},
            {"source": self.source + "0"},
        ]:
            with self.subTest(changed=changed), self.assertRaises(ValueError):
                self.select(**changed)

    def test_non_fast_forward_event_base_is_rejected(self):
        with self.assertRaises(subprocess.CalledProcessError):
            self.select(event_base=self.source)

    def test_forged_merge_tree_is_rejected(self):
        forged = self.git(
            "commit-tree",
            self.git("rev-parse", self.event_base + "^{tree}"),
            "-p",
            self.base,
            "-p",
            self.source,
            input="forged tree\n",
        )
        self.git("checkout", "--detach", forged)
        with self.assertRaisesRegex(ValueError, "deterministic merge tree"):
            self.select(tested=forged)

    def test_reversed_merge_parents_are_rejected(self):
        forged = self.git(
            "commit-tree",
            self.git("rev-parse", "HEAD^{tree}"),
            "-p",
            self.source,
            "-p",
            self.base,
            input="reversed parents\n",
        )
        self.git("checkout", "--detach", forged)
        with self.assertRaisesRegex(ValueError, "source parent"):
            self.select(tested=forged)

    def test_source_already_in_base_has_empty_net_diff(self):
        tree = self.git("rev-parse", self.tested + "^{tree}")
        redundant = self.git(
            "commit-tree",
            tree,
            "-p",
            self.tested,
            "-p",
            self.source,
            input="redundant merge\n",
        )
        self.git("checkout", "--detach", redundant)
        record = self.select(tested=redundant)
        result = self.policy(record["base_sha"], record["head_sha"])
        self.assertEqual(
            (result.returncode, result.stdout), (0, "No changed files were detected.\n")
        )

    def test_shallow_history_is_rejected(self):
        (self.repo / ".git/shallow").write_text(self.event_base + "\n")
        with self.assertRaisesRegex(ValueError, "complete history"):
            self.select()

    def test_dirty_checkout_is_rejected(self):
        (self.repo / "feature.txt").write_text("dirty\n")
        with self.assertRaisesRegex(ValueError, "not clean"):
            self.select()

    def test_conflicted_merge_and_missing_objects_are_rejected(self):
        self.git("checkout", "source")
        self.source = self.commit("initial.txt", "source change\n")
        self.git("checkout", "--detach", self.base)
        base = self.commit("initial.txt", "base change\n")
        forged = self.git(
            "commit-tree",
            self.git("rev-parse", base + "^{tree}"),
            "-p",
            base,
            "-p",
            self.source,
            input="conflicted merge\n",
        )
        self.git("checkout", "--detach", forged)
        with self.assertRaises(subprocess.CalledProcessError):
            self.select(tested=forged)
        with self.assertRaises(subprocess.CalledProcessError):
            self.select(tested=forged, event_base="0" * 40)

    def test_cli_publishes_only_a_qualified_range(self):
        record = self.root / "record.json"
        output = self.root / "github-output"
        command = [
            sys.executable,
            "-I",
            "-B",
            str(Path(ranges.__file__).resolve()),
            "--event",
            "pull_request",
            "--event-base",
            self.event_base,
            "--tested",
            self.tested,
            "--record",
            str(record),
            "--github-output",
            str(output),
            "--source",
        ]
        success = subprocess.run(
            [*command, self.source],
            cwd=self.repo,
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual((success.returncode, success.stderr), (0, ""))
        self.assertEqual(output.read_text(), f"base={self.base}\nhead={self.tested}\n")
        retained = output.read_bytes()
        failure = subprocess.run(
            [*command, self.base],
            cwd=self.repo,
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertNotEqual(failure.returncode, 0)
        self.assertEqual(output.read_bytes(), retained)
        self.assertIn('"qualified": false', record.read_text())

    def test_push_preserves_original_before_to_head_range(self):
        record = self.select(event="push", source=self.tested)
        self.assertEqual(
            (record["base_sha"], record["head_sha"], record["base_refreshed"]),
            (self.event_base, self.tested, False),
        )
        self.assertEqual(
            self.policy(record["base_sha"], record["head_sha"]).returncode, 1
        )


if __name__ == "__main__":
    unittest.main()
