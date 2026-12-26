import hashlib
import json
import os
import subprocess
import tempfile
import unittest
from pathlib import Path


CHECKER = Path(__file__).with_name("check_artifact_budget.py").resolve()
BLOB_CHECKER = Path(__file__).with_name("check_blob_size.py").resolve()


class ArtifactBudgetTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.repo = Path(self.temporary.name)
        self.env = os.environ.copy()
        for key in (
            "GIT_DIR",
            "GIT_WORK_TREE",
            "GIT_INDEX_FILE",
            "GITHUB_STEP_SUMMARY",
        ):
            self.env.pop(key, None)
        self.git("init", "-q")
        for key, value in {
            "user.name": "Artifact budget test",
            "user.email": "artifact-budget@example.invalid",
            "commit.gpgsign": "false",
            "core.autocrlf": "false",
            "core.hooksPath": str(self.repo / "empty-hooks"),
        }.items():
            self.git("config", key, value)
        self.write("README.md", b"fixture\n")
        self.base = self.commit()
        self.exceptions = self.repo / "exceptions.json"
        self.exceptions.write_text("[]\n", encoding="utf-8")

    def git(self, *args):
        return subprocess.run(
            ["git", *args],
            cwd=self.repo,
            env=self.env,
            capture_output=True,
            check=True,
            text=True,
        ).stdout.strip()

    def write(self, path, content):
        target = self.repo / path
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(content)

    def commit(self):
        self.git("add", "--all")
        self.git("commit", "-qm", "fixture revision")
        return self.git("rev-parse", "HEAD")

    def exempt(self, path, data):
        self.exceptions.write_text(
            json.dumps(
                [
                    {
                        "path": path,
                        "bytes": len(data),
                        "sha256": hashlib.sha256(data).hexdigest(),
                        "reason": "Required test artifact",
                    }
                ]
            ),
            encoding="utf-8",
        )

    def check(self, head, *, base=None, limit=10, env=None, cwd=None):
        result = subprocess.run(
            [
                os.sys.executable,
                "-B",
                str(CHECKER),
                "--base",
                base or self.base,
                "--head",
                head,
                "--max-bytes",
                str(limit),
                "--exceptions",
                str(self.exceptions),
            ],
            cwd=cwd or self.repo,
            env=env or self.env,
            capture_output=True,
            text=True,
        )
        report = json.loads(result.stdout) if result.stdout else None
        return result, report

    def test_split_archive_is_blocked_when_each_blob_passes(self):
        self.write("evidence/run.tar.xz.part000", b"first!")
        self.write("evidence/run.tar.xz.part001", b"second")
        head = self.commit()
        allowlist = self.repo / "allowlist.txt"
        allowlist.write_text("", encoding="utf-8")
        individual = subprocess.run(
            [
                os.sys.executable,
                "-B",
                str(BLOB_CHECKER),
                "--base",
                self.base,
                "--head",
                head,
                "--max-bytes",
                "10",
                "--allowlist",
                str(allowlist),
            ],
            cwd=self.repo,
            env=self.env,
            capture_output=True,
            text=True,
        )
        self.assertEqual(individual.returncode, 0, individual.stderr)
        result, report = self.check(head)
        self.assertEqual(result.returncode, 1, result.stderr)
        self.assertEqual(report["charged_bytes"], 12)
        self.assertEqual(report["new_artifact_paths"], 2)

    def test_inherited_large_archive_does_not_block_source_changes(self):
        self.write("evidence/old.zip", b"old archive" * 3)
        base = self.commit()
        self.write("src/new.rs", b"source is outside the archive budget" * 5)
        self.write("evidence/tiny.gz", b"tiny")
        result, report = self.check(self.commit(), base=base)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(report["charged_bytes"], 4)

    def test_moving_existing_archive_content_does_not_charge_it_again(self):
        self.write("old/run.part001", b"original archive" * 3)
        base = self.commit()
        (self.repo / "new").mkdir()
        self.git("mv", "old/run.part001", "new/run.part001")
        result, report = self.check(self.commit(), base=base)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(report["new_artifact_objects"], 0)

    def test_same_new_blob_is_counted_once_across_paths(self):
        self.write("one/0000.part", b"six123")
        self.write("two/0000.part", b"six123")
        result, report = self.check(self.commit())
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(report["new_artifact_objects"], 1)
        self.assertEqual(report["new_artifact_paths"], 2)
        self.assertEqual(report["charged_bytes"], 6)

    def test_deleted_archive_does_not_offset_different_new_content(self):
        self.write("old.zip", b"old" * 30)
        base = self.commit()
        self.git("rm", "old.zip")
        self.write("replacement.zip", b"replacement")
        result, report = self.check(self.commit(), base=base)
        self.assertEqual(result.returncode, 1, result.stderr)
        self.assertEqual(report["charged_bytes"], 11)

    def test_exact_byte_exception_allows_a_deliberate_large_fixture(self):
        data = b"large fixture bytes"
        path = "tests/fixtures/input.zip"
        self.write(path, data)
        self.exceptions.write_text(
            json.dumps(
                [
                    {
                        "path": path,
                        "bytes": len(data),
                        "sha256": hashlib.sha256(data).hexdigest(),
                        "reason": "Required original parser fixture",
                    }
                ]
            ),
            encoding="utf-8",
        )
        result, report = self.check(self.commit())
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(report["exception_bytes"], len(data))
        self.assertEqual(report["charged_bytes"], 0)
        self.write(path, b"changed fixture now")
        result, _ = self.check(self.commit())
        self.assertEqual(result.returncode, 2)
        self.assertIn("does not match its bytes", result.stderr)

    def test_boundary_is_inclusive_and_paths_are_nul_delimited(self):
        name = "odd name.part000" if os.name == "nt" else "odd\nname.part000"
        self.write(name, b"0123456789")
        result, report = self.check(self.commit())
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(report["charged_bytes"], 10)
        self.assertEqual(report["artifacts"][0]["paths"], [name])

    def test_uncommitted_exception_policy_cannot_approve_candidate(self):
        path, data = "candidate.zip", b"large candidate!"
        self.write(path, data)
        head = self.commit()
        self.exempt(path, data)
        result, report = self.check(head)
        self.assertEqual(result.returncode, 1, result.stderr)
        self.assertEqual(report["charged_bytes"], len(data))

    def test_candidate_exception_policy_ignores_later_worktree_edits(self):
        path, data = "candidate.zip", b"large candidate!"
        self.write(path, data)
        self.exempt(path, data)
        head = self.commit()
        self.exceptions.write_text("not valid JSON", encoding="utf-8")
        result, report = self.check(head)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(report["charged_bytes"], 0)

    def test_explicit_external_exception_policy_still_applies(self):
        path, data = "candidate.zip", b"large candidate!"
        self.write(path, data)
        head = self.commit()
        with tempfile.TemporaryDirectory() as directory:
            self.exceptions = Path(directory) / "external-policy.json"
            self.exempt(path, data)
            result, report = self.check(head)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(report["charged_bytes"], 0)

    def test_subdirectory_invocation_checks_archives_outside_that_directory(self):
        self.write("source/check.txt", b"source fixture")
        self.write("evidence/run.zip", b"large candidate!")
        head = self.commit()
        result, report = self.check(head, cwd=self.repo / "source")
        self.assertEqual(result.returncode, 1, result.stderr)
        self.assertEqual(report["charged_bytes"], 16)

    def test_split_family_cannot_accumulate_over_budget_across_changes(self):
        for index, (first, second) in enumerate(
            [
                ("run.tar.xz.part000", "run.tar.xz.part001"),
                ("transport/0000.part", "transport/0001.part"),
                (
                    "source-before.json.gz.part-000.gz",
                    "source-before.json.gz.part-001.gz",
                ),
                ("compressed/0000.part.gz", "compressed/0001.part.gz"),
                ("raw/run.part-000", "raw/run.part-001"),
                ("numeric/run.000.xz", "numeric/run.001.xz"),
            ]
        ):
            with self.subTest(first=first):
                self.write(first, f"a{index:05}".encode())
                base = self.commit()
                self.write(second, f"b{index:05}".encode())
                result, report = self.check(self.commit(), base=base)
                self.assertEqual(result.returncode, 1, result.stderr)
                self.assertEqual(report["charged_bytes"], 6)
                self.assertEqual(len(report["family_violations"]), 1)
                self.assertEqual(report["family_violations"][0]["head_bytes"], 12)

    def test_inherited_exception_has_the_same_allowance_as_one_change(self):
        path, data = "run.tar.part000", b"first!"
        self.write(path, data)
        self.exempt(path, data)
        base = self.commit()
        self.write("run.tar.part001", b"second")
        head = self.commit()
        together, together_report = self.check(head)
        incremental, report = self.check(head, base=base)
        self.assertEqual(together.returncode, 0, together.stderr)
        self.assertEqual(incremental.returncode, 0, incremental.stderr)
        self.assertEqual(report["charged_bytes"], 6)
        self.assertEqual(report["families"][0]["exception_bytes"], 6)
        self.assertEqual(
            report["families"][0]["budget_bytes"],
            together_report["families"][0]["budget_bytes"],
        )

    def test_inherited_exception_does_not_expand_allowance_on_each_change(self):
        path, data = "run.tar.part000", b"first!"
        self.write(path, data)
        self.exempt(path, data)
        self.write("run.tar.part001", b"second")
        base = self.commit()
        initial, _ = self.check(base)
        self.assertEqual(initial.returncode, 0, initial.stderr)
        self.write("run.tar.part002", b"third!")
        result, report = self.check(self.commit(), base=base)
        self.assertEqual(result.returncode, 1, result.stderr)
        self.assertEqual(report["charged_bytes"], 6)
        self.assertEqual(len(report["family_violations"]), 1)
        self.assertEqual(report["family_violations"][0]["head_bytes"], 18)
        self.assertEqual(report["family_violations"][0]["budget_bytes"], 16)

    def test_inherited_exception_must_still_match_its_bytes(self):
        path, data = "run.tar.part000", b"first!"
        self.write(path, data)
        self.exempt(path, data)
        base = self.commit()
        self.exempt(path, b"other!")
        self.write("run.tar.part001", b"second")
        result, report = self.check(self.commit(), base=base)
        self.assertEqual(result.returncode, 2, result.stderr)
        self.assertIsNone(report)
        self.assertIn("does not match its bytes", result.stderr)

    def test_replaced_exception_keeps_its_base_allowance(self):
        path = "run.tar.part000"
        self.write(path, b"first!")
        self.exempt(path, b"first!")
        self.write("run.tar.part001", b"second")
        base = self.commit()
        self.write(path, b"next!!")
        self.exempt(path, b"next!!")
        self.write("run.tar.part002", b"third!")
        result, report = self.check(self.commit(), base=base)
        self.assertEqual(result.returncode, 1, result.stderr)
        self.assertEqual(report["charged_bytes"], 6)
        self.assertEqual(report["family_violations"][0]["budget_bytes"], 16)

    def test_renamed_exception_keeps_its_base_allowance(self):
        path = "run.tar.part000"
        self.write(path, b"first!")
        self.exempt(path, b"first!")
        self.write("run.tar.part001", b"second")
        base = self.commit()
        renamed = "run.tar.part003"
        self.git("mv", path, renamed)
        self.exempt(renamed, b"first!")
        self.write("run.tar.part002", b"third!")
        result, report = self.check(self.commit(), base=base)
        self.assertEqual(result.returncode, 1, result.stderr)
        self.assertEqual(report["charged_bytes"], 6)
        self.assertEqual(report["family_violations"][0]["budget_bytes"], 16)

    def test_invalid_base_fails_instead_of_treating_it_as_an_empty_tree(self):
        result, report = self.check(self.base, base="missing-revision")
        self.assertEqual(result.returncode, 2)
        self.assertIsNone(report)

    def test_summary_appends_to_existing_blob_policy_result(self):
        summary = self.repo / "summary.md"
        summary.write_text("Original blob policy summary\n", encoding="utf-8")
        env = {**self.env, "GITHUB_STEP_SUMMARY": str(summary)}
        result, _ = self.check(self.base, env=env)
        self.assertEqual(result.returncode, 0, result.stderr)
        text = summary.read_text(encoding="utf-8")
        self.assertTrue(text.startswith("Original blob policy summary\n"))
        self.assertIn("Aggregate archive and chunk budget", text)


if __name__ == "__main__":
    unittest.main()
