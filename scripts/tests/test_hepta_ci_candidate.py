import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import textwrap
import unittest
from pathlib import Path
from unittest.mock import patch

from scripts.hepta_ci_candidate import candidate_plan

ROOT = Path(__file__).resolve().parents[2]
CANDIDATE_SCRIPT = ROOT / "scripts/hepta_ci_candidate.py"


class CandidatePlanTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.cwd = Path.cwd()
        os.chdir(self.root)
        self.addCleanup(os.chdir, self.cwd)
        self.git("init", "-q")
        self.git("config", "user.name", "Candidate Test")
        self.git("config", "user.email", "candidate@localhost")
        (self.root / "scripts").mkdir()
        shutil.copyfile(
            ROOT / "scripts/hepta_ci_candidate.py",
            self.root / "scripts/hepta_ci_candidate.py",
        )
        shutil.copyfile(
            ROOT / "scripts/hepta_ci_exec.py",
            self.root / "scripts/hepta_ci_exec.py",
        )
        (self.root / ".gitignore").write_text("__pycache__/\n*.pyc\n")
        (self.root / "source").write_text("base")
        self.git("add", ".")
        self.git("commit", "-qm", "base")
        self.base = self.git("rev-parse", "HEAD")
        (self.root / "source").write_text("candidate")
        self.git("commit", "-qam", "candidate")
        self.source = self.git("rev-parse", "HEAD")

    def git(self, *args):
        return subprocess.check_output(
            ["git", *args], stderr=subprocess.PIPE, text=True
        ).strip()

    def merge(self, *, changed=False, reverse_parents=False):
        if changed:
            self.git("checkout", "-q", "--detach", self.base)
            (self.root / "base-only").write_text("combined tree")
            self.git("add", ".")
            self.git("commit", "-qm", "base advanced independently")
            self.base = self.git("rev-parse", "HEAD")
        tree = self.git("merge-tree", "--write-tree", self.base, self.source)
        parents = [self.base, self.source]
        if reverse_parents:
            parents.reverse()
        merge = self.git(
            "commit-tree", tree, "-p", parents[0], "-p", parents[1], "-m", "merge"
        )
        self.git("reset", "--hard", merge)
        return merge

    def test_source_always_executes_native_checks(self):
        plan = candidate_plan(
            source=self.source, tested=self.source, lane="source-head"
        )
        self.assertTrue(plan["native_execution_required"])
        self.assertFalse(plan["requires_source_head_success"])

    def test_identical_merge_reuses_tree_only_with_required_source_success(self):
        merge = self.merge()
        plan = candidate_plan(
            source=self.source, tested=merge, base=self.base, lane="base-merge"
        )
        self.assertFalse(plan["native_execution_required"])
        self.assertTrue(plan["requires_source_head_success"])
        self.assertEqual(plan["source_tree"], plan["tested_tree"])
        self.assertNotEqual(plan["source_sha"], plan["tested_sha"])

    def test_synthetic_merge_alias_has_same_exact_tree_semantics(self):
        merge = self.merge()
        plan = candidate_plan(
            source=self.source,
            tested=merge,
            base=self.base,
            lane="synthetic-merge",
        )
        self.assertFalse(plan["native_execution_required"])
        self.assertTrue(plan["requires_source_head_success"])
        self.assertEqual(plan["source_tree"], plan["tested_tree"])

    def test_different_merge_tree_requires_real_tests_not_only_compile(self):
        merge = self.merge(changed=True)
        plan = candidate_plan(
            source=self.source, tested=merge, base=self.base, lane="base-merge"
        )
        self.assertTrue(plan["native_execution_required"])
        self.assertFalse(plan["requires_source_head_success"])

    def test_wrong_checkout_cannot_reuse_a_receipt(self):
        self.merge()
        with self.assertRaisesRegex(ValueError, "checked-out"):
            candidate_plan(source=self.source, tested=self.source, lane="source-head")

    def test_parent_order_is_part_of_exact_merge_identity(self):
        merge = self.merge(reverse_parents=True)
        with self.assertRaisesRegex(ValueError, "parents"):
            candidate_plan(
                source=self.source, tested=merge, base=self.base, lane="base-merge"
            )

    def test_source_lane_cannot_test_a_different_commit(self):
        merge = self.merge()
        with self.assertRaisesRegex(ValueError, "exact source"):
            candidate_plan(source=self.source, tested=merge, lane="source-head")

    def test_invalid_identity_and_unknown_lane_fail_before_git(self):
        for overrides in [
            {"source": "HEAD"},
            {"lane": "unknown"},
            {"lane": "base-merge"},
        ]:
            args = {
                "source": self.source,
                "tested": self.source,
                "lane": "source-head",
                **overrides,
            }
            with (
                self.subTest(overrides=overrides),
                patch("scripts.hepta_ci_candidate.git") as git,
            ):
                with self.assertRaises(ValueError):
                    candidate_plan(**args)
                git.assert_not_called()

    def test_source_only_dispatch_allows_absent_base_without_claiming_merge(self):
        plan = candidate_plan(
            source=self.source, tested=self.source, lane="source-head", base=""
        )
        self.assertIsNone(plan["base_sha"])
        self.assertTrue(plan["native_execution_required"])

    def test_source_lane_cannot_bind_a_tree_object_as_its_base(self):
        with self.assertRaisesRegex(ValueError, "not a commit object"):
            candidate_plan(
                source=self.source,
                tested=self.source,
                lane="source-head",
                base=self.git("rev-parse", "HEAD^{tree}"),
            )

    def pair_clone(self):
        # A sibling checkout keeps the primary source clean.
        pair = self.root.parent / (self.root.name + "-pair")
        self.git("clone", "-q", "--no-local", str(self.root), str(pair))
        self.addCleanup(shutil.rmtree, pair)
        return pair

    def test_pair_cli_binds_both_actual_checkouts_and_rejects_stale_pair(self):
        pair = self.pair_clone()
        command = [
            sys.executable,
            str(CANDIDATE_SCRIPT),
            "--source",
            self.source,
            "--tested",
            self.source,
            "--base",
            self.base,
            "--lane",
            "source-head",
            "--pair-repository",
            str(pair),
            "--pair-source",
            self.source,
            "--pair-tested",
            self.source,
            "--pair-base",
            self.base,
        ]
        result = subprocess.run(command, text=True, capture_output=True)
        self.assertEqual(result.returncode, 0, result.stderr)
        plan = json.loads(result.stdout)
        self.assertEqual(plan.pop("paired_candidate"), plan)
        self.git("-C", str(pair), "reset", "--hard", self.base)
        result = subprocess.run(command, text=True, capture_output=True)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("checked-out commit differs", result.stderr)
        self.assertEqual(result.stdout, "")

    def test_pair_cli_rejects_partial_tuple_without_emitting_plan(self):
        result = subprocess.run(
            [
                sys.executable,
                str(CANDIDATE_SCRIPT),
                "--source",
                self.source,
                "--tested",
                self.source,
                "--lane",
                "source-head",
                "--pair-source",
                self.source,
            ],
            text=True,
            capture_output=True,
        )
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("paired checkout requires", result.stderr)
        self.assertEqual(result.stdout, "")

    def test_modified_tracked_source_is_not_a_clean_candidate(self):
        (self.root / "source").write_text("ordinary source edit")
        with self.assertRaisesRegex(ValueError, "checkout is dirty"):
            candidate_plan(
                source=self.source, tested=self.source, lane="source-head"
            )

    def test_untracked_source_is_not_a_clean_candidate(self):
        (self.root / "new-source").write_text("ordinary new source")
        with self.assertRaisesRegex(ValueError, "checkout is dirty"):
            candidate_plan(
                source=self.source, tested=self.source, lane="source-head"
            )

    def run_artifact_binding(
        self, lane, *, event=None, inputs=None, github_sha=None, checkout=None
    ):
        workflow = (ROOT / ".github/workflows/hepta-artifact-storage.yml").read_text(
            encoding="utf-8"
        )
        context = {
            "github": {"sha": github_sha or self.source, "event": event or {}},
            "inputs": inputs or {},
        }
        # Evaluate only the dotted lookup/OR expressions used by this workflow.
        # Execute its actual shell below against real temporary Git objects.
        env = dict(os.environ)
        block = workflow.split("    env:\n", 1)[1].split("    steps:\n", 1)[0]
        for line in block.splitlines():
            name, expression = line.strip().split(": ", 1)
            match = re.fullmatch(r"\$\{\{ ([a-zA-Z0-9_. |]+) \}\}", expression)
            self.assertIsNotNone(match, expression)
            value = ""
            for lookup in match.group(1).split(" || "):
                value = context
                for part in lookup.split("."):
                    value = value.get(part, "") if isinstance(value, dict) else ""
                if value:
                    break
            env[name] = value
        step = workflow.split("      - name: Bind exact Git candidate\n", 1)[1]
        step = step.split("      - name:", 1)[0]
        shell = textwrap.dedent(step.split("        run: |\n", 1)[1])
        shell = shell.replace("${{ matrix.lane }}", lane)
        self.assertNotIn("${{", shell)
        self.git("checkout", "--detach", checkout or self.source)
        return subprocess.run(
            ["bash", "-c", shell],
            cwd=self.root,
            env=env,
            capture_output=True,
            text=True,
            timeout=10,
            check=False,
        )

    def assert_artifact_binding(self, result, lane):
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        plan = json.loads(result.stdout.splitlines()[-1])
        tested = self.git("rev-parse", "HEAD")
        source_tree = self.git("rev-parse", f"{self.source}^{{tree}}")
        tested_tree = self.git("rev-parse", f"{tested}^{{tree}}")
        merge_lane = lane == "synthetic-merge"
        self.assertEqual(
            plan,
            {
                "schema_version": 1,
                "lane": lane,
                "source_sha": self.source,
                "tested_sha": tested,
                "base_sha": self.base,
                "source_tree": source_tree,
                "tested_tree": tested_tree,
                "native_execution_required": not merge_lane
                or source_tree != tested_tree,
                "requires_source_head_success": merge_lane
                and source_tree == tested_tree,
            },
        )
        if merge_lane:
            self.assertEqual(
                self.git("show", "-s", "--format=%P", tested).split(),
                [self.base, self.source],
            )
            self.assertEqual(
                tested_tree,
                self.git("merge-tree", "--write-tree", self.base, self.source),
            )
        else:
            self.assertEqual(tested, self.source)

    def test_artifact_manual_dispatch_binds_event_source_and_explicit_base(self):
        self.git("checkout", "--detach", self.base)
        (self.root / "base-only").write_text("target advancement")
        self.git("add", ".")
        self.git("commit", "-qm", "target advances independently")
        self.base = self.git("rev-parse", "HEAD")
        for lane in ("source-head", "synthetic-merge"):
            with self.subTest(lane=lane):
                result = self.run_artifact_binding(lane, inputs={"base_sha": self.base})
                self.assert_artifact_binding(result, lane)
                self.assertEqual((self.root / "source").read_text(), "candidate")
                self.assertEqual(
                    (self.root / "base-only").exists(), lane == "synthetic-merge"
                )

    def test_artifact_called_pr_uses_event_head_and_target_before_input_override(self):
        event_merge = self.merge()
        event = {
            "pull_request": {
                "head": {"sha": self.source},
                "base": {"sha": self.base},
            }
        }
        for lane in ("source-head", "synthetic-merge"):
            with self.subTest(lane=lane):
                result = self.run_artifact_binding(
                    lane,
                    event=event,
                    github_sha=event_merge,
                    inputs={"base_sha": self.source},
                )
                self.assert_artifact_binding(result, lane)

    def test_artifact_called_push_uses_exact_predecessor_without_input(self):
        for lane in ("source-head", "synthetic-merge"):
            with self.subTest(lane=lane):
                result = self.run_artifact_binding(lane, event={"before": self.base})
                self.assert_artifact_binding(result, lane)

    def test_artifact_called_push_without_valid_predecessor_fails(self):
        for event in ({}, {"before": ""}, {"before": "0" * 40}):
            for lane in ("source-head", "synthetic-merge"):
                with self.subTest(event=event, lane=lane):
                    result = self.run_artifact_binding(lane, event=event)
                    self.assertNotEqual(result.returncode, 0)

    def test_artifact_distinct_commits_with_identical_trees_remain_valid(self):
        tree = self.git("rev-parse", f"{self.source}^{{tree}}")
        self.base = self.git(
            "commit-tree", tree, "-p", self.base, "-m", "equivalent target history"
        )
        self.assertNotEqual(self.base, self.source)
        for lane in ("source-head", "synthetic-merge"):
            with self.subTest(lane=lane):
                result = self.run_artifact_binding(lane, inputs={"base_sha": self.base})
                self.assert_artifact_binding(result, lane)

    def test_artifact_missing_equal_or_non_commit_base_fails(self):
        self.git("tag", "-a", "source-tag", "-m", "annotated", self.source)
        invalid_bases = [
            "",
            self.source,
            self.base[:8],
            "HEAD",
            "0" * 40,
            "f" * 40,
            self.git("rev-parse", "source-tag"),
            self.git("rev-parse", f"{self.base}^{{tree}}"),
        ]
        for base in invalid_bases:
            with self.subTest(base=base):
                result = self.run_artifact_binding(
                    "source-head", inputs={"base_sha": base}
                )
                self.assertNotEqual(result.returncode, 0)
                self.assertEqual(self.git("rev-parse", "HEAD"), self.source)

    def test_artifact_wrong_checkout_fails_before_qualification(self):
        result = self.run_artifact_binding(
            "source-head", inputs={"base_sha": self.base}, checkout=self.base
        )
        self.assertNotEqual(result.returncode, 0)

    def test_artifact_conflicting_merge_preserves_failure_and_source_checkout(self):
        self.git("checkout", "--detach", self.base)
        (self.root / "source").write_text("conflicting target")
        self.git("commit", "-qam", "conflicting target")
        self.base = self.git("rev-parse", "HEAD")
        conflict = subprocess.run(
            ["git", "merge-tree", "--write-tree", self.base, self.source],
            cwd=self.root,
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(conflict.returncode, 1)
        self.assertIn("CONFLICT", conflict.stdout + conflict.stderr)
        result = self.run_artifact_binding(
            "synthetic-merge", inputs={"base_sha": self.base}
        )
        self.assertEqual(result.returncode, conflict.returncode)
        self.assertEqual(self.git("rev-parse", "HEAD"), self.source)


if __name__ == "__main__":
    unittest.main()
