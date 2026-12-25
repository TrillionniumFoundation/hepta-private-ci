"""Open PR dependencies and non-retained history protect aliases from retirement."""

import io
import json
import unittest
from unittest.mock import patch

import hepta_branch_consolidation as tool
import hepta_pr_observation as observation
from test_hepta_branch_consolidation import GitRetirementFixture


class PullRequestRetirementTests(GitRetirementFixture):
    def pr(self, head="merged", base="main", **overrides):
        heads = tool.remote_heads(self.root)
        record = {
            "number": 1, "state": "open", "head_ref": head, "head_sha": heads[head],
            "head_repo": tool.REPOSITORY, "base_ref": base, "base_sha": heads[base],
        }
        record.update(overrides)
        return record

    def test_pr_head_and_base_aliases_are_preserved(self):
        tool.git(self.root, "branch", "base-alias")
        tool.git(self.root, "push", "origin", "base-alias")
        pr = self.pr(base="base-alias")
        with patch.object(tool, "observe_pull_requests", return_value=[pr]):
            plan, digest = self.prepare()
            rows = {row["branch"]: row for row in plan["branches"]}
            self.assertEqual(rows["merged"]["disposition"], "keep_pull_request")
            self.assertEqual(rows["base-alias"]["disposition"], "keep_pull_request")
            self.assertIn(["base-alias", "main", "merged"], plan["aliases"]["sameCommit"].values())
            before = tool.remote_heads(self.root)
            receipt = tool.apply_retirement(self.root, self.out, digest)
        self.assertEqual(receipt["branchesDeleted"], [])
        self.assertEqual(tool.remote_heads(self.root), before)

    def test_pr_opened_after_plan_prevents_retirement(self):
        _, digest = self.prepare()
        before = tool.remote_heads(self.root)
        with patch.object(tool, "observe_pull_requests", return_value=[self.pr()]):
            receipt = tool.apply_retirement(self.root, self.out, digest)
        self.assertEqual(receipt["branchesDeleted"], [])
        self.assertEqual(tool.remote_heads(self.root), before)

    def test_pr_opened_just_before_push_prevents_retirement(self):
        _, digest = self.prepare()
        before = tool.remote_heads(self.root)
        with patch.object(tool, "observe_pull_requests", side_effect=[[], [self.pr()]]):
            with self.assertRaisesRegex(tool.RefSafetyError, "gained an open pull-request"):
                tool.apply_retirement(self.root, self.out, digest)
        self.assertEqual(tool.remote_heads(self.root), before)

    def test_unavailable_observation_stops_retirement(self):
        _, digest = self.prepare()
        before = tool.remote_heads(self.root)
        with patch.object(tool, "observe_pull_requests", side_effect=OSError("API unavailable")):
            with self.assertRaises(OSError):
                tool.apply_retirement(self.root, self.out, digest)
        self.assertEqual(tool.remote_heads(self.root), before)

    def test_foreign_fork_head_name_does_not_protect_local_alias(self):
        with patch.object(tool, "observe_pull_requests", return_value=[self.pr(head_repo="other/fork")]):
            plan, digest = self.prepare()
            receipt = tool.apply_retirement(self.root, self.out, digest)
        self.assertEqual(receipt["branchesDeleted"], ["merged"])
        self.assertEqual(next(row for row in plan["branches"] if row["branch"] == "main")["pullRequests"],
                         [{"number": 1, "role": "base"}])

    def test_same_tree_and_same_commit_aliases_keep_unmerged_history(self):
        tool.git(self.root, "switch", "-c", "same-tree-history")
        tool.git(self.root, "commit", "--allow-empty", "-m", "unmerged provenance")
        tool.git(self.root, "branch", "same-commit-alias")
        tool.git(self.root, "push", "origin", "same-tree-history", "same-commit-alias")
        plan, digest = self.prepare()
        rows = {row["branch"]: row for row in plan["branches"]}
        self.assertEqual(rows["same-tree-history"]["tree"], rows["main"]["tree"])
        self.assertEqual(rows["same-tree-history"]["changedPaths"], [])
        self.assertEqual(rows["same-tree-history"]["disposition"], "keep_unmerged")
        self.assertEqual(rows["same-commit-alias"]["disposition"], "keep_unmerged")
        receipt = tool.apply_retirement(self.root, self.out, digest)
        self.assertEqual(receipt["branchesDeleted"], ["merged"])
        self.assertIn("same-tree-history", tool.remote_heads(self.root))


class PullRequestApiTests(unittest.TestCase):
    def record(self, number=1):
        return {"number": number, "state": "open", "head_ref": "topic", "head_sha": "a" * 40,
                "head_repo": tool.REPOSITORY, "base_ref": "main", "base_sha": "b" * 40}

    def test_duplicate_across_pages_is_not_a_complete_observation(self):
        first = [self.record(i) for i in range(1, 101)]
        responses = [io.BytesIO(json.dumps(first).encode()), io.BytesIO(json.dumps([self.record()]).encode())]
        with patch.object(observation.urllib.request, "urlopen", side_effect=responses):
            with self.assertRaisesRegex(observation.PullRequestObservationError, "repeated"):
                observation.observe_pull_requests(tool.REPOSITORY)

    def test_missing_commit_identity_fails_closed(self):
        record = self.record()
        record.pop("head_sha")
        with self.assertRaisesRegex(observation.PullRequestObservationError, "commit identity"):
            observation.normalize_pull_requests([record], tool.REPOSITORY)
