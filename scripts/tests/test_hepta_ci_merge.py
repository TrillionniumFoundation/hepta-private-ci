"""Real Git ancestry/tree tests; GitHub reads use explicit fixture responses."""

import copy
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

from scripts.hepta_ci_candidate import candidate_plan
from scripts.hepta_ci_merge import materialize_tree, qualify_merge

ROOT = Path(__file__).resolve().parents[2]


class ProspectiveMergeTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.parent = Path(self.temp.name)
        self.repo = self.parent / "repo"
        self.repo.mkdir()
        self.environment = patch.dict(
            os.environ, {"GH_TOKEN": "", "GIT_CONFIG_COUNT": "0"}
        )
        self.environment.start()
        self.addCleanup(self.environment.stop)
        self.git("init", "-q")
        self.git("config", "user.name", "Merge Fixture")
        self.git("config", "user.email", "merge@localhost")
        (self.repo / "base").write_text("event base\n")
        self.git("add", ".")
        self.git("commit", "-qm", "event base")
        self.base = self.git("rev-parse", "HEAD")
        (self.repo / "source").write_text("fixed candidate\n")
        self.git("add", ".")
        self.git("commit", "-qm", "source")
        self.source = self.git("rev-parse", "HEAD")
        self.git("checkout", "--detach", "-q", self.base)
        (self.repo / "base-only").write_text("new base behavior\n")
        self.git("add", ".")
        self.git("commit", "-qm", "base advance")
        self.advanced = self.git("rev-parse", "HEAD")
        self.git("checkout", "--detach", "-q", self.source)
        self.prepare_calls = []
        self.calls = []
        self.record = {}
        self.set_current_base(self.advanced)

    def git(self, *args):
        return subprocess.check_output(
            ["git", *args], cwd=self.repo, stderr=subprocess.PIPE, text=True
        ).strip()

    def set_current_base(self, base, *, tree=None, parents=None):
        self.current_base = base
        self.tree = tree or self.git("merge-tree", "--write-tree", base, self.source)
        parents = parents or [base, self.source]
        arguments = ["commit-tree", self.tree]
        for parent in parents:
            arguments.extend(["-p", parent])
        self.merge = self.git(*arguments, "-m", "prospective")
        prefix = "repos/example/repo/git/"

        def ref(name, sha):
            return {"ref": "refs/" + name, "object": {"type": "commit", "sha": sha}}

        self.responses = {
            prefix + "ref/pull/7/head": ref("pull/7/head", self.source),
            prefix + "ref/heads/main": ref("heads/main", base),
            prefix + "ref/pull/7/merge": ref("pull/7/merge", self.merge),
            prefix + "commits/" + self.merge: {
                "sha": self.merge,
                "parents": [{"sha": value} for value in parents],
                "tree": {"sha": self.tree},
            },
        }

    def read_api(self, path):
        self.calls.append(path)
        return copy.deepcopy(self.responses[path])

    def prepare(self, repository, commits, *, full_history):
        self.assertEqual(repository, self.repo)
        self.assertTrue(full_history)
        self.prepare_calls.append(commits)

    def qualify(self, **overrides):
        args = dict(
            repository_name="example/repo",
            pr_number=7,
            source=self.source,
            event_base=self.base,
            base_ref="main",
            record=self.record,
            read_api=self.read_api,
            prepare_history=self.prepare,
        )
        args.update(overrides)
        return qualify_merge(self.repo, **args)

    def test_unchanged_base_keeps_original_pair(self):
        self.set_current_base(self.base)
        result = self.qualify()
        self.assertFalse(result["base_refreshed"])
        self.assertEqual(result["base_sha"], self.base)
        self.assertEqual(result["github_merge_parents"], [self.base, self.source])
        self.assertTrue(result["exact_merge_identity_match"])
        self.assertFalse(result["native_tests_executed"])
        self.assertFalse(result["merge_authority"])

    def test_fast_forward_freezes_new_base_and_requires_new_tree_tests(self):
        result = self.qualify()
        self.assertTrue(result["base_refreshed"])
        self.assertEqual(result["event_base_sha"], self.base)
        self.assertEqual(result["base_sha"], self.advanced)
        self.assertEqual(result["expected_tree"], self.tree)
        self.assertIn(self.advanced, self.prepare_calls[0])
        self.git("checkout", "--detach", "-q", self.merge)
        previous = Path.cwd()
        try:
            os.chdir(self.repo)
            plan = candidate_plan(
                source=self.source,
                tested=self.merge,
                base=self.advanced,
                lane="base-merge",
            )
        finally:
            os.chdir(previous)
        self.assertTrue(plan["native_execution_required"])
        self.assertFalse(plan["requires_source_head_success"])
        self.assertEqual((self.repo / "base-only").read_text(), "new base behavior\n")

    def test_source_movement_requires_a_new_event_before_fetch(self):
        self.responses["repos/example/repo/git/ref/pull/7/head"]["object"]["sha"] = (
            self.advanced
        )
        with self.assertRaisesRegex(ValueError, "source advanced"):
            self.qualify()
        self.assertEqual(self.prepare_calls, [])
        self.assertFalse(self.record["exact_merge_identity_match"])

    def test_stale_immutable_event_refreshes_new_tree_without_reusing_old_tests(self):
        self.set_current_base(self.base)
        event_merge, event_tree = self.merge, self.tree
        self.responses["repos/example/repo/git/ref/heads/main"]["object"]["sha"] = (
            self.advanced
        )
        result = self.qualify(event_merge=event_merge)
        self.assertTrue(result["prospective_identity_verified"])
        self.assertFalse(result["exact_merge_identity_match"])
        self.assertTrue(result["refresh_from_event_merge"])
        self.assertTrue(result["base_refreshed"])
        self.assertEqual(result["github_merge_sha"], event_merge)
        self.assertEqual(result["github_merge_tree"], event_tree)
        self.assertEqual(result["github_merge_parents"], [self.base, self.source])
        self.assertEqual(result["github_merge_expected_tree"], event_tree)
        self.assertNotEqual(result["expected_tree"], event_tree)
        self.assertEqual(
            result["live_references_before"], result["live_references_after"]
        )
        self.assertFalse(result["native_tests_executed"])
        self.assertFalse(result["merge_authority"])
        self.assertEqual(self.git("rev-parse", "HEAD"), self.source)
        candidate = self.git(
            "commit-tree",
            result["expected_tree"],
            "-p",
            self.advanced,
            "-p",
            self.source,
            "-m",
            "refreshed candidate",
        )
        self.git("checkout", "--detach", "-q", candidate)
        previous = Path.cwd()
        try:
            os.chdir(self.repo)
            plan = candidate_plan(
                source=self.source,
                tested=candidate,
                base=self.advanced,
                lane="base-merge",
            )
        finally:
            os.chdir(previous)
        self.assertTrue(plan["native_execution_required"])
        self.assertFalse(plan["requires_source_head_success"])
        self.assertEqual((self.repo / "base-only").read_text(), "new base behavior\n")

    def test_stale_non_event_merge_is_not_an_implicit_refresh_fallback(self):
        self.set_current_base(self.base)
        self.responses["repos/example/repo/git/ref/heads/main"]["object"]["sha"] = (
            self.advanced
        )
        with self.assertRaisesRegex(ValueError, "merge parents differ"):
            self.qualify(event_merge=self.source)
        self.assertEqual(self.prepare_calls, [])

    def test_stale_event_does_not_admit_a_rewound_live_base(self):
        self.responses["repos/example/repo/git/ref/heads/main"]["object"]["sha"] = (
            self.base
        )
        with self.assertRaisesRegex(ValueError, "not a fast-forward"):
            self.qualify(event_base=self.advanced, event_merge=self.merge)
        self.assertFalse(self.record["prospective_identity_verified"])

    def test_stale_event_tree_still_requires_its_original_deterministic_merge(self):
        self.set_current_base(
            self.base, tree=self.git("rev-parse", self.advanced + "^{tree}")
        )
        self.responses["repos/example/repo/git/ref/heads/main"]["object"]["sha"] = (
            self.advanced
        )
        with self.assertRaisesRegex(ValueError, "deterministic merge"):
            self.qualify(event_merge=self.merge)
        self.assertFalse(self.record["prospective_identity_verified"])

    def test_source_base_or_merge_movement_during_preparation_is_rejected(self):
        for path, changed in (
            ("ref/pull/7/head", self.advanced),
            ("ref/heads/main", self.base),
            ("ref/pull/7/merge", self.source),
        ):
            with self.subTest(path=path):
                self.set_current_base(self.advanced)

                def move(repository, commits, *, full_history):
                    self.prepare(repository, commits, full_history=full_history)
                    self.responses["repos/example/repo/git/" + path]["object"][
                        "sha"
                    ] = changed

                with self.assertRaisesRegex(ValueError, "live references changed"):
                    self.qualify(prepare_history=move)
                self.assertEqual(self.record["phase"], "live_references_recheck")
                self.assertFalse(self.record["prospective_identity_verified"])
                self.assertNotEqual(
                    self.record["live_references_before"],
                    self.record["live_references_after"],
                )

    def test_conflicting_refreshed_tree_is_not_replaced_by_the_stale_event_tree(self):
        (self.repo / "base").write_text("source-side change\n")
        self.git("commit", "-qam", "conflicting source")
        self.source = self.git("rev-parse", "HEAD")
        self.git("checkout", "--detach", "-q", self.base)
        (self.repo / "base").write_text("live-base change\n")
        self.git("commit", "-qam", "conflicting live base")
        advanced = self.git("rev-parse", "HEAD")
        self.git("checkout", "--detach", "-q", self.source)
        self.set_current_base(self.base)
        self.responses["repos/example/repo/git/ref/heads/main"]["object"]["sha"] = (
            advanced
        )
        with self.assertRaises(subprocess.CalledProcessError):
            self.qualify(event_merge=self.merge)
        self.assertEqual(self.record["phase"], "deterministic_tree")
        self.assertFalse(self.record["prospective_identity_verified"])

    def test_snapshot_race_cannot_mix_new_base_with_old_merge(self):
        self.responses["repos/example/repo/git/ref/heads/main"]["object"]["sha"] = (
            self.base
        )
        with self.assertRaisesRegex(ValueError, "merge parents differ"):
            self.qualify()
        self.assertEqual(self.prepare_calls, [])

    def test_rewound_base_is_rejected(self):
        self.set_current_base(self.base)
        with self.assertRaisesRegex(ValueError, "not a fast-forward"):
            self.qualify(event_base=self.advanced)

    def test_wrong_parent_order_is_rejected(self):
        self.set_current_base(self.advanced, parents=[self.source, self.advanced])
        with self.assertRaisesRegex(ValueError, "merge parents differ"):
            self.qualify()

    def test_single_parent_cannot_be_a_prospective_merge(self):
        self.set_current_base(self.advanced, parents=[self.source])
        with self.assertRaisesRegex(ValueError, "exactly two"):
            self.qualify()

    def test_forged_api_tree_is_rejected_against_git_object(self):
        self.responses["repos/example/repo/git/commits/" + self.merge]["tree"][
            "sha"
        ] = self.git("rev-parse", self.source + "^{tree}")
        with self.assertRaisesRegex(ValueError, "fetched merge tree differs"):
            self.qualify()

    def test_real_commit_with_wrong_merge_content_is_rejected(self):
        self.set_current_base(
            self.advanced, tree=self.git("rev-parse", self.source + "^{tree}")
        )
        with self.assertRaisesRegex(ValueError, "deterministic merge"):
            self.qualify()

    def test_ref_name_and_object_type_are_checked(self):
        path = "repos/example/repo/git/ref/heads/main"
        for key, value in (
            ("ref", "refs/heads/another"),
            ("object", {"type": "tag", "sha": self.advanced}),
        ):
            with self.subTest(key=key):
                old = self.responses[path][key]
                self.responses[path][key] = value
                with self.assertRaises(ValueError):
                    self.qualify()
                self.responses[path][key] = old

    def test_malformed_inputs_fail_before_network(self):
        for overrides in (
            {"source": "HEAD"},
            {"event_base": "f" * 39},
            {"event_merge": "HEAD"},
            {"pr_number": True},
            {"repository_name": "../repo/path"},
            {"base_ref": "main\nother"},
        ):
            with self.subTest(overrides=overrides):
                with self.assertRaises((ValueError, subprocess.CalledProcessError)):
                    self.qualify(**overrides)
        self.assertEqual(self.calls, [])

    def test_dirty_source_cannot_qualify(self):
        (self.repo / "source").write_text("unreviewed change")
        with self.assertRaisesRegex(ValueError, "tracked changes"):
            self.qualify()
        self.assertEqual(self.calls, [])

    def test_mutation_during_history_preparation_is_rejected(self):
        def mutate(*args, **kwargs):
            (self.repo / "source").write_text("changed during admission")

        with self.assertRaisesRegex(ValueError, "source changed"):
            self.qualify(prepare_history=mutate)

    def test_history_failure_is_not_an_empty_diff_or_a_pass(self):
        def fail(*args, **kwargs):
            raise subprocess.CalledProcessError(128, ["git", "fetch"])

        with self.assertRaises(subprocess.CalledProcessError):
            self.qualify(prepare_history=fail)
        self.assertFalse(self.record["exact_merge_identity_match"])

    def prepare_origin(self):
        self.git("update-ref", "refs/heads/main", self.advanced)
        self.git("update-ref", "refs/heads/fixture-merge", self.merge)
        origin = self.parent / "origin.git"
        subprocess.check_call(
            ["git", "clone", "--bare", "-q", str(self.repo), str(origin)]
        )
        self.git("remote", "add", "origin", str(origin))
        return origin

    def test_missing_tree_blob_is_fetched_without_shallowing_history(self):
        self.prepare_origin()
        sha = self.git("rev-parse", self.advanced + ":base-only")
        path = self.repo / ".git/objects" / sha[:2] / sha[2:]
        self.assertTrue(path.is_file())
        path.unlink()
        result = materialize_tree(self.repo, self.tree, dict(os.environ))
        self.assertEqual(result["missing_blobs_fetched"], 1)
        self.assertEqual(self.git("cat-file", "-p", sha), "new base behavior")
        self.assertEqual(self.git("rev-parse", "--is-shallow-repository"), "false")
        self.assertEqual(self.git("rev-parse", "HEAD"), self.source)

    def run_cli(
        self, *, bad_source=False, optimized=False, event_merge=None, api_sequences=None
    ):
        self.prepare_origin()
        if bad_source:
            self.responses["repos/example/repo/git/ref/pull/7/head"]["object"][
                "sha"
            ] = self.advanced
        fixture = self.parent / "api.json"
        fixture.write_text(
            json.dumps({"responses": self.responses, "sequences": api_sequences or {}})
        )
        binary = self.parent / "bin"
        binary.mkdir()
        gh = binary / "gh"
        gh.write_text(
            f"#!{sys.executable}\n"
            "import json,os,sys\n"
            "if len(sys.argv) != 5 or sys.argv[1:4] != ['api','--method','GET']:\n"
            "    raise SystemExit(93)\n"
            "with open(os.environ['MERGE_API_FIXTURE']) as stream:\n"
            "    data=json.load(stream)\n"
            "path=sys.argv[4]\n"
            "if path in data['sequences']:\n"
            "    if not data['sequences'][path]:\n"
            "        raise SystemExit(94)\n"
            "    result=data['sequences'][path].pop(0)\n"
            "    with open(os.environ['MERGE_API_FIXTURE'],'w') as stream:\n"
            "        json.dump(data,stream)\n"
            "else:\n"
            "    result=data['responses'][path]\n"
            "print(json.dumps(result))\n"
        )
        gh.chmod(0o700)
        record = self.parent / "record.json"
        env_file = self.parent / "github-env"
        out_file = self.parent / "github-output"
        env_file.write_text("sentinel=retained\n")
        out_file.write_text("sentinel=retained\n")
        command = [sys.executable, "-B"]
        if optimized:
            command.append("-O")
        command += [
            str(ROOT / "scripts/hepta_ci_merge.py"),
            "--repository",
            "example/repo",
            "--pr-number",
            "7",
            "--source",
            self.source,
            "--event-base",
            self.base,
            "--base-ref",
            "main",
            "--record",
            str(record),
            "--github-env",
            str(env_file),
            "--github-output",
            str(out_file),
        ]
        if event_merge is not None:
            command += ["--event-merge", event_merge]
        env = dict(
            os.environ,
            GH_TOKEN="",
            GIT_CONFIG_COUNT="0",
            GITHUB_REPOSITORY="example/repo",
            MERGE_API_FIXTURE=str(fixture),
            PYTHONDONTWRITEBYTECODE="1",
            PATH=str(binary) + os.pathsep + os.environ["PATH"],
        )
        result = subprocess.run(
            command,
            cwd=self.repo,
            env=env,
            capture_output=True,
            text=True,
            timeout=30,
            check=False,
        )
        return (
            result,
            json.loads(record.read_text()),
            env_file.read_text(),
            out_file.read_text(),
        )

    def test_cli_fetches_and_publishes_only_verified_new_inputs(self):
        result, record, env, output = self.run_cli()
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertTrue(record["exact_merge_identity_match"])
        self.assertEqual(record["event_base_sha"], self.base)
        self.assertEqual(record["base_sha"], self.advanced)
        self.assertIn("BASE_SHA=" + self.advanced + "\n", env)
        self.assertIn("HEPTA_CI_BASE_REFRESHED=true\n", env)
        self.assertIn("base_sha=" + self.advanced + "\n", output)
        self.assertEqual(self.git("status", "--porcelain"), "")

    def test_cli_failure_keeps_diagnostic_and_does_not_publish_environment(self):
        result, record, env, output = self.run_cli(bad_source=True)
        self.assertNotEqual(result.returncode, 0)
        self.assertFalse(record["exact_merge_identity_match"])
        self.assertFalse(record["merge_authority"])
        self.assertEqual(record["phase"], "live_references")
        self.assertEqual(env, "sentinel=retained\n")
        self.assertEqual(output, "sentinel=retained\n")

    def test_cli_preserves_stale_github_evidence_and_exports_only_the_new_candidate_tree(
        self,
    ):
        self.set_current_base(self.base)
        stale_tree = self.tree
        self.responses["repos/example/repo/git/ref/heads/main"]["object"]["sha"] = (
            self.advanced
        )
        result, record, env, output = self.run_cli(event_merge=self.merge)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertTrue(record["prospective_identity_verified"])
        self.assertFalse(record["exact_merge_identity_match"])
        self.assertIn("BASE_SHA=" + self.advanced + "\n", env)
        self.assertIn("HEPTA_CI_BASE_REFRESHED=true\n", env)
        self.assertIn("GITHUB_PROSPECTIVE_MERGE_TREE=" + stale_tree + "\n", env)
        self.assertIn("expected_tree=" + record["expected_tree"] + "\n", output)
        self.assertNotEqual(record["expected_tree"], stale_tree)
        self.assertEqual(self.git("status", "--porcelain"), "")

    def test_optimized_python_still_rejects_changed_source(self):
        result, record, env, output = self.run_cli(bad_source=True, optimized=True)
        self.assertNotEqual(result.returncode, 0)
        self.assertFalse(record["exact_merge_identity_match"])
        self.assertEqual(env, "sentinel=retained\n")
        self.assertEqual(output, "sentinel=retained\n")

    def advance_base(self, base, name, *, conflict=False):
        self.git("checkout", "--detach", "-q", base)
        path = self.repo / ("base" if conflict else name)
        path.write_text(name + "\n")
        self.git("add", ".")
        self.git("commit", "-qm", name)
        result = self.git("rev-parse", "HEAD")
        self.git("checkout", "--detach", "-q", self.source)
        return result

    def ref_sequence(self, path, values):
        reference = self.responses["repos/example/repo/git/" + path]
        return [
            {**reference, "object": {"type": "commit", "sha": value}}
            for value in values
        ]

    def test_cli_requalifies_moving_base_and_retains_failed_tree(self):
        newer = self.advance_base(self.advanced, "later-base")
        self.set_current_base(self.base)
        event_merge = self.merge
        result, record, env, output = self.run_cli(
            event_merge=event_merge,
            api_sequences={
                "repos/example/repo/git/ref/heads/main": self.ref_sequence(
                    "ref/heads/main", [self.advanced, newer, newer, newer]
                )
            },
        )
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertEqual(record["qualification_attempt_count"], 2)
        self.assertTrue(record["prospective_identity_verified"])
        self.assertEqual(record["event_base_sha"], self.base)
        self.assertEqual(record["event_merge_sha"], event_merge)
        self.assertEqual(record["base_sha"], newer)
        self.assertEqual(
            record["live_references_before"], record["live_references_after"]
        )
        self.assertEqual(
            record["expected_tree"],
            self.git("merge-tree", "--write-tree", newer, self.source),
        )
        failed = record["failed_qualification_attempts"][0]
        self.assertFalse(failed["identity_record"]["prospective_identity_verified"])
        self.assertNotEqual(
            failed["identity_record"]["expected_tree"], record["expected_tree"]
        )
        receipt = json.loads((self.parent / failed["receipt"]).read_text())
        self.assertEqual(receipt["evidence_type"], "diagnostic_only")
        self.assertEqual(receipt["identity_record"], failed["identity_record"])
        self.assertFalse(receipt["native_tests_executed"])
        self.assertEqual(
            [line for line in env.splitlines() if line.startswith("BASE_SHA=")],
            ["BASE_SHA=" + newer],
        )
        self.assertIn("expected_tree=" + record["expected_tree"] + "\n", output)
        self.assertNotIn(failed["identity_record"]["expected_tree"], output)

    def test_cli_source_movement_does_not_retry_even_when_base_moves(self):
        result, record, env, output = self.run_cli(
            api_sequences={
                "repos/example/repo/git/ref/pull/7/head": self.ref_sequence(
                    "ref/pull/7/head", [self.source, self.advanced]
                ),
                "repos/example/repo/git/ref/heads/main": self.ref_sequence(
                    "ref/heads/main", [self.advanced, self.base]
                ),
            }
        )
        self.assertNotEqual(result.returncode, 0)
        self.assertEqual(record["qualification_attempt_count"], 1)
        self.assertFalse(record["prospective_identity_verified"])
        self.assertEqual(env, "sentinel=retained\n")
        self.assertEqual(output, "sentinel=retained\n")

    def test_cli_merge_only_movement_does_not_retry(self):
        result, record, env, output = self.run_cli(
            api_sequences={
                "repos/example/repo/git/ref/pull/7/merge": self.ref_sequence(
                    "ref/pull/7/merge", [self.merge, self.source]
                )
            }
        )
        self.assertNotEqual(result.returncode, 0)
        self.assertEqual(record["qualification_attempt_count"], 1)
        self.assertFalse(record["prospective_identity_verified"])
        self.assertEqual(env, "sentinel=retained\n")
        self.assertEqual(output, "sentinel=retained\n")

    def test_cli_rejects_base_rewind_across_attempts(self):
        self.set_current_base(self.base)
        result, record, env, output = self.run_cli(
            event_merge=self.merge,
            api_sequences={
                "repos/example/repo/git/ref/heads/main": self.ref_sequence(
                    "ref/heads/main", [self.advanced, self.base, self.base]
                )
            },
        )
        self.assertNotEqual(result.returncode, 0)
        self.assertEqual(record["qualification_attempt_count"], 2)
        self.assertEqual(record["phase"], "history")
        self.assertFalse(record["prospective_identity_verified"])
        self.assertEqual(env, "sentinel=retained\n")
        self.assertEqual(output, "sentinel=retained\n")

    def test_cli_bounds_requalification_and_preserves_every_failure(self):
        bases = [self.advanced]
        for index in range(3):
            bases.append(self.advance_base(bases[-1], f"advance-{index}"))
        self.set_current_base(self.base)
        result, record, env, output = self.run_cli(
            event_merge=self.merge,
            api_sequences={
                "repos/example/repo/git/ref/heads/main": self.ref_sequence(
                    "ref/heads/main",
                    [bases[0], bases[1], bases[1], bases[2], bases[2], bases[3]],
                )
            },
        )
        self.assertNotEqual(result.returncode, 0)
        self.assertEqual(record["qualification_attempt_count"], 3)
        self.assertFalse(record["prospective_identity_verified"])
        self.assertEqual(len(record["failed_qualification_attempts"]), 3)
        for attempt in record["failed_qualification_attempts"]:
            receipt = json.loads((self.parent / attempt["receipt"]).read_text())
            self.assertEqual(receipt["identity_record"], attempt["identity_record"])
            self.assertFalse(
                receipt["identity_record"]["prospective_identity_verified"]
            )
            self.assertFalse(receipt["native_tests_executed"])
        self.assertEqual(env, "sentinel=retained\n")
        self.assertEqual(output, "sentinel=retained\n")

    def test_cli_retry_rejects_new_conflict_without_reusing_previous_tree(self):
        (self.repo / "base").write_text("source-side change\n")
        self.git("commit", "-qam", "conflicting source")
        self.source = self.git("rev-parse", "HEAD")
        conflicting = self.advance_base(
            self.advanced, "later-conflicting-base", conflict=True
        )
        self.set_current_base(self.base)
        result, record, env, output = self.run_cli(
            event_merge=self.merge,
            api_sequences={
                "repos/example/repo/git/ref/heads/main": self.ref_sequence(
                    "ref/heads/main", [self.advanced, conflicting, conflicting]
                )
            },
        )
        self.assertNotEqual(result.returncode, 0)
        self.assertEqual(record["qualification_attempt_count"], 2)
        self.assertEqual(record["phase"], "deterministic_tree")
        self.assertFalse(record["prospective_identity_verified"])
        self.assertNotIn("expected_tree", record)
        self.assertIn(
            "expected_tree",
            record["failed_qualification_attempts"][0]["identity_record"],
        )
        self.assertEqual(env, "sentinel=retained\n")
        self.assertEqual(output, "sentinel=retained\n")

    def test_workflow_keeps_both_lanes_and_full_scope_for_refreshed_base(self):
        workflow = (
            ROOT / ".github/workflows/hepta-architecture-convergence.yml"
        ).read_text()
        self.assertIn('"source-head","base-merge"', workflow)
        self.assertIn(
            "base-sha: ${{ steps.merge_identity.outputs.base_sha }}", workflow
        )
        self.assertIn("env.HEPTA_CI_BASE_REFRESHED == 'true'", workflow)
        self.assertIn('test "$RESULT" = success', workflow)
        self.assertIn("permissions:\n  contents: read", workflow)
        self.assertNotIn("continue-on-error", workflow)
        self.assertNotIn("pull_request_target", workflow)


if __name__ == "__main__":
    unittest.main()
