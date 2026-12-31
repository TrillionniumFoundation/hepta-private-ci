"""Exercise the real merge action against a queued contract event's Git inputs."""

import importlib.util
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

SCRIPTS = Path(__file__).resolve().parent
sys.path.insert(0, str(SCRIPTS))
SPEC = importlib.util.spec_from_file_location(
    "contract_checkout_docs", SCRIPTS / "hepta-docs.py"
)
DOCS = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(DOCS)
ROOT = SCRIPTS.parent


class ContractCheckoutTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory(prefix="hepta-contract-checkout-")
        self.addCleanup(directory.cleanup)
        self.directory = Path(directory.name)
        self.repo = self.directory / "repo"
        self.repo.mkdir()
        self.git("init", "-q")
        self.git("config", "user.name", "Contract regression")
        self.git("config", "user.email", "contract@example.invalid")
        self.git("config", "commit.gpgsign", "false")
        self.base = self.commit("base.txt", "event base\n")
        self.git("switch", "-qc", "source")
        self.source = self.commit("owned/change.txt", "source change\n")
        self.git("switch", "-qc", "advanced-base", self.base)
        self.live_base = self.commit("base-only.txt", "queued base change\n")
        self.git("checkout", "-q", "--detach", self.source)
        self.event = {
            "repository": {"id": DOCS.REPO_ID, "full_name": DOCS.REPO},
            "number": 42,
            "pull_request": {
                "number": 42,
                "base": {"sha": self.base},
                "head": {"sha": self.source},
            },
        }
        self.event_path = self.directory / "event.json"
        self.event_path.write_text(json.dumps(self.event))
        action = (ROOT / ".github/actions/hepta-synthetic-merge/action.yml").read_text()
        self.action_script = (
            "\n".join(
                line[8:] for line in action.split("      run: |\n", 1)[1].splitlines()
            )
            + "\n"
        )

    def git(self, *args, input_text=None):
        return subprocess.run(
            ["git", *args],
            cwd=self.repo,
            input=input_text,
            capture_output=True,
            text=True,
            check=True,
        ).stdout.strip()

    def commit(self, path, content):
        destination = self.repo / path
        destination.parent.mkdir(parents=True, exist_ok=True)
        destination.write_text(content)
        self.git("add", path)
        self.git("commit", "-qm", path)
        return self.git("rev-parse", "HEAD")

    def changed_paths(self):
        with (
            patch.object(DOCS, "ROOT", self.repo),
            patch.dict(os.environ, {"GITHUB_EVENT_PATH": str(self.event_path)}),
        ):
            return DOCS.pull_request_changed_paths()

    def action(self, base=None, source=None):
        output = self.directory / "output"
        result = subprocess.run(
            ["bash", "-c", self.action_script],
            cwd=self.repo,
            env={
                **os.environ,
                "BASE_SHA": base or self.base,
                "SOURCE_SHA": source or self.source,
                "PR_NUMBER": "42",
                "AUTHOR_NAME": "Contract regression",
                "AUTHOR_EMAIL": "contract@example.invalid",
                "MESSAGE": "Synthetic contract merge",
                "GITHUB_OUTPUT": str(output),
            },
            capture_output=True,
            text=True,
            check=False,
            timeout=30,
        )
        return result, output

    def test_live_merge_after_base_advance_still_rejects_the_stale_event(self):
        tree = self.git("merge-tree", "--write-tree", self.live_base, self.source)
        merge = self.git(
            "commit-tree",
            tree,
            "-p",
            self.live_base,
            "-p",
            self.source,
            input_text="live merge\n",
        )
        self.git("checkout", "-q", "--detach", merge)
        with self.assertRaisesRegex(
            SystemExit, "neither source head nor exact synthetic merge"
        ):
            self.changed_paths()

    def test_actual_action_freezes_event_parents_and_complete_merge_tree(self):
        result, output = self.action()
        self.assertEqual(result.returncode, 0, result.stderr)
        values = dict(line.split("=", 1) for line in output.read_text().splitlines())
        actual = self.git("rev-parse", "HEAD")
        self.assertEqual(actual, values["sha"])
        self.assertEqual(
            self.git("rev-list", "--parents", "-n", "1", "HEAD").split(),
            [actual, self.base, self.source],
        )
        self.assertEqual(
            self.git("rev-parse", "HEAD^{tree}"),
            self.git("merge-tree", "--write-tree", self.base, self.source),
        )
        self.assertEqual(values["tree"], self.git("rev-parse", "HEAD^{tree}"))
        self.assertEqual(self.changed_paths(), {"owned/change.txt"})
        self.assertFalse(self.git("status", "--porcelain"))
        self.assertFalse((self.repo / "base-only.txt").exists())

    def test_wrong_source_checkout_fails_before_publishing_identity(self):
        self.git("checkout", "-q", "--detach", self.base)
        result, output = self.action()
        self.assertNotEqual(result.returncode, 0)
        self.assertFalse(output.exists())
        self.assertEqual(self.git("rev-parse", "HEAD"), self.base)

    def test_missing_event_base_fails_before_publishing_identity(self):
        result, output = self.action(base="a" * 40)
        self.assertNotEqual(result.returncode, 0)
        self.assertFalse(output.exists())
        self.assertEqual(self.git("rev-parse", "HEAD"), self.source)

    def test_manual_source_scope_remains_unmodified(self):
        self.event_path.write_text("{}")
        self.assertIsNone(self.changed_paths())
        self.assertEqual(self.git("rev-parse", "HEAD"), self.source)

    def test_workflow_selects_frozen_inputs_and_checks_the_resulting_identity(self):
        text = (ROOT / ".github/workflows/hepta-contract-gate.yml").read_text()
        self.assertIn(
            "ref: ${{ github.event.pull_request.head.sha || github.sha }}", text
        )
        self.assertIn("if: github.event_name == 'pull_request'", text)
        self.assertIn("uses: ./.github/actions/hepta-synthetic-merge", text)
        self.assertIn("base-sha: ${{ github.event.pull_request.base.sha }}", text)
        self.assertIn("source-sha: ${{ github.event.pull_request.head.sha }}", text)
        self.assertIn(
            "TESTED_SHA: ${{ steps.synthetic.outputs.sha || github.event.pull_request.head.sha || github.sha }}",
            text,
        )
        self.assertEqual(text.count('test "$(git rev-parse HEAD)" = "$TESTED_SHA"'), 2)
        self.assertIn(
            'python3 scripts/hepta-docs.py verify --profile "$VERIFICATION_PROFILE"',
            text,
        )
        self.assertNotIn("continue-on-error", text)


if __name__ == "__main__":
    unittest.main()
