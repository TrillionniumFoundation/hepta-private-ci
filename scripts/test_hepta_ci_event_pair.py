"""Behavior controls for a frozen event pair and an independently checked platform object."""

from contextlib import redirect_stdout
from copy import deepcopy
import io
import json
import os
import subprocess
import textwrap
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from scripts import hepta_ci_event_pair as pair
from scripts import test_hepta_ci_merge_identity as fixtures


class EventPairTests(unittest.TestCase):
    git = fixtures.DocumentationEventIdentityTests.git
    merge = fixtures.DocumentationEventIdentityTests.merge
    changed_paths = fixtures.DocumentationEventIdentityTests.changed_paths

    @classmethod
    def setUpClass(cls):
        fixtures.DocumentationEventIdentityTests.setUpClass()
        cls.docs = fixtures.DocumentationEventIdentityTests.docs

    def setUp(self):
        fixtures.DocumentationEventIdentityTests.setUp(self)
        self.event["pull_request"]["base"]["ref"] = "main"
        self.candidate = self.merge("frozen event-pair candidate")
        self.git("checkout", "-q", "--detach", self.base)
        (self.root / "later.txt").write_text("later main\n")
        self.git("add", "later.txt")
        self.git("commit", "-qm", "later main")
        self.later = self.git("rev-parse", "HEAD")
        self.later_tree = self.git(
            "merge-tree", "--write-tree", self.later, self.source
        )
        self.platform = self.merge(
            "platform later-base merge",
            parents=[self.later, self.source],
            tree=self.later_tree,
        )
        self.git("checkout", "-q", "--detach", self.candidate)

    def verify(self, **overrides):
        values = dict(
            event_sha=self.platform,
            base=self.base,
            source=self.source,
            candidate_sha=self.candidate,
            candidate_tree=self.tree,
            run_git=self.git,
        )
        return pair.verify_pair_candidate(**{**values, **overrides})

    def test_same_base_and_later_base_keep_distinct_exact_identities(self):
        self.git("update-ref", "refs/pull/8906/merge", self.seed)
        current = self.verify(event_sha=self.event_sha)
        self.assertEqual(current["platform_base_relation"], "same_base")
        self.assertTrue(current["platform_matches_event_pair"])
        later = self.verify()
        self.assertEqual(later["candidate"]["sha"], self.candidate)
        self.assertEqual(
            later["candidate"]["parents"], [{"sha": self.base}, {"sha": self.source}]
        )
        self.assertEqual(later["candidate"]["tree"], {"sha": self.tree})
        self.assertEqual(later["platform_merge"]["tree"], {"sha": self.later_tree})
        self.assertEqual(later["platform_base_relation"], "descendant_base")
        self.assertFalse(later["platform_matches_event_pair"])
        self.assertFalse(later["current_base_checked"])

    def test_candidate_parent_order_count_and_wrong_base_are_rejected(self):
        for parents in (
            [self.source, self.base],
            [self.later, self.source],
            [self.base],
            [self.base, self.source, self.seed],
        ):
            with self.subTest(parents=parents):
                commit = self.merge("wrong candidate parents", parents=parents)
                self.git("checkout", "-q", "--detach", commit)
                with self.assertRaises(ValueError):
                    self.verify(candidate_sha=commit)

    def test_candidate_wrong_tree_checkout_or_claimed_tree_is_rejected(self):
        commit = self.merge("wrong candidate tree", tree=self.later_tree)
        self.git("checkout", "-q", "--detach", commit)
        with self.assertRaises(ValueError):
            self.verify(candidate_sha=commit)
        self.git("checkout", "-q", "--detach", self.candidate)
        for override in (
            {"candidate_sha": self.source},
            {"candidate_tree": self.later_tree},
        ):
            with self.subTest(override=override), self.assertRaises(ValueError):
                self.verify(**override)

    def test_platform_missing_wrong_parent_source_and_tree_are_rejected(self):
        invalid = [
            "f" * 40,
            self.seed,
            self.merge("wrong platform source", parents=[self.base, self.seed]),
            self.merge("wrong platform order", parents=[self.source, self.base]),
            self.merge(
                "wrong platform count", parents=[self.base, self.source, self.seed]
            ),
            self.merge("wrong platform tree", tree=self.later_tree),
        ]
        for commit in invalid:
            with (
                self.subTest(commit=commit),
                self.assertRaises((ValueError, subprocess.SubprocessError)),
            ):
                self.verify(event_sha=commit)

    def test_platform_older_or_unrelated_base_cannot_supply_the_new_contract(self):
        commit = self.merge(
            "older platform base",
            parents=[self.seed, self.source],
            tree=self.git("rev-parse", self.source + "^{tree}"),
        )
        with self.assertRaisesRegex(ValueError, "not the event base or its descendant"):
            self.verify(event_sha=commit)

    def test_merge_conflict_remains_a_hard_failure(self):
        self.git("checkout", "-q", "--detach", self.base)
        (self.root / "conflict.txt").write_text("base\n")
        self.git("add", "conflict.txt")
        self.git("commit", "-qm", "conflicting base")
        base = self.git("rev-parse", "HEAD")
        self.git("checkout", "-q", "--detach", self.source)
        (self.root / "conflict.txt").write_text("source\n")
        self.git("add", "conflict.txt")
        self.git("commit", "-qm", "conflicting source")
        source = self.git("rev-parse", "HEAD")
        self.git("checkout", "-q", "--detach", self.candidate)
        with self.assertRaises(subprocess.CalledProcessError):
            self.verify(base=base, source=source)

    def test_payload_arguments_must_match_the_frozen_repository_number_and_pair(self):
        args = SimpleNamespace(
            repository=fixtures.REPO,
            pr_number=8906,
            base_ref="main",
            base_sha=self.base,
            source_sha=self.source,
        )
        pair.verify_payload(self.event, args)
        for path, value in (
            (("number",), True),
            (("repository", "full_name"), "other/repository"),
            (("pull_request", "base", "sha"), self.later),
            (("pull_request", "head", "sha"), self.seed),
            (("pull_request", "base", "ref"), "other"),
        ):
            event = deepcopy(self.event)
            target = event
            for key in path[:-1]:
                target = target[key]
            target[path[-1]] = value
            with self.subTest(path=path), self.assertRaises(ValueError):
                pair.verify_payload(event, args)

    def invoke(self, *, event_sha=None, recorded_sha=None, omit_payload=False):
        event_sha = event_sha or self.platform
        self.event_path.write_text(json.dumps(self.event), encoding="utf-8")
        if omit_payload:
            self.event_path.unlink()
        output = self.root.parent / "pair-receipt.json"
        environment = self.root.parent / "pair-environment"
        values = {
            "repository": fixtures.REPO,
            "pr-number": "8906",
            "event-name": "pull_request",
            "event-merge-sha": event_sha,
            "event-path": str(self.event_path),
            "base-sha": self.base,
            "base-ref": "main",
            "source-sha": self.source,
            "candidate-sha": self.candidate,
            "candidate-tree": self.tree,
            "github-env": str(environment),
            "output": str(output),
        }
        argv = [part for key, value in values.items() for part in ("--" + key, value)]
        with (
            patch.object(pair, "git", side_effect=self.git),
            patch.dict(os.environ, {"GITHUB_SHA": recorded_sha or event_sha}),
            redirect_stdout(io.StringIO()),
        ):
            status = pair.main(argv)
        return (
            status,
            json.loads(output.read_text()),
            (environment.read_text() if environment.exists() else ""),
        )

    def test_cli_exports_only_the_verified_pair_and_retains_platform_difference(self):
        status, record, exported = self.invoke()
        self.assertEqual(status, 0)
        self.assertTrue(record["event_pair_verified"])
        self.assertFalse(record["platform_matches_event_pair"])
        self.assertEqual(
            exported,
            "HEPTA_CI_MERGE_CONTRACT=event-pair-v1\n"
            f"HEPTA_EVENT_PAIR_MERGE_SHA={self.candidate}\n"
            f"HEPTA_EVENT_PAIR_MERGE_TREE={self.tree}\n",
        )

    def test_cli_missing_payload_keeps_failed_receipt_without_export(self):
        status, record, exported = self.invoke(omit_payload=True)
        self.assertEqual(status, 1)
        self.assertEqual(record["status"], "failed")
        self.assertFalse(record["event_pair_verified"])
        self.assertEqual(exported, "")

    def test_cli_cannot_substitute_another_platform_object_for_github_sha(self):
        status, record, exported = self.invoke(recorded_sha=self.event_sha)
        self.assertEqual(status, 1)
        self.assertEqual(record["status"], "failed")
        self.assertFalse(record["event_pair_verified"])
        self.assertEqual(exported, "")

    def test_old_rerun_keeps_the_pair_and_still_rejects_a_different_current_base(self):
        with patch.dict(os.environ, {"GITHUB_RUN_ATTEMPT": "2"}):
            status, record, _ = self.invoke()
        self.assertEqual(status, 0)
        self.assertEqual(record["run_attempt"], "2")
        self.assertEqual(record["base_sha"], self.base)
        self.assertEqual(record["candidate_sha"], self.candidate)
        with self.assertRaises(ValueError):
            fixtures.identity.verify_current_base(
                {
                    "ref": "refs/heads/main",
                    "object": {"type": "commit", "sha": self.later},
                },
                base_ref="main",
                base=self.base,
            )

    def bindings(self):
        return {
            "GITHUB_SHA": self.platform,
            "HEPTA_CI_LANE": "base-merge",
            "TESTED_SHA": self.candidate,
            "HEPTA_CI_MERGE_CONTRACT": "event-pair-v1",
            "HEPTA_EVENT_PAIR_MERGE_SHA": self.candidate,
            "HEPTA_EVENT_PAIR_MERGE_TREE": self.tree,
        }

    def test_docs_revalidates_new_contract_while_legacy_contract_stays_strict(self):
        self.assertEqual(self.changed_paths(**self.bindings()), {"source.txt"})
        with self.assertRaises(SystemExit):
            self.changed_paths(
                GITHUB_SHA=self.platform,
                HEPTA_CI_LANE="base-merge",
                TESTED_SHA=self.candidate,
                GITHUB_PROSPECTIVE_MERGE_SHA=self.platform,
                GITHUB_PROSPECTIVE_MERGE_TREE=self.tree,
            )

    def test_docs_cannot_accept_unbound_or_unrecognized_new_contract(self):
        bindings = self.bindings()
        for key, value in (
            ("HEPTA_CI_MERGE_CONTRACT", "event-pair-unknown"),
            ("HEPTA_CI_LANE", "source-head"),
            ("TESTED_SHA", self.platform),
            ("HEPTA_EVENT_PAIR_MERGE_SHA", self.platform),
            ("HEPTA_EVENT_PAIR_MERGE_TREE", self.later_tree),
            ("GITHUB_SHA", "f" * 40),
        ):
            with self.subTest(key=key), self.assertRaises(SystemExit):
                self.changed_paths(**{**bindings, key: value})

    def test_existing_action_constructs_only_the_frozen_ordered_pair(self):
        action = (
            fixtures.ROOT / ".github/actions/hepta-synthetic-merge/action.yml"
        ).read_text()
        shell = textwrap.dedent(action.split("      run: |\n", 1)[1])
        output = self.root.parent / "action-output"
        self.git("checkout", "-q", "--detach", self.source)
        result = subprocess.run(
            ["bash", "-c", shell],
            cwd=self.root,
            env={
                **os.environ,
                "BASE_SHA": self.base,
                "SOURCE_SHA": self.source,
                "PR_NUMBER": "8906",
                "AUTHOR_NAME": "CI control",
                "AUTHOR_EMAIL": "control@example.invalid",
                "MESSAGE": "Synthetic merge",
                "GITHUB_OUTPUT": str(output),
            },
            capture_output=True,
            text=True,
            timeout=10,
            check=False,
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        values = dict(line.split("=", 1) for line in output.read_text().splitlines())
        self.assertEqual(values["tree"], self.tree)
        self.assertEqual(
            self.git("rev-list", "--parents", "-n", "1", "HEAD"),
            f"{values['sha']} {self.base} {self.source}",
        )
        self.verify(candidate_sha=values["sha"], candidate_tree=values["tree"])


if __name__ == "__main__":
    unittest.main()
