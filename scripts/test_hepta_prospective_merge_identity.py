"""Exercise the prospective-merge workflow with real Git and a read-only fake API."""

from __future__ import annotations

import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import textwrap
import unittest

ROOT = Path(__file__).resolve().parents[1]
WORKFLOW = ROOT / ".github/workflows/hepta-architecture-convergence.yml"
CAPTURE = "Verify GitHub prospective merge ref matches this exact candidate"
TREE_CHECK = "Verify captured prospective merge tree"


def step_shell(name: str) -> str:
    marker = "      - name: " + name + "\n"
    block = WORKFLOW.read_text().split(marker, 1)[1].split("      - name:", 1)[0]
    return textwrap.dedent(block.split("        run: |\n", 1)[1])


class ProspectiveMergeIdentityTests(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        self.root = Path(self.directory.name)
        self.repo = self.root / "repo"
        self.repo.mkdir()
        self.env = dict(
            os.environ,
            GIT_CONFIG_GLOBAL=os.devnull,
            GIT_CONFIG_NOSYSTEM="1",
            GIT_AUTHOR_NAME="Fixture",
            GIT_AUTHOR_EMAIL="fixture@example.invalid",
            GIT_COMMITTER_NAME="Fixture",
            GIT_COMMITTER_EMAIL="fixture@example.invalid",
        )
        self.git("init", "-b", "main", ".")
        (self.repo / "base.txt").write_text("base\n")
        self.git("add", "base.txt")
        self.git("commit", "-m", "base")
        self.base = self.git("rev-parse", "HEAD")
        self.git("checkout", "-b", "source")
        (self.repo / "source.txt").write_text("source\n")
        self.git("add", "source.txt")
        self.git("commit", "-m", "source")
        self.source = self.git("rev-parse", "HEAD")
        self.tree = self.git("merge-tree", "--write-tree", self.base, self.source)
        self.merge = self.git(
            "commit-tree",
            self.tree,
            "-p",
            self.base,
            "-p",
            self.source,
            input_text="prospective fixture\n",
        )
        self.payload = {
            "ref": {"object": {"sha": self.merge}},
            "commit": {
                "parents": [{"sha": self.base}, {"sha": self.source}],
                "tree": {"sha": self.tree},
            },
        }
        self.api_input = self.root / "api.json"
        self.api_trace = self.root / "api-trace.jsonl"
        self.bin = self.root / "bin"
        self.bin.mkdir()
        gh = self.bin / "gh"
        gh.write_text(
            f"#!{sys.executable}\n"
            + textwrap.dedent(
                """
                import json
                import os
                from pathlib import Path
                import sys
                assert sys.argv[1] == "api" and len(sys.argv) == 3
                path = sys.argv[2]
                payload = json.loads(Path(os.environ["FIXTURE_API_INPUT"]).read_text())
                with Path(os.environ["FIXTURE_API_TRACE"]).open("a") as stream:
                    stream.write(json.dumps(sys.argv[1:]) + "\\n")
                if path == "repos/fixture/repo/git/ref/pull/17/merge":
                    value = payload["ref"]
                else:
                    assert path == "repos/fixture/repo/git/commits/" + payload["ref"]["object"]["sha"]
                    value = payload["commit"]
                print(json.dumps(value))
                """
            )
        )
        gh.chmod(0o700)
        self.github_env = self.root / "github-env"
        self.github_env.write_text("")
        self.env.update(
            BASE_SHA=self.base,
            SOURCE_SHA=self.source,
            REPO="fixture/repo",
            PR_NUMBER="17",
            GH_TOKEN="fixture-not-a-secret",
            RUNNER_TEMP=str(self.root),
            GITHUB_ENV=str(self.github_env),
            FIXTURE_API_INPUT=str(self.api_input),
            FIXTURE_API_TRACE=str(self.api_trace),
            PATH=str(self.bin) + os.pathsep + os.environ["PATH"],
        )

    def git(self, *args: str, input_text: str | None = None) -> str:
        result = subprocess.run(
            ["git", *args],
            cwd=self.repo,
            env=self.env,
            input=input_text,
            capture_output=True,
            text=True,
            timeout=10,
            check=False,
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        return result.stdout.strip()

    def run_step(self, name: str) -> subprocess.CompletedProcess[str]:
        self.api_input.write_text(json.dumps(self.payload))
        return subprocess.run(
            ["bash", "-c", step_shell(name)],
            cwd=self.repo,
            env=self.env,
            capture_output=True,
            text=True,
            timeout=10,
            check=False,
        )

    def capture(self) -> subprocess.CompletedProcess[str]:
        self.github_env.write_text("")
        result = self.run_step(CAPTURE)
        if result.returncode == 0:
            self.env.update(
                line.split("=", 1) for line in self.github_env.read_text().splitlines()
            )
        return result

    def identity_log(self) -> str:
        return (
            self.root / "hepta-command-records/prospective-merge-identity.txt"
        ).read_text()

    def test_exact_parents_and_canonical_tree_are_required(self):
        capture = self.capture()
        self.assertEqual(capture.returncode, 0, capture.stderr)
        result = self.run_step(TREE_CHECK)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(self.env["GITHUB_PROSPECTIVE_MERGE_SHA"], self.merge)
        self.assertEqual(self.env["GITHUB_PROSPECTIVE_MERGE_TREE"], self.tree)
        self.assertIn("exact_merge_identity_match=true", self.identity_log())

    def test_wrong_base_is_rejected_with_retained_identity(self):
        self.payload["commit"]["parents"][0]["sha"] = self.source
        result = self.capture()
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("Architecture base SHA drift", result.stdout)
        self.assertIn("actual_base_sha=" + self.source, self.identity_log())
        self.assertEqual(self.github_env.read_text(), "")

    def test_wrong_source_is_rejected_with_retained_identity(self):
        self.payload["commit"]["parents"][1]["sha"] = self.base
        result = self.capture()
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("Architecture source SHA drift", result.stdout)
        self.assertIn("actual_source_sha=" + self.base, self.identity_log())
        self.assertEqual(self.github_env.read_text(), "")

    def test_exactly_two_parents_are_required(self):
        for count in (0, 1, 3):
            with self.subTest(count=count):
                self.payload["commit"]["parents"] = [{"sha": self.base}] * count
                result = self.capture()
                self.assertNotEqual(result.returncode, 0)
                self.assertIn("Architecture merge-ref parent mismatch", result.stdout)
                self.assertIn("actual_parent_count=" + str(count), self.identity_log())
                self.assertEqual(self.github_env.read_text(), "")

    def test_matching_parents_do_not_authorize_an_incorrect_tree(self):
        self.payload["commit"]["tree"]["sha"] = self.git(
            "rev-parse", self.base + "^{tree}"
        )
        capture = self.capture()
        self.assertEqual(capture.returncode, 0, capture.stderr)
        result = self.run_step(TREE_CHECK)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("Architecture merge tree mismatch", result.stdout)
        self.assertNotIn("exact_merge_identity_match=true", self.identity_log())

    def test_base_moving_during_history_does_not_rebind_captured_candidate(self):
        capture = self.capture()
        self.assertEqual(capture.returncode, 0, capture.stderr)
        self.git("checkout", "main")
        (self.repo / "later-main.txt").write_text("concurrent main change\n")
        self.git("add", "later-main.txt")
        self.git("commit", "-m", "later main")
        later_base = self.git("rev-parse", "HEAD")
        later_tree = self.git("merge-tree", "--write-tree", later_base, self.source)
        self.assertNotEqual(later_tree, self.tree)
        self.git("checkout", "source")
        self.payload["commit"]["parents"][0]["sha"] = later_base
        self.payload["commit"]["tree"]["sha"] = later_tree

        result = self.run_step(TREE_CHECK)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(self.env["BASE_SHA"], self.base)
        self.assertEqual(self.env["SOURCE_SHA"], self.source)
        self.assertEqual(self.env["GITHUB_PROSPECTIVE_MERGE_TREE"], self.tree)
        self.assertIn("expected_tree=" + self.tree, self.identity_log())
        self.assertEqual(len(self.api_trace.read_text().splitlines()), 2)

    def test_history_fetch_is_between_capture_and_tree_validation(self):
        workflow = WORKFLOW.read_text()
        capture = workflow.index("      - name: " + CAPTURE)
        history = workflow.index("      - name: Fetch exact qualification history")
        tree_check = workflow.index("      - name: " + TREE_CHECK)
        construct = workflow.index(
            "      - name: Construct the canonical prospective merge"
        )
        self.assertLess(capture, history)
        self.assertLess(history, tree_check)
        self.assertLess(tree_check, construct)
        self.assertNotIn("continue-on-error", workflow)
        self.assertIn('test "$RESULT" = success', workflow)


if __name__ == "__main__":
    unittest.main()
