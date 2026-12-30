"""Exercise the actual Matrix authentication step against local Git histories."""

import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest
from urllib.parse import quote


GH_STUB = r"""import json, os, pathlib, sys
state_path = pathlib.Path(os.environ["MATRIX_AUTH_FIXTURE"])
state = json.loads(state_path.read_text())
args = sys.argv[1:]
if len(args) not in (2, 4) or args[0] != "api":
    raise SystemExit("Unexpected gh invocation")
endpoint = args[1]
if endpoint not in state["responses"]:
    raise SystemExit("Unexpected API endpoint: " + endpoint)
index = state["counts"].get(endpoint, 0)
state["counts"][endpoint] = index + 1
values = state["responses"][endpoint]
value = values[min(index, len(values) - 1)]
state_path.write_text(json.dumps(state))
if len(args) == 4:
    if args[2:] != ["--jq", ".commit.sha"]:
        raise SystemExit("Unexpected API projection")
    print(value["commit"]["sha"])
else:
    print(json.dumps(value))
"""

SLEEP_STUB = r"""import json, os, pathlib, sys
if sys.argv[1:] != ["5"]:
    raise SystemExit("Unexpected observation delay")
path = pathlib.Path(os.environ["MATRIX_AUTH_FIXTURE"])
state = json.loads(path.read_text())
state["sleeps"] += 1
path.write_text(json.dumps(state))
"""


class MatrixLiveTargetAuthTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        for executable in ("bash", "git", "jq"):
            if shutil.which(executable) is None:
                raise RuntimeError(f"Required fixture tool is missing: {executable}")
        cls.temporary = tempfile.TemporaryDirectory(prefix="matrix-live-target-")
        cls.addClassCleanup(cls.temporary.cleanup)
        cls.root = Path(cls.temporary.name)
        cls.repository = cls.root / "repository"
        cls.repository.mkdir()
        cls.git = shutil.which("git")
        cls.environment = os.environ.copy()
        cls.environment.update(
            GIT_AUTHOR_NAME="Matrix authentication fixture",
            GIT_AUTHOR_EMAIL="matrix-fixture@example.invalid",
            GIT_COMMITTER_NAME="Matrix authentication fixture",
            GIT_COMMITTER_EMAIL="matrix-fixture@example.invalid",
            GIT_NO_REPLACE_OBJECTS="1",
            GIT_CONFIG_NOSYSTEM="1",
            GIT_CONFIG_GLOBAL=os.devnull,
        )
        cls.command("init", "--quiet", "--initial-branch=main")
        cls.command("config", "commit.gpgsign", "false")
        (cls.repository / "shared.txt").write_text("common\n")
        cls.command("add", "shared.txt")
        cls.command("commit", "--quiet", "-m", "Common ancestor")
        cls.ancestor = cls.command("rev-parse", "HEAD")
        (cls.repository / "base-one.txt").write_text("first target\n")
        cls.command("add", "base-one.txt")
        cls.command("commit", "--quiet", "-m", "First live target")
        cls.first = cls.command("rev-parse", "HEAD")
        (cls.repository / "base-two.txt").write_text("second target\n")
        cls.command("add", "base-two.txt")
        cls.command("commit", "--quiet", "-m", "Advanced live target")
        cls.second = cls.command("rev-parse", "HEAD")
        cls.command("checkout", "--quiet", "-b", "source", cls.ancestor)
        (cls.repository / "source.txt").write_text("candidate source\n")
        cls.command("add", "source.txt")
        cls.command("commit", "--quiet", "-m", "Source contribution")
        cls.source = cls.command("rev-parse", "HEAD")
        cls.first_tree = cls.command(
            "merge-tree", "--write-tree", cls.first, cls.source
        )
        cls.second_tree = cls.command(
            "merge-tree", "--write-tree", cls.second, cls.source
        )
        cls.first_merge = cls.merge_object(cls.first_tree, [cls.first, cls.source])
        cls.second_merge = cls.merge_object(cls.second_tree, [cls.second, cls.source])
        cls.old_merge = cls.merge_object(
            cls.command("rev-parse", f"{cls.source}^{{tree}}"),
            [cls.ancestor, cls.source],
        )
        cls.wrong_tree_merge = cls.merge_object(
            cls.command("rev-parse", f"{cls.first}^{{tree}}"),
            [cls.first, cls.source],
        )
        cls.reversed_merge = cls.merge_object(cls.first_tree, [cls.source, cls.first])
        cls.three_parent_merge = cls.merge_object(
            cls.first_tree, [cls.first, cls.source, cls.ancestor]
        )
        cls.bin_directory = cls.root / "bin"
        cls.bin_directory.mkdir()
        for name, body in (("gh", GH_STUB), ("sleep", SLEEP_STUB)):
            path = cls.bin_directory / name
            path.write_text(f"#!{sys.executable}\n{body}")
            path.chmod(0o700)
        workflow = (
            Path(__file__).resolve().parents[1] / "workflows" / "matrix-sdk-upgrade.yml"
        )
        lines = workflow.read_text().splitlines()
        heading = (
            "      - name: Authenticate GitHub prospective merge tree "
            "against live PR target"
        )
        start = lines.index(heading)
        run = next(i for i in range(start, len(lines)) if lines[i] == "        run: |")
        end = next(
            i
            for i in range(run + 1, len(lines))
            if lines[i].strip() and not lines[i].startswith("          ")
        )
        cls.script = cls.root / "actual-authentication-step.sh"
        cls.script.write_text(
            "\n".join(line[10:] for line in lines[run + 1 : end]) + "\n"
        )

    @classmethod
    def command(cls, *arguments, input_text=None):
        result = subprocess.run(
            [cls.git, *arguments],
            cwd=cls.repository,
            env=cls.environment,
            input=input_text,
            text=True,
            capture_output=True,
            check=True,
        )
        return result.stdout.strip()

    @classmethod
    def merge_object(cls, tree, parents):
        arguments = ["commit-tree", tree]
        for parent in parents:
            arguments.extend(["-p", parent])
        sha = cls.command(*arguments, input_text="Synthetic fixture merge\n")
        return {
            "sha": sha,
            "tree": {"sha": tree},
            "parents": [{"sha": parent} for parent in parents],
        }

    def run_auth(self, *, base_ref="main", branches=None, merges=None, prs=None):
        branches = branches or [self.first]
        merges = merges or [self.first_merge]
        prs = prs or [{"head": {"sha": self.source}, "base": {"ref": base_ref}}]
        prefix = "repos/fixture/repository"
        branch_endpoint = f"{prefix}/branches/{quote(base_ref, safe='')}"
        merge_endpoint = f"{prefix}/git/ref/pull/17/merge"
        responses = {
            f"{prefix}/pulls/17": prs,
            branch_endpoint: [{"commit": {"sha": sha}} for sha in branches],
            merge_endpoint: [
                {"object": {"type": "commit", "sha": merge["sha"]}} for merge in merges
            ],
        }
        for merge in merges:
            responses[f"{prefix}/git/commits/{merge['sha']}"] = [merge]
        directory = self.root / self.id().split(".")[-1]
        directory.mkdir()
        state_path = directory / "state.json"
        state_path.write_text(
            json.dumps({"responses": responses, "counts": {}, "sleeps": 0})
        )
        output_path = directory / "github-env"
        output_path.touch()
        environment = self.environment.copy()
        environment.update(
            PATH=str(self.bin_directory) + os.pathsep + environment["PATH"],
            MATRIX_AUTH_FIXTURE=str(state_path),
            REPO="fixture/repository",
            PR_NUMBER="17",
            SOURCE_SHA=self.source,
            BASE_SHA=self.ancestor,
            BASE_REF=base_ref,
            GITHUB_ENV=str(output_path),
        )
        result = subprocess.run(
            ["bash", str(self.script)],
            cwd=self.repository,
            env=environment,
            text=True,
            capture_output=True,
            timeout=30,
        )
        state = json.loads(state_path.read_text())
        return result, output_path.read_text(), state, merge_endpoint

    def assert_accepted(self, result, output, base, tree):
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertEqual(output, f"BASE_SHA={base}\nEXPECTED_MERGE_TREE={tree}\n")

    def assert_rejected(self, result, output, diagnostic):
        self.assertNotEqual(result.returncode, 0, result.stdout)
        self.assertEqual(output, "")
        self.assertIn(diagnostic, result.stdout + result.stderr)

    def test_accepts_exact_main_merge(self):
        result, output, state, _ = self.run_auth()
        self.assert_accepted(result, output, self.first, self.first_tree)
        self.assertEqual(state["sleeps"], 0)

    def test_accepts_actual_stacked_target(self):
        result, output, _, _ = self.run_auth(base_ref="integration/parent")
        self.assert_accepted(result, output, self.first, self.first_tree)

    def test_waits_for_cached_merge_to_match_live_target(self):
        result, output, state, endpoint = self.run_auth(
            merges=[self.old_merge, self.first_merge]
        )
        self.assert_accepted(result, output, self.first, self.first_tree)
        self.assertEqual(state["counts"][endpoint], 2)
        self.assertEqual(state["sleeps"], 1)

    def test_reobserves_target_that_moves_between_api_reads(self):
        result, output, state, _ = self.run_auth(
            branches=[self.first, self.second],
            merges=[self.first_merge, self.second_merge],
        )
        self.assert_accepted(result, output, self.second, self.second_tree)
        self.assertEqual(state["sleeps"], 1)

    def test_reobserves_target_that_moves_during_tree_authentication(self):
        result, output, state, _ = self.run_auth(
            branches=[self.first, self.first, self.second],
            merges=[self.first_merge, self.second_merge],
        )
        self.assert_accepted(result, output, self.second, self.second_tree)
        self.assertEqual(state["sleeps"], 1)

    def test_rejects_pr_source_change(self):
        result, output, _, _ = self.run_auth(
            prs=[{"head": {"sha": self.second}, "base": {"ref": "main"}}]
        )
        self.assert_rejected(result, output, "PR source changed")

    def test_rejects_retarget_after_tree_authentication(self):
        result, output, _, _ = self.run_auth(
            prs=[
                {"head": {"sha": self.source}, "base": {"ref": "main"}},
                {"head": {"sha": self.source}, "base": {"ref": "other"}},
            ]
        )
        self.assert_rejected(result, output, "PR target branch changed")

    def test_rejects_source_change_after_tree_authentication(self):
        result, output, _, _ = self.run_auth(
            prs=[
                {"head": {"sha": self.source}, "base": {"ref": "main"}},
                {"head": {"sha": self.second}, "base": {"ref": "main"}},
            ]
        )
        self.assert_rejected(result, output, "PR source changed")

    def test_rejects_wrong_tree_with_correct_parents(self):
        result, output, state, _ = self.run_auth(merges=[self.wrong_tree_merge])
        self.assert_rejected(result, output, "merge tree differs")
        self.assertEqual(state["sleeps"], 0)

    def test_rejects_three_parent_merge(self):
        result, output, state, _ = self.run_auth(merges=[self.three_parent_merge])
        self.assert_rejected(result, output, "exactly two parents")
        self.assertEqual(state["sleeps"], 0)

    def test_rejects_reversed_parent_order(self):
        result, output, state, endpoint = self.run_auth(merges=[self.reversed_merge])
        self.assert_rejected(result, output, "after six observations")
        self.assertEqual(state["counts"][endpoint], 6)
        self.assertEqual(state["sleeps"], 5)

    def test_persistent_stale_merge_stops_without_exporting(self):
        result, output, state, endpoint = self.run_auth(merges=[self.old_merge])
        self.assert_rejected(result, output, "after six observations")
        self.assertEqual(state["counts"][endpoint], 6)
        self.assertEqual(state["sleeps"], 5)

    def test_rejects_malformed_live_commit(self):
        result, output, _, _ = self.run_auth(branches=["invalid"])
        self.assert_rejected(result, output, "not a full commit SHA")


if __name__ == "__main__":
    unittest.main(verbosity=2)
