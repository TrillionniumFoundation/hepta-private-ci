import json
import os
import shutil
import subprocess
import sys
import tempfile
import textwrap
import unittest
from pathlib import Path
from unittest.mock import patch

from scripts.hepta_ci_candidate import candidate_plan

CANDIDATE_SCRIPT = Path(__file__).resolve().parents[1] / "hepta_ci_candidate.py"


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

    def merge(self, *, changed=False, reverse_parents=False, forged_tree=False):
        if changed:
            self.git("checkout", "-q", "--detach", self.base)
            (self.root / "base-only").write_text("combined tree")
            self.git("add", ".")
            self.git("commit", "-qm", "base advanced independently")
            self.base = self.git("rev-parse", "HEAD")
        tree = self.git("merge-tree", "--write-tree", self.base, self.source)
        if forged_tree:
            tree = self.git("rev-parse", f"{self.base}^{{tree}}")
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

    def test_matching_parents_cannot_certify_a_different_merge_tree(self):
        merge = self.merge(forged_tree=True)
        with self.assertRaisesRegex(ValueError, "canonical merge"):
            candidate_plan(
                source=self.source, tested=merge, base=self.base, lane="base-merge"
            )

    def test_local_graft_cannot_replace_the_canonical_merge_ancestry(self):
        self.merge(changed=True)
        source_tree = self.git("rev-parse", f"{self.source}^{{tree}}")
        merge = self.git(
            "commit-tree",
            source_tree,
            "-p",
            self.base,
            "-p",
            self.source,
            "-m",
            "forged source-only merge",
        )
        self.git("reset", "--hard", merge)
        graft = self.root / ".git/info/grafts"
        graft.write_text(f"{self.source} {self.base}\n")
        # Legacy grafts still affect merge-tree with replacement refs disabled.
        # The existing metadata reader must suppress both graph overrides.
        with self.assertRaisesRegex(ValueError, "canonical merge"):
            candidate_plan(
                source=self.source, tested=merge, base=self.base, lane="base-merge"
            )

    def test_unresolved_canonical_merge_cannot_certify_a_manual_tree(self):
        self.git("checkout", "-q", "--detach", self.base)
        (self.root / "source").write_text("conflicting base edit")
        self.git("commit", "-qam", "conflicting base")
        self.base = self.git("rev-parse", "HEAD")
        merge = self.git(
            "commit-tree",
            self.git("rev-parse", f"{self.source}^{{tree}}"),
            "-p",
            self.base,
            "-p",
            self.source,
            "-m",
            "unverified resolution",
        )
        self.git("reset", "--hard", merge)
        with self.assertRaises(subprocess.CalledProcessError):
            candidate_plan(
                source=self.source, tested=merge, base=self.base, lane="base-merge"
            )

    def test_dirty_hidden_and_untracked_sources_fail_without_modifying_index(self):
        for flag, undo in (
            ("--assume-unchanged", "--no-assume-unchanged"),
            ("--skip-worktree", "--no-skip-worktree"),
        ):
            with self.subTest(flag=flag):
                self.git("update-index", flag, "source")
                (self.root / "source").write_text("hidden change")
                index = (self.root / ".git/index").read_bytes()
                with self.assertRaisesRegex(ValueError, "dirty"):
                    candidate_plan(
                        source=self.source, tested=self.source, lane="source-head"
                    )
                self.assertEqual((self.root / ".git/index").read_bytes(), index)
                self.git("update-index", undo, "source")
                self.git("checkout", "--", "source")
        (self.root / "untracked").write_text("unreviewed input")
        with self.assertRaisesRegex(ValueError, "dirty"):
            candidate_plan(source=self.source, tested=self.source, lane="source-head")

    def pair_clone(self):
        # A sibling checkout keeps the primary source clean.
        pair = self.root.parent / (self.root.name + "-pair")
        self.git("clone", "-q", "--no-local", str(self.root), str(pair))
        self.addCleanup(shutil.rmtree, pair)
        return pair

    def test_explicit_repository_ignores_ambient_git_selectors(self):
        pair = self.pair_clone()
        (self.root / "source").write_text("dirty primary")
        with patch.dict(
            os.environ,
            {"GIT_DIR": str(self.root / ".git"), "GIT_WORK_TREE": str(self.root)},
        ):
            plan = candidate_plan(
                source=self.source,
                tested=self.source,
                lane="source-head",
                repository=pair,
            )
        self.assertEqual(plan["tested_sha"], self.source)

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
    """Run the workflow's real guards and helpers against local Git objects."""

    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.repo = self.root / "repo"
        self.repo.mkdir()
        self.git("init", "-q")
        self.git("config", "user.name", "Event Merge Test")
        self.git("config", "user.email", "event-merge@localhost")
        source_root = Path(__file__).resolve().parents[2]
        (self.repo / "scripts").mkdir()
        for name in ("hepta_ci_merge.py", "hepta_ci_history.py"):
            (self.repo / "scripts" / name).write_bytes(
                (source_root / "scripts" / name).read_bytes()
            )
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

        def ref(name, sha):
            return {"ref": "refs/" + name, "object": {"type": "commit", "sha": sha}}

        self.responses = {
            self.endpoint + "commits/" + self.event["sha"]: self.event,
            self.endpoint + "ref/pull/8589/head": ref("pull/8589/head", self.source),
            self.endpoint + "ref/heads/main": ref("heads/main", self.base),
            self.endpoint + "ref/pull/8589/merge": ref(
                "pull/8589/merge", self.event["sha"]
            ),
        }
        self.git("update-ref", "refs/heads/fixture-merge", self.event["sha"])
        self.git("checkout", "--detach", "-q", self.source)
        origin = self.root / "origin.git"
        subprocess.check_call(
            ["git", "clone", "--bare", "-q", str(self.repo), str(origin)]
        )
        self.git("remote", "add", "origin", str(origin))
        self.responses_path = self.root / "responses.json"
        self.trace = self.root / "trace.jsonl"
        self.env_path = self.root / "github-env"
        self.output_path = self.root / "github-output"
        self.record_path = (
            self.root / "runner/hepta-command-records/prospective-merge-identity.json"
        )
        self.bin = self.root / "bin"
        self.bin.mkdir()

        gh = self.bin / "gh"
        gh.write_text(
            f"#!{sys.executable}\n"
            "import json, os, sys\n"
            "from pathlib import Path\n"
            "if not ((len(sys.argv) == 3 and sys.argv[1] == 'api') or\n"
            "        (len(sys.argv) == 5 and sys.argv[1:4] == ['api', '--method', 'GET'])):\n"
            "    raise SystemExit(93)\n"
            "with Path(os.environ['FIXTURE_TRACE']).open('a') as f:\n"
            "    f.write(json.dumps(sys.argv[1:]) + '\\n')\n"
            "rows = json.loads(Path(os.environ['FIXTURE_RESPONSES']).read_text())\n"
            "if sys.argv[-1] not in rows: raise SystemExit(91)\n"
            "print(json.dumps(rows[sys.argv[-1]]))\n"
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
            BASE_REF="main",
            EVENT_MERGE_SHA=self.event["sha"],
            PR_NUMBER="8589",
            REPO="TrillionniumFoundation/hepta-private-ci",
            GH_TOKEN="",
            GIT_CONFIG_COUNT="0",
            PYTHONDONTWRITEBYTECODE="1",
            RUNNER_TEMP=str(self.root / "runner"),
            GITHUB_ENV=str(self.env_path),
            GITHUB_OUTPUT=str(self.output_path),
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
        self.responses[self.endpoint + "ref/pull/8589/merge"]["object"]["sha"] = record[
            "sha"
        ]
        self.git(
            "push",
            "--quiet",
            "origin",
            record["sha"] + ":refs/heads/fixture-" + record["sha"],
        )

    def assert_live_refusal(self, result, *, phase):
        self.assertEqual(result.returncode, 1, result.stdout + result.stderr)
        self.assertEqual(
            result.stderr,
            "prospective merge identity qualification failed: " + phase + "\n",
        )
        record = json.loads(self.record_path.read_text())
        self.assertEqual(record["phase"], phase)
        self.assertEqual(record["error_type"], "ValueError")
        self.assertFalse(record["exact_merge_identity_match"])
        self.assertFalse(record["native_tests_executed"])
        self.assertFalse(record["merge_authority"])
        self.assertEqual(self.env_path.read_text(), f"BASE_SHA={self.base}\n")
        self.assertFalse(self.output_path.exists())
        self.assertEqual(self.git("rev-parse", "HEAD"), self.source)
        self.assertEqual(self.git("status", "--porcelain"), "")
        return record

    def test_stale_declared_base_and_frozen_base_keep_exact_live_identity(self):
        for freeze_first in (False, True):
            with self.subTest(freeze_first=freeze_first):
                base = self.freeze_base() if freeze_first else self.declared_base
                result = self.run_step(self.live, BASE_SHA=base)
                self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
                record = json.loads(self.record_path.read_text())
                self.assertEqual(json.loads(result.stdout), record)
                self.assertTrue(record["exact_merge_identity_match"])
                self.assertEqual(record["phase"], "verified")
                self.assertEqual(record["event_base_sha"], base)
                self.assertEqual(record["base_sha"], self.base)
                self.assertEqual(record["base_refreshed"], not freeze_first)
                self.assertEqual(
                    record["github_merge_parents"], [self.base, self.source]
                )
                self.assertEqual(record["github_merge_tree"], self.tree)
                self.assertEqual(record["expected_tree"], self.tree)
                self.assertFalse(record["native_tests_executed"])
                self.assertFalse(record["merge_authority"])
                prefix = f"BASE_SHA={self.base}\n" if freeze_first else ""
                self.assertEqual(
                    self.env_path.read_text(),
                    prefix
                    + f"BASE_SHA={self.base}\n"
                    + f"HEPTA_CI_BASE_REFRESHED={str(not freeze_first).lower()}\n"
                    + f"GITHUB_PROSPECTIVE_MERGE_SHA={self.event['sha']}\n"
                    + f"GITHUB_PROSPECTIVE_MERGE_TREE={self.tree}\n",
                )
                self.assertEqual(
                    self.output_path.read_text(),
                    f"base_sha={self.base}\nexpected_tree={self.tree}\n",
                )
                self.assertEqual(self.git("rev-parse", "HEAD"), self.source)
                self.assertEqual(self.git("status", "--porcelain"), "")
                self.env_path.unlink()
                self.output_path.unlink()

    def test_stale_event_with_advanced_main_executes_the_rebuilt_candidate(self):
        self.freeze_base()
        self.git("checkout", "--detach", "-q", self.base)
        (self.repo / "later-only").write_text("new live main\n")
        self.git("add", ".")
        self.git("commit", "-qm", "main advances after event")
        live_base = self.git("rev-parse", "HEAD")
        self.git("push", "--quiet", "origin", live_base + ":refs/heads/later-main")
        self.git("checkout", "--detach", "-q", self.source)
        self.responses[self.endpoint + "ref/heads/main"]["object"]["sha"] = live_base
        result = self.run_step(self.live, BASE_SHA=self.base)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        record = json.loads(self.record_path.read_text())
        self.assertTrue(record["prospective_identity_verified"])
        self.assertFalse(record["exact_merge_identity_match"])
        self.assertEqual(record["github_merge_sha"], self.event["sha"])
        self.assertEqual(record["github_merge_parents"], [self.base, self.source])
        self.assertNotEqual(record["expected_tree"], self.tree)
        self.assertIn("HEPTA_CI_BASE_REFRESHED=true\n", self.env_path.read_text())
        source_root = Path(__file__).resolve().parents[2]
        action = (
            source_root / ".github/actions/hepta-synthetic-merge/action.yml"
        ).read_text()
        synthetic = textwrap.dedent(action.split("      run: |\n", 1)[1])
        result = self.run_step(
            synthetic,
            BASE_SHA=live_base,
            AUTHOR_NAME="Event Merge Test",
            AUTHOR_EMAIL="event-merge@localhost",
            MESSAGE="Synthetic merge",
        )
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        tested = self.git("rev-parse", "HEAD")
        self.assertEqual(
            self.git("show", "-s", "--format=%P", tested), live_base + " " + self.source
        )
        workflow = (
            source_root / ".github/workflows/hepta-architecture-convergence.yml"
        ).read_text()
        bind = self.step(workflow, "Bind tested identity")
        previous_env = self.env_path.read_text()
        refused = self.run_step(
            bind, CANDIDATE=tested, LANE="base-merge", EXPECTED_TREE=self.tree
        )
        self.assertNotEqual(refused.returncode, 0)
        self.assertEqual(self.env_path.read_text(), previous_env)
        accepted = self.run_step(
            bind,
            CANDIDATE=tested,
            LANE="base-merge",
            EXPECTED_TREE=record["expected_tree"],
        )
        self.assertEqual(accepted.returncode, 0, accepted.stdout + accepted.stderr)
        previous = Path.cwd()
        try:
            os.chdir(self.repo)
            plan = candidate_plan(
                source=self.source, tested=tested, base=live_base, lane="base-merge"
            )
        finally:
            os.chdir(previous)
        self.assertTrue(plan["native_execution_required"])
        self.assertFalse(plan["requires_source_head_success"])
        command_record = self.root / "refreshed-execution.json"
        probe = (
            "import unittest\nfrom pathlib import Path\n"
            "class FreshTree(unittest.TestCase):\n"
            " def test_frozen_source_and_new_main_are_both_present(self):\n"
            "  self.assertEqual(Path('source-only').read_text(), 'source\\n')\n"
            "  self.assertEqual(Path('later-only').read_text(), 'new live main\\n')\n"
            "unittest.main()\n"
        )
        execution = subprocess.run(
            [
                sys.executable,
                str(source_root / "scripts/hepta_ci_exec.py"),
                "--output",
                str(command_record),
                "--minimum-tests",
                "1",
                "--",
                sys.executable,
                "-c",
                probe,
            ],
            cwd=self.repo,
            env=dict(
                os.environ,
                SOURCE_SHA=self.source,
                TESTED_SHA=tested,
                BASE_SHA=live_base,
                HEPTA_CI_LANE="base-merge",
                PYTHONDONTWRITEBYTECODE="1",
            ),
            capture_output=True,
            text=True,
            timeout=15,
            check=False,
        )
        self.assertEqual(execution.returncode, 0, execution.stdout + execution.stderr)
        receipt = json.loads(command_record.read_text())
        self.assertEqual(receipt["status"], "passed")
        self.assertEqual(receipt["recomputed_merge_tree"], record["expected_tree"])
        self.assertEqual(receipt["before"]["parents"], [live_base, self.source])
        self.assertEqual(receipt["observed_passed_tests"], 1)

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
        for parents in (
            [self.declared_base, self.source],
            [self.base, self.declared_base],
            [self.source, self.base],
        ):
            with self.subTest(parents=parents):
                self.select_live(self.merge_record(self.tree, parents))
                result = self.run_step(self.live, BASE_SHA=self.base)
                record = self.assert_live_refusal(result, phase="live_references")
                self.assertEqual(record["github_merge_parents"], parents)
                self.assertEqual(record["base_sha"], self.base)
                self.assertEqual(record["source_sha"], self.source)
                self.assertNotIn("github_merge_tree", record)

    def test_live_tree_substitution_remains_a_refusal(self):
        self.freeze_base()
        tree = self.git("rev-parse", self.source + "^{tree}")
        self.select_live(self.merge_record(tree, [self.base, self.source]))
        result = self.run_step(self.live, BASE_SHA=self.base)
        record = self.assert_live_refusal(result, phase="deterministic_tree")
        self.assertEqual(record["github_merge_parents"], [self.base, self.source])
        self.assertEqual(record["github_merge_tree"], tree)
        self.assertEqual(record["expected_tree"], self.tree)
        self.assertNotEqual(record["github_merge_tree"], record["expected_tree"])

    def test_live_merge_parent_count_remains_required(self):
        self.freeze_base()
        self.select_live(self.merge_record(self.tree, [self.source]))
        result = self.run_step(self.live, BASE_SHA=self.base)
        record = self.assert_live_refusal(result, phase="live_references")
        self.assertNotIn("github_merge_parents", record)


if __name__ == "__main__":
    unittest.main()
