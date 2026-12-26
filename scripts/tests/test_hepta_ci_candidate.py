import json
import os
import subprocess
import sys
import tempfile
import textwrap
import unittest
from pathlib import Path
from unittest.mock import patch

from scripts.hepta_ci_candidate import candidate_plan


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
            (self.root / "base-only").write_text("combined tree")
            self.git("add", ".")
        tree = self.git("write-tree")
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


class EventMergeWorkflowTests(unittest.TestCase):
    """Run the Ubuntu workflow's Bash/jq guards against real local Git objects."""

    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.repo = self.root / "repo"
        self.repo.mkdir()
        self.git("init", "-q")
        self.git("config", "user.name", "Event Merge Test")
        self.git("config", "user.email", "event-merge@localhost")
        (self.repo / "common").write_text("base\n")
        self.git("add", ".")
        self.git("commit", "-qm", "base")
        self.declared_base = self.git("rev-parse", "HEAD")
        (self.repo / "source-only").write_text("source\n")
        self.git("add", ".")
        self.git("commit", "-qm", "source")
        self.source = self.git("rev-parse", "HEAD")
        self.git("checkout", "-qb", "new-base", self.declared_base)
        (self.repo / "base-only").write_text("base update\n")
        self.git("add", ".")
        self.git("commit", "-qm", "base update")
        self.base = self.git("rev-parse", "HEAD")
        self.tree = self.git("merge-tree", "--write-tree", self.base, self.source)
        self.event = self.merge_record(self.tree, [self.base, self.source])
        self.endpoint = "repos/TrillionniumFoundation/hepta-private-ci/git/"
        self.responses = {
            self.endpoint + "commits/" + self.event["sha"]: self.event,
            self.endpoint + "ref/pull/8589/merge": {
                "object": {"sha": self.event["sha"]}
            },
        }
        self.responses_path = self.root / "responses.json"
        self.trace = self.root / "trace.jsonl"
        self.env_path = self.root / "github-env"
        self.bin = self.root / "bin"
        self.bin.mkdir()

        gh = self.bin / "gh"
        gh.write_text(
            f"#!{sys.executable}\n"
            "import json, os, sys\n"
            "from pathlib import Path\n"
            "assert len(sys.argv) == 3 and sys.argv[1] == 'api'\n"
            "with Path(os.environ['FIXTURE_TRACE']).open('a') as f:\n"
            "    f.write(json.dumps(sys.argv[1:]) + '\\n')\n"
            "rows = json.loads(Path(os.environ['FIXTURE_RESPONSES']).read_text())\n"
            "if sys.argv[2] not in rows: raise SystemExit(91)\n"
            "print(json.dumps(rows[sys.argv[2]]))\n"
        )
        gh.chmod(0o700)
        workflow = (
            Path(__file__).resolve().parents[2]
            / ".github/workflows/hepta-architecture-convergence.yml"
        ).read_text()
        self.freeze = self.step(
            workflow, "Freeze pull-request base from the exact event merge"
        )
        self.live = self.step(
            workflow, "Verify GitHub prospective merge ref matches this exact candidate"
        )

    def git(self, *args):
        return subprocess.check_output(
            ["git", "--no-replace-objects", *args],
            cwd=self.repo,
            stderr=subprocess.PIPE,
            text=True,
        ).strip()

    def merge_record(self, tree, parents):
        args = ["commit-tree", tree]
        for parent in parents:
            args.extend(["-p", parent])
        sha = self.git(*args, "-m", "fixture merge")
        return {
            "sha": sha,
            "tree": {"sha": tree},
            "parents": [{"sha": parent} for parent in parents],
        }

    def step(self, workflow, name):
        block = workflow.split("      - name: " + name + "\n", 1)[1]
        block = block.split("\n      - ", 1)[0]
        return textwrap.dedent(block.split("        run: |\n", 1)[1])

    def run_step(self, script, **overrides):
        self.responses_path.write_text(json.dumps(self.responses))
        env = dict(
            os.environ,
            SOURCE_SHA=self.source,
            BASE_SHA=self.declared_base,
            EVENT_MERGE_SHA=self.event["sha"],
            PR_NUMBER="8589",
            REPO="TrillionniumFoundation/hepta-private-ci",
            GH_TOKEN="fixture-only",
            RUNNER_TEMP=str(self.root / "runner"),
            GITHUB_ENV=str(self.env_path),
            FIXTURE_TRACE=str(self.trace),
            FIXTURE_RESPONSES=str(self.responses_path),
            PATH=str(self.bin) + os.pathsep + os.environ["PATH"],
        )
        env.update(overrides)
        return subprocess.run(
            ["bash", "-c", script],
            cwd=self.repo,
            env=env,
            capture_output=True,
            text=True,
            timeout=15,
            check=False,
        )

    def freeze_base(self):
        result = self.run_step(self.freeze)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertEqual(self.env_path.read_text(), f"BASE_SHA={self.base}\n")
        return self.base

    def select_live(self, record):
        self.responses[self.endpoint + "commits/" + record["sha"]] = record
        self.responses[self.endpoint + "ref/pull/8589/merge"] = {
            "object": {"sha": record["sha"]}
        }

    def test_stale_declared_base_is_resolved_before_the_original_strict_gate(self):
        original = self.run_step(self.live)
        self.assertNotEqual(original.returncode, 0)
        self.assertIn("Architecture base SHA drift", original.stdout)
        result = self.run_step(self.live, BASE_SHA=self.freeze_base())
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        log = self.root / "runner/hepta-command-records/prospective-merge-identity.txt"
        self.assertIn("exact_merge_identity_match=true\n", log.read_text())

    def test_event_parent_population_and_source_identity_are_required(self):
        for parents in (
            [self.base],
            [self.base, self.source, self.declared_base],
            [self.source, self.base],
            [self.base, self.declared_base],
        ):
            with self.subTest(parents=parents):
                record = dict(self.event, parents=[{"sha": value} for value in parents])
                self.responses[self.endpoint + "commits/" + self.event["sha"]] = record
                result = self.run_step(self.freeze)
                self.assertNotEqual(result.returncode, 0)
                self.assertFalse(self.env_path.exists())

    def test_event_response_sha_and_base_are_checked(self):
        for record in (
            dict(self.event, sha=self.source),
            dict(self.event, parents=[{"sha": "main"}, {"sha": self.source}]),
        ):
            with self.subTest(record=record):
                self.responses[self.endpoint + "commits/" + self.event["sha"]] = record
                result = self.run_step(self.freeze)
                self.assertNotEqual(result.returncode, 0)
                self.assertFalse(self.env_path.exists())

    def test_invalid_event_or_source_identity_fails_before_api(self):
        for overrides in (
            {"EVENT_MERGE_SHA": "refs/pull/8589/merge"},
            {"SOURCE_SHA": "main"},
        ):
            with self.subTest(overrides=overrides):
                result = self.run_step(self.freeze, **overrides)
                self.assertNotEqual(result.returncode, 0)
                self.assertFalse(self.trace.exists())
                self.assertFalse(self.env_path.exists())

    def test_missing_event_commit_has_no_live_ref_fallback(self):
        unknown = "f" * 40
        result = self.run_step(self.freeze, EVENT_MERGE_SHA=unknown)
        self.assertNotEqual(result.returncode, 0)
        self.assertEqual(
            [json.loads(line) for line in self.trace.read_text().splitlines()],
            [["api", self.endpoint + "commits/" + unknown]],
        )
        self.assertFalse(self.env_path.exists())

    def test_live_base_and_source_drift_remain_refusals(self):
        self.freeze_base()
        for parents, diagnostic in (
            ([self.declared_base, self.source], "Architecture base SHA drift"),
            ([self.base, self.declared_base], "Architecture source SHA drift"),
        ):
            with self.subTest(parents=parents):
                self.select_live(self.merge_record(self.tree, parents))
                result = self.run_step(self.live, BASE_SHA=self.base)
                self.assertNotEqual(result.returncode, 0)
                self.assertIn(diagnostic, result.stdout)
                self.assertEqual(self.env_path.read_text(), f"BASE_SHA={self.base}\n")

    def test_live_tree_substitution_remains_a_refusal(self):
        self.freeze_base()
        tree = self.git("rev-parse", self.source + "^{tree}")
        self.select_live(self.merge_record(tree, [self.base, self.source]))
        result = self.run_step(self.live, BASE_SHA=self.base)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("Architecture merge tree mismatch", result.stdout)
        self.assertEqual(self.env_path.read_text(), f"BASE_SHA={self.base}\n")

    def test_live_merge_parent_count_remains_required(self):
        self.freeze_base()
        self.select_live(self.merge_record(self.tree, [self.source]))
        result = self.run_step(self.live, BASE_SHA=self.base)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("Architecture merge-ref parent mismatch", result.stdout)
        self.assertEqual(self.env_path.read_text(), f"BASE_SHA={self.base}\n")


if __name__ == "__main__":
    unittest.main()
