"""Exercise the current prospective-merge workflow with real Git and a read-only API."""

from __future__ import annotations

import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import textwrap
import unittest

ROOT = Path(__file__).resolve().parents[1]
WORKFLOW = ROOT / ".github/workflows/hepta-architecture-convergence.yml"
CAPTURE = "Verify GitHub prospective merge ref matches this exact candidate"
TREE_CHECK = "Bind tested identity"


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
        self.env = {
            key: value
            for key, value in os.environ.items()
            if not key.startswith("GIT_")
        }
        self.env.update(
            GIT_CONFIG_GLOBAL=os.devnull,
            GIT_CONFIG_NOSYSTEM="1",
            GIT_CONFIG_COUNT="0",
            GIT_AUTHOR_NAME="Fixture",
            GIT_AUTHOR_EMAIL="fixture@example.invalid",
            GIT_COMMITTER_NAME="Fixture",
            GIT_COMMITTER_EMAIL="fixture@example.invalid",
            PYTHONDONTWRITEBYTECODE="1",
        )
        self.git("init", "-b", "main", ".")
        (self.repo / "scripts").mkdir()
        for name in ("hepta_ci_merge.py", "hepta_ci_history.py"):
            shutil.copyfile(ROOT / "scripts" / name, self.repo / "scripts" / name)
        (self.repo / "base.txt").write_text("base\n")
        self.git("add", ".")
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

        def reference(name, sha):
            return {"ref": "refs/" + name, "object": {"type": "commit", "sha": sha}}

        self.payload = {
            "head": reference("pull/17/head", self.source),
            "base": reference("heads/main", self.base),
            "ref": reference("pull/17/merge", self.merge),
            "commit": {
                "sha": self.merge,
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
                if sys.argv[1:4] != ["api", "--method", "GET"] or len(sys.argv) != 5:
                    raise SystemExit(93)
                path = sys.argv[4]
                fixture = Path(os.environ["FIXTURE_API_INPUT"])
                payload = json.loads(fixture.read_text())
                with Path(os.environ["FIXTURE_API_TRACE"]).open("a") as stream:
                    stream.write(json.dumps(sys.argv[1:]) + "\\n")
                routes = {
                    "repos/fixture/repo/git/ref/pull/17/head": "head",
                    "repos/fixture/repo/git/ref/heads/main": "base",
                    "repos/fixture/repo/git/ref/pull/17/merge": "ref",
                    "repos/fixture/repo/git/commits/" + payload["ref"]["object"]["sha"]: "commit",
                }
                value = payload[routes[path]]
                if routes[path] == "commit" and "move_after_commit" in payload:
                    payload["base"] = payload.pop("move_after_commit")
                    fixture.write_text(json.dumps(payload))
                print(json.dumps(value))
                """
            )
        )
        gh.chmod(0o700)
        self.github_env = self.root / "github-env"
        self.github_output = self.root / "github-output"
        self.github_env.write_text("")
        self.github_output.write_text("")
        self.env.update(
            BASE_SHA=self.base,
            BASE_REF="main",
            SOURCE_SHA=self.source,
            EVENT_MERGE_SHA=self.merge,
            REPO="fixture/repo",
            PR_NUMBER="17",
            GH_TOKEN="",
            GITHUB_REPOSITORY="fixture/repo",
            RUNNER_TEMP=str(self.root),
            GITHUB_ENV=str(self.github_env),
            GITHUB_OUTPUT=str(self.github_output),
            FIXTURE_API_INPUT=str(self.api_input),
            FIXTURE_API_TRACE=str(self.api_trace),
            PATH=str(self.bin) + os.pathsep + os.environ["PATH"],
        )
        self.origin = self.root / "origin.git"

    def git(self, *args: str, input_text: str | None = None) -> str:
        result = subprocess.run(
            ["git", *args],
            cwd=self.repo,
            env=self.env,
            input=input_text,
            capture_output=True,
            text=True,
            timeout=15,
            check=False,
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        return result.stdout.strip()

    def run_step(self, name: str) -> subprocess.CompletedProcess[str]:
        if not self.origin.exists():
            self.git("update-ref", "refs/heads/fixture-merge", self.merge)
            self.git(
                "clone", "--bare", "--no-hardlinks", str(self.repo), str(self.origin)
            )
            self.git("remote", "add", "origin", str(self.origin))
        self.api_input.write_text(json.dumps(self.payload))
        return subprocess.run(
            ["bash", "-c", step_shell(name)],
            cwd=self.repo,
            env=self.env,
            capture_output=True,
            text=True,
            timeout=30,
            check=False,
        )

    def capture(self) -> subprocess.CompletedProcess[str]:
        self.github_env.write_text("")
        self.github_output.write_text("")
        result = self.run_step(CAPTURE)
        if result.returncode == 0:
            self.env.update(
                line.split("=", 1) for line in self.github_env.read_text().splitlines()
            )
        return result

    def identity_log(self) -> dict:
        return json.loads(
            (
                self.root / "hepta-command-records/prospective-merge-identity.json"
            ).read_text()
        )

    def assert_not_published(self):
        self.assertEqual(self.github_env.read_text(), "")
        self.assertEqual(self.github_output.read_text(), "")
        record = self.identity_log()
        self.assertFalse(record["exact_merge_identity_match"])
        self.assertFalse(record["prospective_identity_verified"])
        self.assertFalse(record["native_tests_executed"])
        self.assertFalse(record["merge_authority"])

    def bind(self, expected_tree: str) -> subprocess.CompletedProcess[str]:
        self.git("checkout", "--detach", self.merge)
        self.env.update(
            CANDIDATE=self.merge, LANE="base-merge", EXPECTED_TREE=expected_tree
        )
        return self.run_step(TREE_CHECK)

    def test_exact_parents_and_canonical_tree_are_required(self):
        capture = self.capture()
        self.assertEqual(capture.returncode, 0, capture.stdout + capture.stderr)
        record = self.identity_log()
        self.assertEqual(record["github_merge_parents"], [self.base, self.source])
        self.assertEqual(record["expected_tree"], self.tree)
        self.assertTrue(record["exact_merge_identity_match"])
        self.assertTrue(record["prospective_identity_verified"])
        self.assertEqual(
            record["live_references_before"], record["live_references_after"]
        )
        self.assertFalse(record["native_tests_executed"])
        self.assertFalse(record["merge_authority"])
        self.assertEqual(self.env["GITHUB_PROSPECTIVE_MERGE_SHA"], self.merge)
        self.assertEqual(self.env["GITHUB_PROSPECTIVE_MERGE_TREE"], self.tree)
        self.assertIn(
            "expected_tree=" + self.tree + "\n", self.github_output.read_text()
        )
        result = self.bind(self.tree)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("TESTED_SHA=" + self.merge + "\n", self.github_env.read_text())

    def test_wrong_base_is_rejected_with_retained_identity(self):
        self.payload["commit"]["parents"][0]["sha"] = self.source
        result = self.capture()
        self.assertNotEqual(result.returncode, 0)
        self.assertEqual(self.identity_log()["github_merge_parents"][0], self.source)
        self.assertEqual(self.identity_log()["phase"], "live_references")
        self.assert_not_published()

    def test_wrong_source_is_rejected_with_retained_identity(self):
        self.payload["commit"]["parents"][1]["sha"] = self.base
        result = self.capture()
        self.assertNotEqual(result.returncode, 0)
        self.assertEqual(self.identity_log()["github_merge_parents"][1], self.base)
        self.assertEqual(self.identity_log()["phase"], "live_references")
        self.assert_not_published()

    def test_exactly_two_parents_are_required(self):
        for count in (0, 1, 3):
            with self.subTest(count=count):
                self.payload["commit"]["parents"] = [{"sha": self.base}] * count
                result = self.capture()
                self.assertNotEqual(result.returncode, 0)
                record = self.identity_log()
                self.assertEqual(record["github_merge_parent_count"], count)
                self.assertEqual(record["phase"], "live_references")
                self.assert_not_published()

    def test_matching_parents_do_not_authorize_an_incorrect_tree(self):
        self.payload["commit"]["tree"]["sha"] = self.git(
            "rev-parse", self.base + "^{tree}"
        )
        result = self.capture()
        self.assertNotEqual(result.returncode, 0)
        record = self.identity_log()
        self.assertEqual(
            record["github_merge_tree"], self.payload["commit"]["tree"]["sha"]
        )
        self.assertEqual(record["phase"], "history")
        self.assert_not_published()

    def test_real_commit_with_wrong_tree_cannot_pass_the_workflow(self):
        bad_tree = self.git("rev-parse", self.base + "^{tree}")
        bad_merge = self.git(
            "commit-tree",
            bad_tree,
            "-p",
            self.base,
            "-p",
            self.source,
            input_text="wrong content fixture\n",
        )
        self.merge = bad_merge
        self.payload["ref"]["object"]["sha"] = bad_merge
        self.payload["commit"].update(sha=bad_merge, tree={"sha": bad_tree})
        result = self.capture()
        self.assertNotEqual(result.returncode, 0)
        self.assertEqual(self.identity_log()["phase"], "deterministic_tree")
        self.assertEqual(self.identity_log()["expected_tree"], self.tree)
        self.assert_not_published()

    def test_binding_rejects_a_tree_other_than_the_qualified_tree(self):
        result = self.capture()
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        before = self.github_env.read_text()
        result = self.bind(self.git("rev-parse", self.base + "^{tree}"))
        self.assertNotEqual(result.returncode, 0)
        self.assertEqual(self.github_env.read_text(), before)
        self.assertNotIn("TESTED_SHA=", self.github_env.read_text())

    def test_base_moving_during_history_does_not_rebind_captured_candidate(self):
        self.git("checkout", "main")
        (self.repo / "later-main.txt").write_text("concurrent main change\n")
        self.git("add", "later-main.txt")
        self.git("commit", "-m", "later main")
        later_base = self.git("rev-parse", "HEAD")
        later_tree = self.git("merge-tree", "--write-tree", later_base, self.source)
        self.assertNotEqual(later_tree, self.tree)
        self.git("checkout", "source")
        self.payload["move_after_commit"] = {
            "ref": "refs/heads/main",
            "object": {"type": "commit", "sha": later_base},
        }
        result = self.capture()
        self.assertNotEqual(result.returncode, 0)
        record = self.identity_log()
        self.assertEqual(record["phase"], "live_references_recheck")
        self.assertEqual(record["event_base_sha"], self.base)
        self.assertEqual(record["base_sha"], self.base)
        self.assertEqual(record["expected_tree"], self.tree)
        self.assertEqual(record["live_references_before"]["base_sha"], self.base)
        self.assertEqual(record["live_references_after"]["base_sha"], later_base)
        self.assertEqual(self.git("rev-parse", "HEAD"), self.source)
        self.assertEqual(len(self.api_trace.read_text().splitlines()), 7)
        self.assert_not_published()

    def test_history_fetch_is_between_capture_and_tree_validation(self):
        workflow = WORKFLOW.read_text()
        freeze = workflow.index(
            "      - name: Freeze pull-request base from the exact event merge"
        )
        history = workflow.index("      - name: Fetch exact qualification history")
        capture = workflow.index("      - name: " + CAPTURE)
        construct = workflow.index(
            "      - name: Construct the canonical prospective merge"
        )
        tree_check = workflow.index("      - name: " + TREE_CHECK)
        self.assertLess(freeze, history)
        self.assertLess(history, capture)
        self.assertLess(capture, construct)
        self.assertLess(construct, tree_check)
        self.assertNotIn("continue-on-error", workflow)
        self.assertIn('test "$RESULT" = success', workflow)
        self.assertIn("permissions:\n  contents: read", workflow)


if __name__ == "__main__":
    unittest.main()
