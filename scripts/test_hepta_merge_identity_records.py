"""Exercise merge refusal and retained observations with real local Git objects.

Only the GitHub API is replaced by a fixture. These tests do not qualify a
hosted merge ref or turn today's observation into evidence for a historical run.
"""

import json
import os
from pathlib import Path
import re
import subprocess
import tempfile
import textwrap
import unittest


WORKFLOW = (
    Path(__file__).resolve().parents[1]
    / ".github/workflows/hepta-architecture-convergence.yml"
)


def merge_command():
    text = WORKFLOW.read_text(encoding="utf-8")
    match = re.search(
        r"^      - name: Verify GitHub prospective merge ref matches this exact candidate\n"
        r"(?P<step>.*?)(?=^      - |\Z)",
        text,
        re.M | re.S,
    )
    if match is None:
        raise AssertionError("missing exact-candidate merge check")
    step = match.group("step")
    if "        shell: bash\n" not in step:
        raise AssertionError("merge check must use Bash semantics")
    return textwrap.dedent(step.split("        run: |\n", 1)[1])


def selection_command():
    text = WORKFLOW.read_text(encoding="utf-8")
    match = re.search(
        r"^      - name: Pin GitHub prospective merge qualification\n"
        r"(?P<step>.*?)(?=^      - |\Z)",
        text,
        re.M | re.S,
    )
    if match is None:
        raise AssertionError("missing prospective qualification selection")
    step = match.group("step")
    if "        shell: bash\n" not in step:
        raise AssertionError("qualification selection must use Bash semantics")
    return textwrap.dedent(step.split("        run: |\n", 1)[1])


class MergeIdentityRecordTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name)
        self.repository = self.root / "repository"
        self.repository.mkdir()
        self.git("init", "-q")
        self.git("config", "user.name", "Merge identity test")
        self.git("config", "user.email", "merge-identity@example.invalid")
        (self.repository / "shared").write_text("common\n", encoding="utf-8")
        self.common = self.commit("common")
        (self.repository / "base").write_text("base\n", encoding="utf-8")
        self.base = self.commit("base")
        self.git("checkout", "--detach", self.common)
        (self.repository / "source").write_text("source\n", encoding="utf-8")
        self.source = self.commit("source")
        self.tree = self.git("merge-tree", "--write-tree", self.base, self.source)
        self.actual = self.git(
            "commit-tree", self.tree, "-p", self.base, "-p", self.source, "-m", "merge"
        )
        self.api = self.root / "api"
        self.api.mkdir()
        self.bindir = self.root / "bin"
        self.bindir.mkdir()
        gh = self.bindir / "gh"
        gh.write_text(
            "#!/bin/bash\nset -eu\n"
            'printf "%s\\n" "$2" >> "$API_FIXTURE/requests.log"\n'
            'case "$2" in\n'
            "  */git/ref/pull/*/merge) kind=ref ;;\n"
            "  */git/commits/*) kind=commit ;;\n"
            "  *) exit 90 ;;\n"
            "esac\n"
            'cat "$API_FIXTURE/$kind.json"\n'
            'cat "$API_FIXTURE/$kind.stderr" >&2\n'
            'exit "$(cat "$API_FIXTURE/$kind.status")"\n',
            encoding="utf-8",
        )
        gh.chmod(0o700)
        self.env_file = self.root / "github-env"
        self.records = self.root / "hepta-command-records/merge-identity"
        self.selection = self.root / "hepta-command-records/prospective-selection"

    def git(self, *args):
        return subprocess.check_output(
            ["git", *args], cwd=self.repository, text=True, stderr=subprocess.PIPE
        ).strip()

    def commit(self, message):
        self.git("add", ".")
        self.git("commit", "-qm", message)
        return self.git("rev-parse", "HEAD")

    def run_check(
        self,
        *,
        parents=None,
        tree=None,
        ref_status=0,
        commit_status=0,
        select=False,
        commit_sha=None,
    ):
        ref = {"object": {"sha": self.actual, "type": "commit"}}
        commit = {
            "sha": commit_sha or self.actual,
            "parents": [{"sha": sha} for sha in (parents or [self.base, self.source])],
            "tree": {"sha": tree or self.tree},
        }
        for kind, payload, status in (
            ("ref", ref, ref_status),
            ("commit", commit, commit_status),
        ):
            (self.api / f"{kind}.json").write_text(
                json.dumps(payload), encoding="utf-8"
            )
            (self.api / f"{kind}.status").write_text(str(status), encoding="utf-8")
            (self.api / f"{kind}.stderr").write_text(
                f"{kind} unavailable\n" if status else "", encoding="utf-8"
            )
        return self.run_shell(selection_command() if select else merge_command())

    def run_shell(self, command, extra_env=None):
        return subprocess.run(
            ["bash", "-c", command],
            cwd=self.repository,
            env={
                **os.environ,
                "PATH": f"{self.bindir}{os.pathsep}{os.environ['PATH']}",
                "API_FIXTURE": str(self.api),
                "RUNNER_TEMP": str(self.root),
                "GITHUB_ENV": str(self.env_file),
                "SOURCE_SHA": self.source,
                "BASE_SHA": self.base,
                "PR_NUMBER": "1",
                "REPO": "example/merge-records",
                "HEPTA_PINNED_GITHUB_MERGE_SHA": "",
                **(extra_env or {}),
            },
            capture_output=True,
            text=True,
            timeout=10,
        )

    def read_record(self, name):
        return json.loads((self.records / name).read_text(encoding="utf-8"))

    def assert_refused(self, result):
        self.assertNotEqual(result.returncode, 0)
        self.assertFalse(self.env_file.exists(), result.stdout + result.stderr)

    def selected_env(self):
        return dict(
            line.split("=", 1)
            for line in self.env_file.read_text(encoding="utf-8").splitlines()
        )

    def advance_base(self):
        self.git("checkout", "--detach", self.base)
        (self.repository / "base").write_text("base advanced\n", encoding="utf-8")
        advanced = self.commit("advance base")
        self.git("checkout", "--detach", self.source)
        tree = self.git("merge-tree", "--write-tree", advanced, self.source)
        actual = self.git(
            "commit-tree", tree, "-p", advanced, "-p", self.source, "-m", "new merge"
        )
        return advanced, tree, actual

    def test_new_base_is_selected_then_fully_checked_against_its_real_git_tree(self):
        advanced, self.tree, self.actual = self.advance_base()
        selected = self.run_check(parents=[advanced, self.source], select=True)
        self.assertEqual(selected.returncode, 0, selected.stdout + selected.stderr)
        record = json.loads((self.selection / "selection.json").read_text())
        self.assertEqual(record["event_base"], self.base)
        self.assertEqual(record["qualified_base"], advanced)
        self.assertEqual(record["qualified_source"], self.source)
        self.assertFalse(record["execution_qualified"])
        self.assertFalse(record["current_main_exemption"])
        selected_env = self.selected_env()
        self.assertEqual(
            selected_env,
            {
                "BASE_SHA": advanced,
                "HEPTA_PINNED_GITHUB_MERGE_SHA": self.actual,
            },
        )
        result = self.run_shell(merge_command(), selected_env)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertEqual(self.read_record("expected.json")["expected_base"], advanced)
        self.assertTrue(self.read_record("tree.json")["matches"])
        self.assertEqual(self.git("rev-parse", "HEAD"), self.source)

    def test_main_moving_after_capture_cannot_change_the_qualified_tuple(self):
        selected = self.run_check(select=True)
        self.assertEqual(selected.returncode, 0, selected.stdout + selected.stderr)
        selected_env = self.selected_env()
        advanced, advanced_tree, live_merge = self.advance_base()
        self.assertNotEqual(advanced, self.base)
        self.assertNotEqual(advanced_tree, self.tree)
        (self.api / "ref.json").write_text(
            json.dumps({"object": {"sha": live_merge, "type": "commit"}}),
            encoding="utf-8",
        )
        result = self.run_shell(merge_command(), selected_env)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertEqual(
            (self.api / "requests.log").read_text(encoding="utf-8").splitlines(),
            [
                "repos/example/merge-records/git/ref/pull/1/merge",
                f"repos/example/merge-records/git/commits/{self.actual}",
                f"repos/example/merge-records/git/commits/{self.actual}",
            ],
        )
        self.assertEqual(
            json.loads((self.api / "ref.json").read_text())["object"]["sha"],
            live_merge,
        )
        self.assertEqual(self.read_record("ref.json")["object"]["sha"], self.actual)
        self.assertEqual(self.read_record("expected.json")["expected_base"], self.base)
        self.assertEqual(self.read_record("tree.json")["expected_tree"], self.tree)
        self.assertTrue(self.read_record("tree.json")["matches"])

    def test_capture_refuses_changed_source_and_non_two_parent_objects(self):
        for parents in (
            [self.base, self.common],
            [self.base],
            [self.base, self.source, self.common],
        ):
            with self.subTest(parents=parents):
                result = self.run_check(parents=parents, select=True)
                self.assert_refused(result)
                record = json.loads((self.selection / "selection.json").read_text())
                self.assertEqual(record["actual_parents"], parents)
                self.assertFalse(record["execution_qualified"])
                self.assertEqual(
                    json.loads((self.selection / "event.json").read_text())[
                        "event_base"
                    ],
                    self.base,
                )

    def test_capture_refuses_a_commit_response_for_a_different_object(self):
        result = self.run_check(select=True, commit_sha=self.common)
        self.assert_refused(result)
        record = json.loads((self.selection / "selection.json").read_text())
        self.assertEqual(record["github_merge_sha"], self.actual)
        self.assertEqual(record["response_sha"], self.common)
        self.assertFalse(record["execution_qualified"])

    def test_selected_api_tree_still_has_to_match_the_complete_git_merge(self):
        selected = self.run_check(
            select=True, tree=self.git("rev-parse", f"{self.base}^{{tree}}")
        )
        self.assertEqual(selected.returncode, 0, selected.stdout + selected.stderr)
        selection_only = self.env_file.read_text(encoding="utf-8")
        result = self.run_shell(merge_command(), self.selected_env())
        self.assertNotEqual(result.returncode, 0)
        self.assertEqual(self.env_file.read_text(encoding="utf-8"), selection_only)
        self.assertFalse(self.read_record("tree.json")["matches"])
        self.assertEqual(self.read_record("tree.json")["expected_tree"], self.tree)

    def test_capture_api_failures_preserve_event_without_qualification_exports(self):
        for ref_status, commit_status, kind, expected in (
            (7, 0, "ref", 7),
            (0, 9, "commit", 9),
        ):
            with self.subTest(kind=kind):
                result = self.run_check(
                    select=True, ref_status=ref_status, commit_status=commit_status
                )
                self.assert_refused(result)
                self.assertEqual(result.returncode, expected)
                self.assertEqual(
                    (self.selection / f"{kind}.stderr").read_text(encoding="utf-8"),
                    f"{kind} unavailable\n",
                )
                event = json.loads((self.selection / "event.json").read_text())
                self.assertEqual(event["event_source"], self.source)
                self.assertFalse(event["execution_qualified"])

    def test_exact_parents_and_tree_succeed_with_observations(self):
        result = self.run_check()
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        expected = self.read_record("expected.json")
        self.assertEqual(expected["expected_source"], self.source)
        self.assertEqual(expected["expected_base"], self.base)
        self.assertTrue(expected["current_ref_is_not_historical_run_evidence"])
        self.assertEqual(self.read_record("ref.json")["object"]["sha"], self.actual)
        self.assertTrue(self.read_record("parents.json")["source_matches"])
        self.assertTrue(self.read_record("tree.json")["matches"])
        self.assertEqual(
            self.env_file.read_text(encoding="utf-8"),
            f"GITHUB_PROSPECTIVE_MERGE_SHA={self.actual}\n"
            f"GITHUB_PROSPECTIVE_MERGE_TREE={self.tree}\n",
        )

    def test_stale_source_is_refused_and_observed(self):
        result = self.run_check(parents=[self.base, self.common])
        self.assert_refused(result)
        self.assertFalse(self.read_record("parents.json")["source_matches"])
        self.assertFalse((self.records / "tree.json").exists())

    def test_stale_base_is_refused_and_observed(self):
        result = self.run_check(parents=[self.common, self.source])
        self.assert_refused(result)
        self.assertFalse(self.read_record("parents.json")["base_matches"])

    def test_single_parent_is_refused_and_observed(self):
        result = self.run_check(parents=[self.base])
        self.assert_refused(result)
        self.assertFalse(self.read_record("parents.json")["two_parents"])

    def test_different_tree_is_refused_and_observed(self):
        result = self.run_check(tree=self.git("rev-parse", f"{self.base}^{{tree}}"))
        self.assert_refused(result)
        tree = self.read_record("tree.json")
        self.assertFalse(tree["matches"])
        self.assertEqual(tree["merge_tree_exit"], 0)
        self.assertEqual(tree["expected_tree"], self.tree)

    def test_merge_conflict_is_refused_and_git_output_is_retained(self):
        self.git("checkout", "--detach", self.base)
        (self.repository / "shared").write_text("base changed\n", encoding="utf-8")
        self.base = self.commit("base conflict")
        self.git("checkout", "--detach", self.source)
        (self.repository / "shared").write_text("source changed\n", encoding="utf-8")
        self.source = self.commit("source conflict")
        result = self.run_check()
        self.assert_refused(result)
        tree = self.read_record("tree.json")
        self.assertNotEqual(tree["merge_tree_exit"], 0)
        self.assertFalse(tree["matches"])
        self.assertIn(
            "CONFLICT", (self.records / "merge-tree.stdout").read_text(encoding="utf-8")
        )
        self.assertTrue((self.records / "merge-tree.stderr").is_file())

    def test_ref_api_failure_retains_expected_identity_and_failure(self):
        result = self.run_check(ref_status=7)
        self.assert_refused(result)
        self.assertEqual(result.returncode, 7)
        self.assertEqual(
            self.read_record("expected.json")["expected_source"], self.source
        )
        self.assertEqual(
            (self.records / "ref.stderr").read_text(encoding="utf-8"),
            "ref unavailable\n",
        )
        self.assertFalse((self.records / "commit.json").exists())

    def test_commit_api_failure_retains_ref_and_failure(self):
        result = self.run_check(commit_status=9)
        self.assert_refused(result)
        self.assertEqual(result.returncode, 9)
        self.assertEqual(self.read_record("ref.json")["object"]["sha"], self.actual)
        self.assertEqual(
            (self.records / "commit.stderr").read_text(encoding="utf-8"),
            "commit unavailable\n",
        )
        self.assertFalse((self.records / "parents.json").exists())


if __name__ == "__main__":
    unittest.main()
