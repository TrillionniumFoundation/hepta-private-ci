"""Real local Git remotes exercise backup, ancestry, races and atomic deletion."""
from pathlib import Path
import json
import os
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

import hepta_branch_consolidation as tool


class RetirementTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.home = Path(self.temp.name)
        self.remote = self.home / "remote.git"
        selected_remote = patch.object(tool, "REMOTE_URL", str(self.remote))
        selected_remote.start()
        self.addCleanup(selected_remote.stop)
        self.root = self.home / "work"
        self.remote.mkdir()
        self.root.mkdir()
        tool.git(self.remote, "init", "--bare")
        tool.git(self.root, "init", "--initial-branch=main")
        tool.git(self.root, "config", "user.name", "Fixture")
        tool.git(self.root, "config", "user.email", "fixture@example.invalid")
        (self.root / "source.txt").write_text("base\n")
        tool.git(self.root, "add", ".")
        tool.git(self.root, "commit", "-m", "base")
        tool.git(self.root, "remote", "add", "origin", str(self.remote))
        tool.git(self.root, "branch", "merged")
        tool.git(self.root, "push", "origin", "main", "merged")
        tool.git(self.remote, "symbolic-ref", "HEAD", "refs/heads/main")
        tool.git(self.root, "switch", "-c", "unmerged")
        (self.root / "unique.txt").write_text("must survive\n")
        tool.git(self.root, "add", ".")
        tool.git(self.root, "commit", "-m", "unique source")
        tool.git(self.root, "push", "origin", "unmerged")
        tool.git(self.root, "switch", "main")
        self.baseline = tool.remote_heads(self.root)["main"]
        self.out = self.home / "backup"

    def selection(self):
        return {"schema": tool.SELECTION_SCHEMA, "repository": tool.REPOSITORY,
                "classificationBase": self.baseline, "excludedBranches": {},
                "branches": {name: sha for name, sha in tool.remote_heads(self.root).items()
                             if name != "main"}}

    def prepare(self, selection=None):
        plan = tool.plan_retirement(self.root, self.out,
                                    self.selection() if selection is None else selection)
        return plan, tool.sha256(self.out / "plan.json")

    def test_only_merged_ref_is_deleted_and_source_is_unchanged(self):
        before = tool.remote_heads(self.root)
        plan, digest = self.prepare()
        self.assertFalse(plan["allHeadsRetainedByMain"])
        receipt = tool.apply_retirement(self.root, self.out, digest)
        self.assertEqual(receipt["branchesDeleted"], ["merged"])
        self.assertEqual(tool.remote_heads(self.root), {k: v for k, v in before.items() if k != "merged"})
        self.assertFalse(receipt["singleMainRefVerified"])
        self.assertEqual((self.root / "source.txt").read_text(), "base\n")

    def test_backup_restores_exact_merged_head(self):
        plan, digest = self.prepare()
        expected = next(row["sha"] for row in plan["branches"] if row["branch"] == "merged")
        tool.apply_retirement(self.root, self.out, digest)
        restored = self.home / "restored"
        restored.mkdir()
        tool.git(restored, "init")
        tool.git(restored, "fetch", str(self.out / "all-branches.bundle"),
                 "refs/remotes/origin/merged:refs/heads/recovered")
        self.assertEqual(tool.git(restored, "rev-parse", "recovered").stdout.strip(), expected)

    def test_tampered_plan_rejects_without_deletion(self):
        _, digest = self.prepare()
        before = tool.remote_heads(self.root)
        with (self.out / "plan.json").open("a") as stream:
            stream.write(" ")
        with self.assertRaises(tool.RefSafetyError):
            tool.apply_retirement(self.root, self.out, digest)
        self.assertEqual(tool.remote_heads(self.root), before)

    def test_tampered_backup_rejects_without_deletion(self):
        _, digest = self.prepare()
        before = tool.remote_heads(self.root)
        with (self.out / "all-branches.bundle").open("ab") as stream:
            stream.write(b"tamper")
        with self.assertRaises(tool.RefSafetyError):
            tool.apply_retirement(self.root, self.out, digest)
        self.assertEqual(tool.remote_heads(self.root), before)

    def test_new_branch_commit_is_not_deleted(self):
        _, digest = self.prepare()
        tool.git(self.root, "switch", "merged")
        (self.root / "new.txt").write_text("concurrent change\n")
        tool.git(self.root, "add", ".")
        tool.git(self.root, "commit", "-m", "concurrent change")
        tool.git(self.root, "push", "origin", "merged")
        before = tool.remote_heads(self.root)
        receipt = tool.apply_retirement(self.root, self.out, digest)
        self.assertEqual(receipt["branchesDeleted"], [])
        self.assertEqual(tool.remote_heads(self.root), before)

    def test_advanced_main_preserves_ancestry_and_all_new_content(self):
        _, digest = self.prepare()
        (self.root / "later.txt").write_text("later main\n")
        tool.git(self.root, "add", ".")
        tool.git(self.root, "commit", "-m", "advance main")
        tool.git(self.root, "push", "origin", "main")
        current_main = tool.remote_heads(self.root)["main"]
        receipt = tool.apply_retirement(self.root, self.out, digest)
        self.assertEqual(receipt["branchesDeleted"], ["merged"])
        self.assertEqual(tool.remote_heads(self.root)["main"], current_main)

    def test_replaced_main_aborts(self):
        _, digest = self.prepare()
        tool.git(self.root, "switch", "--orphan", "replacement")
        (self.root / "replacement.txt").write_text("unrelated\n")
        tool.git(self.root, "add", ".")
        tool.git(self.root, "commit", "-m", "replacement")
        tool.git(self.root, "push", "origin", "+HEAD:refs/heads/main")
        before = tool.remote_heads(self.root)
        with self.assertRaises(tool.RefSafetyError):
            tool.apply_retirement(self.root, self.out, digest)
        self.assertEqual(tool.remote_heads(self.root), before)

    def test_live_default_is_never_deleted(self):
        _, digest = self.prepare()
        tool.git(self.remote, "symbolic-ref", "HEAD", "refs/heads/merged")
        before = tool.remote_heads(self.root)
        receipt = tool.apply_retirement(self.root, self.out, digest)
        self.assertEqual(receipt["branchesDeleted"], [])
        self.assertEqual(tool.remote_heads(self.root), before)

    def test_changed_remote_url_aborts(self):
        _, digest = self.prepare()
        tool.git(self.root, "remote", "set-url", "origin", str(self.home / "other.git"))
        with self.assertRaises(tool.RefSafetyError):
            tool.apply_retirement(self.root, self.out, digest)

    def test_server_rejection_preserves_entire_atomic_batch(self):
        tool.git(self.root, "branch", "protected")
        tool.git(self.root, "push", "origin", "protected")
        _, digest = self.prepare()
        before = tool.remote_heads(self.root)
        hook = self.remote / "hooks" / "pre-receive"
        hook.write_text("#!/bin/sh\nwhile read old new ref; do\n"
                        "  if [ \"$ref\" = refs/heads/protected ]; then exit 1; fi\n"
                        "done\n")
        hook.chmod(0o755)
        with self.assertRaises(tool.RefSafetyError):
            tool.apply_retirement(self.root, self.out, digest)
        self.assertEqual(tool.remote_heads(self.root), before)
        receipt = json.loads((self.out / "receipt.json").read_text())
        self.assertEqual(receipt["branchesDeleted"], [])

    def test_late_race_is_rejected_by_explicit_lease(self):
        _, digest = self.prepare()
        original_git = tool.git
        raced = False

        def racing_git(root, *args, **kwargs):
            nonlocal raced
            if args and args[0] == "push" and "--atomic" in args and not raced:
                raced = True
                original_git(self.remote, "update-ref", "refs/heads/merged",
                             original_git(self.remote, "rev-parse", "refs/heads/unmerged").stdout.strip())
            return original_git(root, *args, **kwargs)

        with patch.object(tool, "git", racing_git):
            with self.assertRaises(tool.RefSafetyError):
                tool.apply_retirement(self.root, self.out, digest)
        self.assertIn("merged", tool.remote_heads(self.root))
        receipt = json.loads((self.out / "receipt.json").read_text())
        self.assertEqual(receipt["branchesDeleted"], [])

    def test_branch_created_after_plan_is_not_touched(self):
        _, digest = self.prepare()
        tool.git(self.root, "branch", "brand-new")
        tool.git(self.root, "push", "origin", "brand-new")
        tool.apply_retirement(self.root, self.out, digest)
        self.assertIn("brand-new", tool.remote_heads(self.root))

    def test_missing_selection_fails_without_remote_changes(self):
        before = tool.remote_heads(self.root)
        with self.assertRaises(tool.RefSafetyError):
            tool.plan_retirement(self.root, self.out)
        self.assertEqual(tool.remote_heads(self.root), before)

    def test_selection_sha_must_match_the_frozen_head(self):
        selection = self.selection()
        selection["branches"]["merged"] = selection["branches"]["unmerged"]
        with self.assertRaises(tool.RefSafetyError):
            self.prepare(selection)

    def test_hia_name_stays_protected_even_if_plan_marks_it_eligible(self):
        name = "feature/HiA-rewrite"
        tool.git(self.root, "branch", name)
        tool.git(self.root, "push", "origin", name)
        plan, _ = self.prepare()
        row = next(row for row in plan["branches"] if row["branch"] == name)
        self.assertEqual(row["disposition"], "keep_hia")
        row["disposition"] = "eligible_merged"
        (self.out / "plan.json").write_text(json.dumps(plan))
        receipt = tool.apply_retirement(self.root, self.out, tool.sha256(self.out / "plan.json"))
        self.assertEqual(receipt["branchesDeleted"], ["merged"])
        self.assertIn(name, tool.remote_heads(self.root))
        self.assertEqual(tool.remote_heads(self.root)[name], plan["selection"]["branches"][name])

    def test_unnamed_hia_history_survives_net_zero_diff_and_ours_merge(self):
        name = "feature/new-language"
        tool.git(self.root, "switch", "-c", name)
        source = self.root / "program.hia"
        source.write_text("native program\n")
        tool.git(self.root, "add", ".")
        tool.git(self.root, "commit", "-m", "add language source")
        source.unlink()
        tool.git(self.root, "add", "-u")
        tool.git(self.root, "commit", "-m", "remove language experiment")
        tool.git(self.root, "push", "origin", name)
        selection = self.selection()
        tool.git(self.root, "switch", "main")
        tool.git(self.root, "merge", "-s", "ours", "--no-ff", "-m", "history only", name)
        tool.git(self.root, "push", "origin", "main")
        plan, _ = self.prepare(selection)
        row = next(row for row in plan["branches"] if row["branch"] == name)
        self.assertTrue(row["ancestorOfMain"])
        self.assertEqual(row["disposition"], "keep_hia")
        row["disposition"] = "eligible_merged"
        (self.out / "plan.json").write_text(json.dumps(plan))
        tool.apply_retirement(self.root, self.out, tool.sha256(self.out / "plan.json"))
        self.assertIn(name, tool.remote_heads(self.root))
        self.assertEqual(tool.remote_heads(self.root)[name], selection["branches"][name])

    def test_shared_baseline_hia_does_not_exclude_rust_branch(self):
        (self.root / "baseline.hia").write_text("shared source\n")
        tool.git(self.root, "add", ".")
        tool.git(self.root, "commit", "-m", "shared baseline")
        tool.git(self.root, "push", "origin", "main")
        self.baseline = tool.remote_heads(self.root)["main"]
        tool.git(self.root, "branch", "rust-work")
        tool.git(self.root, "push", "origin", "rust-work")
        _, digest = self.prepare()
        receipt = tool.apply_retirement(self.root, self.out, digest)
        self.assertEqual(receipt["branchesDeleted"], ["merged", "rust-work"])

    def test_hia_file_renamed_out_of_shared_baseline_is_protected(self):
        tool.git(self.root, "config", "diff.renames", "true")
        (self.root / "hia").mkdir()
        (self.root / "hia" / "module.rs").write_text("pub fn native_module() {}\n")
        tool.git(self.root, "add", ".")
        tool.git(self.root, "commit", "-m", "shared language module")
        tool.git(self.root, "push", "origin", "main")
        self.baseline = tool.remote_heads(self.root)["main"]
        name = "feature/refactor-module"
        tool.git(self.root, "switch", "-c", name)
        (self.root / "normal").mkdir()
        tool.git(self.root, "mv", "hia/module.rs", "normal/module.rs")
        tool.git(self.root, "commit", "-m", "move module")
        tool.git(self.root, "push", "origin", name)
        selection = self.selection()
        tool.git(self.root, "switch", "main")
        tool.git(self.root, "merge", "--ff-only", name)
        tool.git(self.root, "push", "origin", "main")
        plan, digest = self.prepare(selection)
        row = next(row for row in plan["branches"] if row["branch"] == name)
        self.assertEqual(row["disposition"], "keep_hia")
        receipt = tool.apply_retirement(self.root, self.out, digest)
        self.assertEqual(receipt["branchesDeleted"], ["merged"])
        self.assertIn(name, tool.remote_heads(self.root))

    def test_unselected_and_explicitly_excluded_refs_cannot_be_injected(self):
        tool.git(self.root, "branch", "excluded-language-work")
        tool.git(self.root, "push", "origin", "excluded-language-work")
        selection = self.selection()
        selection["excludedBranches"]["excluded-language-work"] = selection["branches"].pop(
            "excluded-language-work")
        selection["branches"].pop("merged")
        plan, _ = self.prepare(selection)
        for row in plan["branches"]:
            if row["branch"] in ("merged", "excluded-language-work"):
                row["disposition"] = "eligible_merged"
        (self.out / "plan.json").write_text(json.dumps(plan))
        before = tool.remote_heads(self.root)
        receipt = tool.apply_retirement(self.root, self.out, tool.sha256(self.out / "plan.json"))
        self.assertEqual(receipt["branchesDeleted"], [])
        self.assertEqual(tool.remote_heads(self.root), before)

    def test_old_plan_schema_is_rejected(self):
        plan, _ = self.prepare()
        plan["schema"] = "hepta.branch-retirement.v1"
        (self.out / "plan.json").write_text(json.dumps(plan))
        with self.assertRaises(tool.RefSafetyError):
            tool.apply_retirement(self.root, self.out, tool.sha256(self.out / "plan.json"))

    def test_large_inventory_is_not_limited_to_one_thousand_refs(self):
        from subprocess import CompletedProcess
        rows = [f"{self.baseline}\trefs/heads/main"]
        rows.extend(f"{self.baseline}\trefs/heads/work-{i}" for i in range(8000))
        with patch.object(tool, "git", return_value=CompletedProcess([], 0, "\n".join(rows), "")):
            self.assertEqual(len(tool.remote_heads(self.root)), 8001)

    def test_deletion_uses_bounded_atomic_batches(self):
        for index in range(4):
            tool.git(self.root, "branch", f"merged-{index}")
            tool.git(self.root, "push", "origin", f"merged-{index}")
        _, digest = self.prepare()
        with patch.object(tool, "DELETE_BATCH_SIZE", 2):
            receipt = tool.apply_retirement(self.root, self.out, digest)
        self.assertEqual(receipt["branchesDeleted"], ["merged", *[f"merged-{i}" for i in range(4)]])
        self.assertEqual([len(batch["requested"]) for batch in receipt["batches"]], [2, 2, 1])

    def test_rejected_later_batch_preserves_exact_completed_receipt(self):
        for name in ("merged-a", "merged-b"):
            tool.git(self.root, "branch", name)
            tool.git(self.root, "push", "origin", name)
        _, digest = self.prepare()
        hook = self.remote / "hooks" / "pre-receive"
        hook.write_text("#!/bin/sh\nwhile read old new ref; do\n"
                        "  if [ \"$ref\" = refs/heads/merged-a ]; then exit 1; fi\n"
                        "done\n")
        hook.chmod(0o755)
        with patch.object(tool, "DELETE_BATCH_SIZE", 1):
            with self.assertRaises(tool.RefSafetyError):
                tool.apply_retirement(self.root, self.out, digest)
        receipt = json.loads((self.out / "receipt.json").read_text())
        self.assertEqual(receipt["branchesDeleted"], ["merged"])
        self.assertEqual([batch["requested"] for batch in receipt["batches"]],
                         [["merged"], ["merged-a"]])
        self.assertTrue({"merged-a", "merged-b"} <= set(tool.remote_heads(self.root)))

    def test_default_change_during_batch_stops_following_batches(self):
        tool.git(self.root, "branch", "merged-a")
        tool.git(self.root, "push", "origin", "merged-a")
        _, digest = self.prepare()
        original_git = tool.git

        def racing_git(root, *args, **kwargs):
            result = original_git(root, *args, **kwargs)
            if args and args[0] == "push" and "--atomic" in args:
                original_git(self.remote, "symbolic-ref", "HEAD", "refs/heads/merged-a")
            return result

        with patch.object(tool, "DELETE_BATCH_SIZE", 1), patch.object(tool, "git", racing_git):
            with self.assertRaises(tool.RefSafetyError):
                tool.apply_retirement(self.root, self.out, digest)
        receipt = json.loads((self.out / "receipt.json").read_text())
        self.assertEqual(receipt["branchesDeleted"], ["merged"])
        self.assertEqual(len(receipt["batches"]), 1)
        self.assertIn("merged-a", tool.remote_heads(self.root))


    def remote_commit(self, *, parent=None):
        tree = tool.git(self.remote, "rev-parse", "refs/heads/main^{tree}").stdout.strip()
        args = ["-c", "user.name=Fixture", "-c", "user.email=fixture@example.invalid",
                "commit-tree", tree, "-m", "concurrent main"]
        if parent is not None:
            args += ["-p", parent]
        return tool.git(self.remote, *args).stdout.strip()

    def apply_with_main_race(self, digest, *, replacement=None, before_restore=None):
        if replacement is None:
            replacement = self.remote_commit()
        original_git = tool.git
        raced = False

        def racing_git(root, *args, **kwargs):
            nonlocal raced
            if args and args[0] == "push":
                if "--atomic" in args and not raced:
                    raced = True
                    original_git(self.remote, "update-ref", "refs/heads/main", replacement)
                elif "--atomic" not in args and before_restore is not None:
                    before_restore(original_git, args)
            return original_git(root, *args, **kwargs)

        with patch.object(tool, "git", racing_git):
            with self.assertRaisesRegex(tool.RefSafetyError, "Post-push main retention"):
                tool.apply_retirement(self.root, self.out, digest)
        self.assertTrue(raced)
        self.assertEqual(tool.remote_heads(self.root)["main"], replacement)
        return json.loads((self.out / "receipt.json").read_text())

    def test_late_main_replacement_restores_original_heads_but_still_fails(self):
        plan, digest = self.prepare()
        original = next(row["sha"] for row in plan["branches"] if row["branch"] == "merged")
        receipt = self.apply_with_main_race(digest)
        self.assertFalse(receipt["retentionVerifiedAfterPush"])
        self.assertFalse(receipt["singleMainRefVerified"])
        self.assertEqual(receipt["branchesDeletedBeforeRecovery"], ["merged"])
        self.assertEqual(receipt["branchesDeleted"], [])
        self.assertEqual(receipt["branchesRestored"], ["merged"])
        self.assertEqual(receipt["originalHeadsPresent"], ["merged"])
        self.assertEqual(receipt["branchesUnrestored"], [])
        self.assertTrue(receipt["recoveryComplete"])
        self.assertEqual(tool.remote_heads(self.root)["merged"], original)
        self.assertEqual(receipt["recoveryBundle"]["sha256"], tool.sha256(self.out / "all-branches.bundle"))

    def test_late_main_rollback_to_planned_main_also_requires_recovery(self):
        plan, digest = self.prepare()
        (self.root / "later.txt").write_text("pre-delete main must remain retained\n")
        tool.git(self.root, "add", ".")
        tool.git(self.root, "commit", "-m", "advance before apply")
        tool.git(self.root, "push", "origin", "main")
        receipt = self.apply_with_main_race(digest, replacement=plan["main"])
        self.assertNotEqual(receipt["main"], receipt["observedMainAfterPush"])
        self.assertEqual(receipt["observedMainAfterPush"], plan["main"])
        self.assertTrue(receipt["recoveryComplete"])

    def test_restore_lease_preserves_recreated_ref_and_restores_other_refs(self):
        tool.git(self.root, "branch", "merged-two")
        tool.git(self.root, "push", "origin", "merged-two")
        plan, digest = self.prepare()
        original = plan["main"]
        concurrent = tool.remote_heads(self.root)["unmerged"]

        def recreate(original_git, args):
            if args[-1].endswith(":refs/heads/merged"):
                self.assertIn("--force-with-lease=refs/heads/merged:", args)
                original_git(self.remote, "update-ref", "refs/heads/merged", concurrent)

        receipt = self.apply_with_main_race(digest, before_restore=recreate)
        self.assertEqual(tool.remote_heads(self.root)["merged"], concurrent)
        self.assertEqual(tool.remote_heads(self.root)["merged-two"], original)
        self.assertEqual(receipt["branchesRestored"], ["merged-two"])
        self.assertEqual(receipt["branchesUnrestored"], [{
            "branch": "merged", "expectedSha": original, "observedSha": concurrent,
            "reason": "concurrent_head_preserved",
        }])
        self.assertFalse(receipt["recoveryComplete"])
        self.assertNotEqual(receipt["restorationAttempts"][0]["pushExitCode"], 0)

    def test_restore_refusal_keeps_bundle_and_does_not_block_other_restores(self):
        tool.git(self.root, "branch", "merged-two")
        tool.git(self.root, "push", "origin", "merged-two")
        plan, digest = self.prepare()
        hook = self.remote / "hooks" / "pre-receive"
        hook.write_text("#!/bin/sh\nwhile read old new ref; do\n"
                        "  if [ \"$ref\" = refs/heads/merged ] && "
                        "[ \"$new\" != 0000000000000000000000000000000000000000 ]; then exit 1; fi\n"
                        "done\n")
        hook.chmod(0o755)
        receipt = self.apply_with_main_race(digest)
        self.assertNotIn("merged", tool.remote_heads(self.root))
        self.assertEqual(tool.remote_heads(self.root)["merged-two"], plan["main"])
        self.assertEqual(receipt["branchesDeleted"], ["merged"])
        self.assertEqual(receipt["branchesRestored"], ["merged-two"])
        self.assertEqual(receipt["branchesUnrestored"], [{
            "branch": "merged", "expectedSha": plan["main"], "observedSha": None,
            "reason": "ref_absent_after_restore",
        }])
        self.assertIn("verified bundle", receipt["error"])
        self.assertEqual(receipt["recoveryBundle"]["path"], str((self.out / "all-branches.bundle").resolve()))
        self.assertEqual(receipt["recoveryBundle"]["sha256"], tool.sha256(self.out / "all-branches.bundle"))
        bundled = tool.git(self.root, "bundle", "list-heads", str(self.out / "all-branches.bundle")).stdout
        self.assertIn(f"{plan['main']} refs/remotes/origin/merged\n", bundled)

    def test_late_fast_forward_fetches_observed_main_and_succeeds(self):
        plan, digest = self.prepare()
        later = self.remote_commit(parent=plan["main"])
        self.assertNotEqual(tool.git(self.root, "cat-file", "-e", later, check=False).returncode, 0)
        original_git = tool.git

        def advance_main(root, *args, **kwargs):
            if args and args[0] == "push" and "--atomic" in args:
                original_git(self.remote, "update-ref", "refs/heads/main", later)
            return original_git(root, *args, **kwargs)

        with patch.object(tool, "git", advance_main):
            receipt = tool.apply_retirement(self.root, self.out, digest)
        self.assertTrue(receipt["retentionVerifiedAfterPush"])
        self.assertEqual(receipt["observedMainAfterPush"], later)
        self.assertEqual(receipt["branchesDeleted"], ["merged"])
        self.assertNotIn("restorationAttempts", receipt)
        self.assertEqual(tool.remote_heads(self.root)["main"], later)

    def test_disappeared_main_triggers_restore_without_recreating_main(self):
        plan, digest = self.prepare()
        original_git = tool.git

        def remove_main(root, *args, **kwargs):
            if args and args[0] == "push" and "--atomic" in args:
                original_git(self.remote, "update-ref", "-d", "refs/heads/main")
            return original_git(root, *args, **kwargs)

        with patch.object(tool, "git", remove_main):
            with self.assertRaisesRegex(tool.RefSafetyError, "Post-push main retention"):
                tool.apply_retirement(self.root, self.out, digest)
        after = tool.remote_heads(self.root, require_main=False)
        self.assertNotIn("main", after)
        self.assertEqual(after["merged"], plan["main"])
        receipt = json.loads((self.out / "receipt.json").read_text())
        self.assertTrue(receipt["recoveryComplete"])
        self.assertIsNone(receipt["observedMainAfterPush"])

    def test_unavailable_post_push_inventory_fails_closed_and_restores(self):
        plan, digest = self.prepare()
        original_git = tool.git
        pushed = False
        failed_observation = False

        def unavailable_inventory(root, *args, **kwargs):
            nonlocal pushed, failed_observation
            if args and args[0] == "push" and "--atomic" in args:
                pushed = True
            elif args == ("ls-remote", "--heads", "origin") and pushed and not failed_observation:
                failed_observation = True
                raise tool.RefSafetyError("simulated post-push connection failure")
            return original_git(root, *args, **kwargs)

        with patch.object(tool, "git", unavailable_inventory):
            with self.assertRaisesRegex(tool.RefSafetyError, "Post-push main retention"):
                tool.apply_retirement(self.root, self.out, digest)
        self.assertTrue(failed_observation)
        self.assertEqual(tool.remote_heads(self.root)["merged"], plan["main"])
        receipt = json.loads((self.out / "receipt.json").read_text())
        self.assertIsNone(receipt["branchesDeletedBeforeRecovery"])
        self.assertTrue(receipt["recoveryComplete"])

    def test_main_replaced_during_later_batch_restores_every_attempted_head(self):
        tool.git(self.root, "branch", "merged-a")
        tool.git(self.root, "push", "origin", "merged-a")
        plan, digest = self.prepare()
        replacement = self.remote_commit()
        original_git = tool.git
        pushes = 0

        def replace_during_second_push(root, *args, **kwargs):
            nonlocal pushes
            if args and args[0] == "push" and "--atomic" in args:
                pushes += 1
                if pushes == 2:
                    original_git(self.remote, "update-ref", "refs/heads/main", replacement)
            return original_git(root, *args, **kwargs)

        with patch.object(tool, "DELETE_BATCH_SIZE", 1), patch.object(tool, "git", replace_during_second_push):
            with self.assertRaisesRegex(tool.RefSafetyError, "Post-push main retention"):
                tool.apply_retirement(self.root, self.out, digest)
        receipt = json.loads((self.out / "receipt.json").read_text())
        self.assertEqual(pushes, 2)
        self.assertEqual(receipt["branchesDeletedBeforeRecovery"], ["merged", "merged-a"])
        self.assertEqual(receipt["branchesRestored"], ["merged", "merged-a"])
        self.assertEqual(receipt["branchesDeleted"], [])
        self.assertTrue(receipt["recoveryComplete"])
        self.assertEqual(tool.remote_heads(self.root)["merged"], plan["main"])
        self.assertEqual(tool.remote_heads(self.root)["main"], replacement)

    def test_main_replaced_between_batches_restores_prior_batch_only(self):
        tool.git(self.root, "branch", "merged-a")
        tool.git(self.root, "push", "origin", "merged-a")
        plan, digest = self.prepare()
        replacement = self.remote_commit()
        original_git = tool.git
        pushes = 0
        raced = False

        def replace_before_second_refresh(root, *args, **kwargs):
            nonlocal pushes, raced
            if args and args[0] == "push" and "--atomic" in args:
                pushes += 1
            elif args and args[0] == "fetch" and pushes == 1 and not raced:
                raced = True
                original_git(self.remote, "update-ref", "refs/heads/main", replacement)
            return original_git(root, *args, **kwargs)

        with patch.object(tool, "DELETE_BATCH_SIZE", 1), patch.object(tool, "git", replace_before_second_refresh):
            with self.assertRaisesRegex(tool.RefSafetyError, "Post-push main retention"):
                tool.apply_retirement(self.root, self.out, digest)
        receipt = json.loads((self.out / "receipt.json").read_text())
        self.assertTrue(raced)
        self.assertEqual(pushes, 1)
        self.assertEqual(receipt["branchesRestored"], ["merged"])
        self.assertEqual(receipt["originalHeadsPresent"], ["merged"])
        self.assertEqual(tool.remote_heads(self.root)["merged-a"], plan["main"])
        self.assertEqual(tool.remote_heads(self.root)["main"], replacement)

    def test_unobservable_recovery_is_reported_unknown(self):
        plan, digest = self.prepare()
        original_git = tool.git
        pushed = False

        def lose_inventory(root, *args, **kwargs):
            nonlocal pushed
            if args and args[0] == "push" and "--atomic" in args:
                pushed = True
            elif args == ("ls-remote", "--heads", "origin") and pushed:
                raise tool.RefSafetyError("simulated unavailable inventory")
            return original_git(root, *args, **kwargs)

        with patch.object(tool, "git", lose_inventory):
            with self.assertRaisesRegex(tool.RefSafetyError, "Post-push main retention"):
                tool.apply_retirement(self.root, self.out, digest)
        receipt = json.loads((self.out / "receipt.json").read_text())
        self.assertFalse(receipt["deletionStateKnown"])
        self.assertFalse(receipt["recoveryComplete"])
        self.assertIsNone(receipt["remainingHeads"])
        self.assertIsNone(receipt["branchesAbsentAfter"])
        self.assertEqual(receipt["branchesRestored"], [])
        self.assertEqual(receipt["branchesUnrestored"], [{
            "branch": "merged", "expectedSha": plan["main"], "observedSha": None,
            "reason": "remote_state_unavailable",
        }])
        self.assertEqual(tool.remote_heads(self.root)["merged"], plan["main"])


    def apply_with_receipt_io_failure(self, digest, *, persistent=False, before_restore=None):
        original_git = tool.git
        original_write = tool.write_receipt
        failures = 0
        last_receipt = None

        def failing_write(output, receipt):
            nonlocal failures, last_receipt
            last_receipt = json.loads(json.dumps(receipt))
            sent = any(batch["status"] == "sent" for batch in receipt["batches"])
            if (sent and failures == 0) or (persistent and failures):
                failures += 1
                raise OSError("simulated receipt storage failure")
            original_write(output, receipt)

        def observe_restore(root, *args, **kwargs):
            if args and args[0] == "push" and "--atomic" not in args and before_restore:
                before_restore(original_git, args)
            return original_git(root, *args, **kwargs)

        with patch.object(tool, "write_receipt", failing_write), patch.object(tool, "git", observe_restore):
            with self.assertRaisesRegex(tool.RefSafetyError, "Post-push main retention"):
                tool.apply_retirement(self.root, self.out, digest)
        self.assertGreater(failures, 0)
        return last_receipt

    def test_post_push_receipt_failure_restores_from_unknown_inventory(self):
        _, digest = self.prepare()
        before = tool.remote_heads(self.root)
        receipt = self.apply_with_receipt_io_failure(digest)
        self.assertEqual(tool.remote_heads(self.root), before)
        self.assertIsNone(receipt["branchesDeletedBeforeRecovery"])
        self.assertEqual(receipt["branchesDeleted"], [])
        self.assertEqual(receipt["branchesRestored"], ["merged"])
        self.assertEqual(receipt["branchesUnrestored"], [])
        self.assertTrue(receipt["recoveryComplete"])
        self.assertEqual(json.loads((self.out / "receipt.json").read_text()), receipt)

    def test_persistent_receipt_failure_does_not_block_original_ref_recovery(self):
        _, digest = self.prepare()
        before = tool.remote_heads(self.root)
        receipt = self.apply_with_receipt_io_failure(digest, persistent=True)
        self.assertEqual(tool.remote_heads(self.root), before)
        self.assertEqual(receipt["receiptWriteError"], "simulated receipt storage failure")
        self.assertEqual(receipt["branchesRestored"], ["merged"])
        self.assertEqual(receipt["branchesUnrestored"], [])
        self.assertTrue(receipt["recoveryComplete"])
        self.assertTrue(receipt["deletionStateKnown"])
        self.assertEqual(tool.sha256(self.out / "all-branches.bundle"),
                         receipt["recoveryBundle"]["sha256"])

    def test_receipt_failure_recovery_preserves_a_concurrently_recreated_head(self):
        tool.git(self.root, "branch", "merged-two")
        tool.git(self.root, "push", "origin", "merged-two")
        plan, digest = self.prepare()
        concurrent = tool.remote_heads(self.root)["unmerged"]

        def recreate(original_git, args):
            if args[-1].endswith(":refs/heads/merged"):
                self.assertIn("--force-with-lease=refs/heads/merged:", args)
                original_git(self.remote, "update-ref", "refs/heads/merged", concurrent)

        receipt = self.apply_with_receipt_io_failure(
            digest, persistent=True, before_restore=recreate,
        )
        after = tool.remote_heads(self.root)
        self.assertEqual(after["merged"], concurrent)
        self.assertEqual(after["merged-two"], plan["main"])
        self.assertEqual(receipt["branchesRestored"], ["merged-two"])
        self.assertEqual(receipt["branchesUnrestored"], [{
            "branch": "merged", "expectedSha": plan["main"], "observedSha": concurrent,
            "reason": "concurrent_head_preserved",
        }])
        self.assertFalse(receipt["recoveryComplete"])


    def test_inventory_accepts_more_than_one_thousand_real_remote_refs(self):
        sha = tool.remote_heads(self.root)["main"]
        updates = "".join(f"create refs/heads/batch/{i} {sha}\n" for i in range(1001))
        subprocess.run(["git", "-C", str(self.remote), "update-ref", "--stdin"],
                       input=updates, text=True, check=True, capture_output=True)
        self.assertEqual(len(tool.remote_heads(self.root)), 1004)

    def test_remote_inventory_bound_still_refuses_excessive_counts(self):
        with patch.object(tool, "MAX_BRANCHES", 2):
            with self.assertRaisesRegex(tool.RefSafetyError, "excessive branch count"):
                tool.remote_heads(self.root)

    def test_selected_name_missing_from_remote_refuses_to_plan(self):
        selection = self.selection()
        selection["branches"]["misspelled"] = self.baseline
        before = tool.remote_heads(self.root)
        with self.assertRaisesRegex(tool.RefSafetyError, "changed or is absent"):
            self.prepare(selection)
        self.assertEqual(tool.remote_heads(self.root), before)


    def test_additional_push_destination_is_rejected_before_planning(self):
        before = tool.remote_heads(self.root)
        tool.git(self.root, "remote", "set-url", "--add", "--push", "origin", str(self.remote))
        tool.git(self.root, "remote", "set-url", "--add", "--push", "origin", str(self.home / "other.git"))
        with self.assertRaisesRegex(tool.RefSafetyError, "one push URL"):
            self.prepare()
        self.assertEqual(tool.remote_heads(self.root), before)
        self.assertFalse(self.out.exists())


    def test_expanded_push_instead_of_destination_is_rejected(self):
        before = tool.remote_heads(self.root)
        other = self.home / "rewritten.git"
        tool.git(self.root, "config", f"url.{other}.pushInsteadOf", str(self.remote))
        self.assertEqual(
            tool.git(self.root, "remote", "get-url", "--push", "--all", "origin").stdout.strip(),
            str(other),
        )
        with self.assertRaisesRegex(tool.RefSafetyError, "selected repository"):
            self.prepare()
        self.assertEqual(tool.remote_heads(self.root), before)


    def test_changed_push_destination_after_plan_is_rejected(self):
        _, digest = self.prepare()
        before = tool.remote_heads(self.root)
        tool.git(self.root, "remote", "set-url", "--push", "origin", str(self.home / "other.git"))
        with self.assertRaisesRegex(tool.RefSafetyError, "selected repository"):
            tool.apply_retirement(self.root, self.out, digest)
        self.assertEqual(tool.remote_heads(self.root), before)


    def test_restoration_does_not_follow_a_changed_push_destination(self):
        plan, digest = self.prepare()
        replacement = self.remote_commit()
        original_git = tool.git
        pushes = []

        def change_destination_after_delete(root, *args, **kwargs):
            result = original_git(root, *args, **kwargs)
            if args and args[0] == "push":
                pushes.append(args)
                if "--atomic" in args:
                    original_git(self.remote, "update-ref", "refs/heads/main", replacement)
                    original_git(self.root, "remote", "set-url", "--push", "origin", str(self.home / "other.git"))
            return result

        with patch.object(tool, "git", change_destination_after_delete):
            with self.assertRaisesRegex(tool.RefSafetyError, "retention verification failed"):
                tool.apply_retirement(self.root, self.out, digest)
        receipt = json.loads((self.out / "receipt.json").read_text())
        self.assertEqual(len(pushes), 1)
        self.assertEqual(receipt["branchesRestored"], [])
        self.assertFalse(receipt["recoveryComplete"])
        self.assertIn("selected repository", receipt["restorationAttempts"][0]["error"])
        self.assertEqual(receipt["branchesUnrestored"][0]["expectedSha"], plan["main"])


    def incremental_bundle(self):
        heads = tool.remote_heads(self.root)
        tool.git(self.root, "update-ref", "refs/remotes/origin/main", heads["unmerged"])
        bundle = self.home / "incremental.bundle"
        tool.git(self.root, "bundle", "create", str(bundle),
                 "refs/remotes/origin/main", f"^{heads['main']}")
        tool.git(self.root, "bundle", "verify", str(bundle))
        return bundle, {"main": heads["unmerged"]}


    def test_same_repository_verification_does_not_qualify_an_incremental_backup(self):
        bundle, heads = self.incremental_bundle()
        with self.assertRaises(tool.RefSafetyError):
            tool.verify_independent_backup(self.root, bundle, heads)
        self.assertFalse(list(self.home.glob("independent-restore-*")))


    def test_inherited_alternates_cannot_supply_missing_backup_objects(self):
        bundle, heads = self.incremental_bundle()
        env = dict(os.environ, GIT_ALTERNATE_OBJECT_DIRECTORIES=str(self.root / ".git" / "objects"))
        result = subprocess.run(
            [sys.executable, "-B", "-c",
             "import json, sys\nfrom pathlib import Path\n"
             "import hepta_branch_consolidation as tool\n"
             "try:\n tool.verify_independent_backup(Path(sys.argv[1]), Path(sys.argv[2]), json.loads(sys.argv[3]))\n"
             "except tool.RefSafetyError as error:\n print(error)\n raise SystemExit(0)\n"
             "raise SystemExit(1)\n",
             str(self.root), str(bundle), json.dumps(heads)],
            text=True, capture_output=True, env=env, timeout=30,
        )
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn("failed", result.stdout)
        self.assertFalse(list(self.home.glob("independent-restore-*")))


    def test_shallow_repository_is_refused_before_backup(self):
        shallow = self.home / "shallow"
        tool.git(self.home, "clone", "--depth=1", "--branch=main", self.remote.as_uri(), str(shallow))
        tool.git(shallow, "remote", "set-url", "origin", str(self.remote))
        self.assertEqual(tool.git(shallow, "rev-parse", "--is-shallow-repository").stdout.strip(), "true")
        with self.assertRaisesRegex(tool.RefSafetyError, "shallow repositories are refused"):
            tool.plan_retirement(shallow, self.out, self.selection())
        self.assertFalse(self.out.exists())


    def test_legacy_backup_without_independent_restore_cannot_be_applied(self):
        plan, _ = self.prepare()
        plan.pop("backupVerification")
        path = self.out / "plan.json"
        path.write_text(json.dumps(plan))
        before = tool.remote_heads(self.root)
        with self.assertRaisesRegex(tool.RefSafetyError, "Independent backup restoration proof"):
            tool.apply_retirement(self.root, self.out, tool.sha256(path))
        self.assertEqual(tool.remote_heads(self.root), before)


    def test_independent_restore_checks_every_frozen_head(self):
        plan, _ = self.prepare()
        heads = tool.remote_heads(self.root)
        heads["merged"] = heads["unmerged"]
        with self.assertRaisesRegex(tool.RefSafetyError, "every frozen head"):
            tool.verify_independent_backup(self.root, self.out / "all-branches.bundle", heads)
        self.assertEqual(plan["backupVerification"]["frozenHeadCount"], len(heads))
        self.assertFalse(list(self.out.glob("independent-restore-*")))


    def test_push_destination_is_rechecked_immediately_before_deletion(self):
        _, digest = self.prepare()
        before = tool.remote_heads(self.root)
        original_write = tool.write_receipt

        def move_push_destination(output, receipt):
            original_write(output, receipt)
            if receipt["batches"] and receipt["batches"][-1]["status"] == "pending":
                tool.git(self.root, "remote", "set-url", "--push", "origin", str(self.home / "other.git"))

        with patch.object(tool, "write_receipt", move_push_destination):
            with self.assertRaises(tool.RefSafetyError):
                tool.apply_retirement(self.root, self.out, digest)
        receipt = json.loads((self.out / "receipt.json").read_text())
        self.assertFalse(receipt["batches"][0]["pushAttempted"])
        self.assertEqual(receipt["batches"][0]["status"], "not_sent")
        self.assertIn("selected repository", receipt["batches"][0]["error"])
        self.assertEqual(receipt["branchesDeleted"], [])
        self.assertEqual(tool.remote_heads(self.root), before)

    def test_additional_fetch_destination_is_rejected_before_planning(self):
        selection = self.selection()
        before = tool.remote_heads(self.root)
        tool.git(self.root, "remote", "set-url", "--add", "origin", str(self.home / "other.git"))
        with self.assertRaisesRegex(tool.RefSafetyError, "one read URL"):
            tool.plan_retirement(self.root, self.out, selection)
        self.assertEqual(tool.remote_heads(self.root), before)
        self.assertFalse(self.out.exists())

    def test_expanded_fetch_instead_of_is_rejected_before_any_remote_access(self):
        _, digest = self.prepare()
        other = self.home / "rewritten.git"
        tool.git(self.root, "config", f"url.{other}.insteadOf", str(self.remote))
        self.assertEqual(
            tool.git(self.root, "remote", "get-url", "--all", "origin").stdout.strip(), str(other),
        )
        original_git = tool.git
        commands = []

        def observe(root, *args, **kwargs):
            commands.append(args)
            return original_git(root, *args, **kwargs)

        with patch.object(tool, "git", observe):
            with self.assertRaisesRegex(tool.RefSafetyError, "selected repository"):
                tool.apply_retirement(self.root, self.out, digest)
        self.assertFalse(any(args[0] in ("fetch", "push", "ls-remote") for args in commands))
        self.assertEqual(tool.git(self.remote, "rev-parse", "refs/heads/merged").stdout.strip(), self.baseline)

    def test_rejected_destination_diagnostics_do_not_disclose_url_userinfo(self):
        # Synthetic credentials: the rejected URL is never contacted or logged.
        rejected = "https://fixture-user:fixture-secret@github.com/TrillionniumFoundation/hepta-private-ci.git"
        before = tool.remote_heads(self.root)
        tool.git(self.root, "remote", "set-url", "--push", "origin", rejected)
        with self.assertRaises(tool.RefSafetyError) as raised:
            self.prepare()
        self.assertNotIn("fixture-user", str(raised.exception))
        self.assertNotIn("fixture-secret", str(raised.exception))
        self.assertNotIn(rejected, str(raised.exception))
        self.assertEqual(tool.remote_heads(self.root), before)
        self.assertFalse(self.out.exists())

    def test_independent_restore_proof_is_bound_to_the_complete_frozen_map(self):
        plan, _ = self.prepare()
        before = tool.remote_heads(self.root)
        plan["backupVerification"]["frozenHeadsSha256"] = "0" * 64
        path = self.out / "plan.json"
        path.write_text(json.dumps(plan))
        with self.assertRaisesRegex(tool.RefSafetyError, "Independent backup restoration proof"):
            tool.apply_retirement(self.root, self.out, tool.sha256(path))
        self.assertEqual(tool.remote_heads(self.root), before)

    def test_independent_restore_runs_strict_fsck_and_matches_reachable_objects(self):
        original_git = tool.git
        strict_checks = []
        graphs = []

        def observe(root, *args, **kwargs):
            result = original_git(root, *args, **kwargs)
            if args[:1] == ("fsck",):
                strict_checks.append((root, args, result.returncode, kwargs["env"]))
            if args[:1] == ("rev-list",):
                graphs.append((root, set(result.stdout.splitlines())))
            return result

        with patch.object(tool, "git", observe):
            plan, _ = self.prepare()
        self.assertEqual(len(strict_checks), 1)
        restored, flags, status, env = strict_checks[0]
        self.assertNotEqual(restored, self.root)
        self.assertEqual(flags, ("fsck", "--full", "--strict", "--no-reflogs"))
        self.assertEqual(status, 0)
        self.assertEqual(env["GIT_ALLOW_PROTOCOL"], "file")
        self.assertEqual(env["GIT_NO_LAZY_FETCH"], "1")
        self.assertEqual(env["GIT_CONFIG_GLOBAL"], os.devnull)
        self.assertEqual(len(graphs), 2)
        self.assertEqual(graphs[0][0], self.root)
        self.assertEqual(graphs[1][0], restored)
        self.assertEqual(graphs[0][1], graphs[1][1])
        self.assertEqual(plan["backupVerification"]["reachableObjectCount"], len(graphs[0][1]))
        self.assertGreater(plan["backupVerification"]["reachableObjectCount"], 0)
        self.assertFalse(restored.exists())


    def test_incomplete_object_set_proof_is_refused_without_remote_changes(self):
        plan, _ = self.prepare()
        before = tool.remote_heads(self.root)
        path = self.out / "plan.json"
        for missing, value in [("reachableObjectCount", 0),
                               ("reachableObjectCount", True),
                               ("reachableObjectsSha256", None),
                               ("reachableObjectsSha256", "not-an-object-set-digest")]:
            with self.subTest(field=missing, value=value):
                changed = json.loads(json.dumps(plan))
                if value is None:
                    changed["backupVerification"].pop(missing)
                else:
                    changed["backupVerification"][missing] = value
                path.write_text(json.dumps(changed))
                with self.assertRaisesRegex(tool.RefSafetyError, "Independent backup restoration proof"):
                    tool.apply_retirement(self.root, self.out, tool.sha256(path))
                self.assertEqual(tool.remote_heads(self.root), before)

    def test_batch_inventory_preserves_complete_rows_hia_history_and_backup(self):
        tool.git(self.root, "switch", "-c", "merged-side")
        (self.root / "side.txt").write_text("second-parent source\n")
        tool.git(self.root, "add", ".")
        tool.git(self.root, "commit", "-m", "side")
        tool.git(self.root, "switch", "main")
        tool.git(self.root, "merge", "--no-ff", "merged-side", "-m", "retain both parents")
        tool.git(self.root, "push", "origin", "main", "merged-side")
        tool.git(self.root, "switch", "-c", "ordinary-platform")
        source = self.root / "program.hia"
        source.write_text("preserved historical language source\n")
        tool.git(self.root, "add", ".")
        tool.git(self.root, "commit", "-m", "add historical source")
        source.unlink()
        tool.git(self.root, "add", "-u")
        tool.git(self.root, "commit", "-m", "remove historical source")
        tool.git(self.root, "push", "origin", "ordinary-platform")
        tool.git(self.root, "switch", "main")
        tool.git(self.root, "merge", "-s", "ours", "--no-ff", "-m", "history only",
                 "ordinary-platform")
        tool.git(self.root, "push", "origin", "main")
        main = tool.remote_heads(self.root)["main"]
        for name in ("hia/keep", "ordinary-kept"):
            tool.git(self.remote, "update-ref", f"refs/heads/{name}", main)
        tool.git(self.remote, "update-ref", "refs/heads/unrelated", self.remote_commit())
        tool.git(self.root, "symbolic-ref", "refs/remotes/origin/HEAD", "refs/remotes/origin/main")
        tool.git(self.root, "update-ref", "refs/remotes/origin/stale-local", main)
        selection = self.selection()
        selection["excludedBranches"]["ordinary-kept"] = selection["branches"].pop("ordinary-kept")
        normal = tool.plan_retirement(self.root, self.out, selection)
        original_git = tool.git
        calls = []

        def observe(root, *args, **kwargs):
            calls.append((root, args))
            return original_git(root, *args, **kwargs)

        with patch.object(tool, "git", observe):
            batched = tool.plan_retirement(self.root, self.home / "batched", selection,
                                           batch_inventory=True)
        self.assertEqual(batched["branches"], normal["branches"])
        self.assertEqual(batched["backupVerification"], normal["backupVerification"])
        self.assertTrue(batched["backupVerified"])
        rows = {row["branch"]: row for row in batched["branches"]}
        self.assertTrue(rows["merged-side"]["ancestorOfMain"])
        self.assertTrue(rows["ordinary-platform"]["ancestorOfMain"])
        self.assertEqual(rows["ordinary-platform"]["disposition"], "keep_hia")
        self.assertEqual(rows["hia/keep"]["disposition"], "keep_hia")
        self.assertEqual(rows["ordinary-kept"]["disposition"], "keep_excluded")
        self.assertEqual(rows["unrelated"]["mergeBases"], [])
        self.assertIn("mergePreview", rows["unmerged"])
        self.assertNotIn("stale-local", rows)
        self.assertNotIn("HEAD", rows)
        source_calls = [args for root, args in calls if root == self.root]
        self.assertEqual(sum(args[0] == "for-each-ref" for args in source_calls), 1)
        self.assertEqual(source_calls.count(("rev-list", main)), 1)
        self.assertFalse(any(args[:2] == ("merge-base", "--is-ancestor") for args in source_calls))
        self.assertTrue(any("--full-history" in args and "--no-renames" in args for args in source_calls))
        self.assertIn(("fsck", "--full", "--strict", "--no-reflogs"), [args for _, args in calls])

    def test_batch_inventory_keeps_all_thousand_frozen_heads_and_full_restore(self):
        selection = self.selection()
        updates = "".join(f"create refs/heads/batch/{i} {self.baseline}\n" for i in range(1001))
        tool.git(self.remote, "update-ref", "--stdin", input_text=updates)
        plan = tool.plan_retirement(self.root, self.out, selection, batch_inventory=True)
        self.assertEqual(len(plan["branches"]), 1004)
        self.assertEqual(plan["backupVerification"]["frozenHeadCount"], 1004)
        self.assertTrue(plan["backupVerification"]["independent"])
        self.assertEqual(sum(row["disposition"] == "keep_unselected" for row in plan["branches"]), 1001)
        self.assertIn("mergePreview", next(row for row in plan["branches"] if row["branch"] == "unmerged"))


    def test_batch_inventory_rejects_real_tracking_ref_mismatch(self):
        selection = self.selection()
        before = tool.remote_heads(self.root)
        original_git = tool.git
        changed = False

        def change_tracking(root, *args, **kwargs):
            nonlocal changed
            if root == self.root and args[0] == "for-each-ref" and not changed:
                changed = True
                original_git(self.root, "update-ref", "refs/remotes/origin/merged", before["unmerged"])
            return original_git(root, *args, **kwargs)

        with patch.object(tool, "git", change_tracking):
            with self.assertRaisesRegex(tool.RefSafetyError, "Remote changed during inventory"):
                tool.plan_retirement(self.root, self.out, selection, batch_inventory=True)
        self.assertTrue(changed)
        self.assertFalse((self.out / "all-branches.bundle").exists())
        self.assertFalse((self.out / "plan.json").exists())
        self.assertEqual(tool.remote_heads(self.root), before)

    def test_batch_inventory_rejects_real_noncommit_heads(self):
        before = tool.remote_heads(self.root)
        blob = tool.git(self.remote, "hash-object", "-w", "--stdin", input_text="not a commit\n").stdout.strip()
        tree = tool.git(self.remote, "rev-parse", "main^{tree}").stdout.strip()
        for kind, oid in (("blob", blob), ("tree", tree)):
            with self.subTest(kind=kind):
                bad_ref = self.remote / "refs" / "heads" / "noncommit"
                bad_ref.write_text(oid + "\n")
                output = self.home / f"noncommit-{kind}"
                with self.assertRaisesRegex(tool.RefSafetyError, "must identify a commit and tree"):
                    tool.plan_retirement(self.root, output, self.selection(), batch_inventory=True)
                self.assertFalse((output / "all-branches.bundle").exists())
                self.assertFalse((output / "plan.json").exists())
                self.assertEqual(tool.remote_heads(self.root), {**before, "noncommit": oid})
                bad_ref.unlink()

    def test_batch_inventory_rechecks_live_heads_before_backup(self):
        selection = self.selection()
        before = tool.remote_heads(self.root)
        replacement = self.remote_commit(parent=before["unmerged"])
        original_git = tool.git
        reads = 0

        def move_remote(root, *args, **kwargs):
            nonlocal reads
            if args == ("ls-remote", "--heads", "origin"):
                reads += 1
                if reads == 2:
                    original_git(self.remote, "update-ref", "refs/heads/unmerged", replacement)
            return original_git(root, *args, **kwargs)

        with patch.object(tool, "git", move_remote):
            with self.assertRaisesRegex(tool.RefSafetyError, "Remote changed before backup"):
                tool.plan_retirement(self.root, self.out, selection, batch_inventory=True)
        self.assertEqual(reads, 2)
        self.assertFalse((self.out / "all-branches.bundle").exists())
        self.assertFalse((self.out / "plan.json").exists())
        self.assertEqual(tool.remote_heads(self.root), {**before, "unmerged": replacement})


    def test_default_budget_stays_300_including_cold_restore_and_push(self):
        selection = self.selection()
        observed = []
        original_run = subprocess.run

        def observe(command, *args, **kwargs):
            if command[:2] == ["git", "-C"]:
                observed.append((command[3:], kwargs.get("timeout")))
            return original_run(command, *args, **kwargs)

        with patch.object(tool.subprocess, "run", observe):
            plan = tool.plan_retirement(self.root, self.out, selection)
            receipt = tool.apply_retirement(self.root, self.out, tool.sha256(self.out / "plan.json"))
        self.assertEqual(plan["longGitTimeoutSeconds"], 300)
        self.assertFalse(plan["batchInventory"])
        self.assertEqual(receipt["longGitTimeoutSeconds"], 300)
        self.assertEqual(receipt["pushTimeoutSeconds"], 300)
        self.assertEqual(receipt["branchesDeleted"], ["merged"])
        self.assertTrue(observed)
        self.assertTrue(all(timeout == 300 for _, timeout in observed))
        self.assertTrue(any(command[:2] == ["fsck", "--full"] for command, _ in observed))

    def test_explicit_budget_reaches_full_analysis_backup_and_apply_but_never_push(self):
        selection = self.selection()
        observed = []
        original_run = subprocess.run

        def observe(command, *args, **kwargs):
            if command[:2] == ["git", "-C"]:
                observed.append((command[3:], kwargs.get("timeout")))
            return original_run(command, *args, **kwargs)

        with patch.object(tool.subprocess, "run", observe):
            plan = tool.plan_retirement(self.root, self.out, selection, batch_inventory=True,
                                       long_git_timeout_seconds=901)
            receipt = tool.apply_retirement(self.root, self.out, tool.sha256(self.out / "plan.json"),
                                            long_git_timeout_seconds=901)
        self.assertEqual(plan["longGitTimeoutSeconds"], 901)
        self.assertEqual(receipt["longGitTimeoutSeconds"], 901)
        self.assertEqual(receipt["branchesDeleted"], ["merged"])
        for operation in ("fetch", "bundle", "rev-list", "for-each-ref", "merge-base",
                          "log", "diff", "merge-tree", "ls-remote", "fsck"):
            budgets = [timeout for command, timeout in observed if command[0] == operation]
            self.assertTrue(budgets, operation)
            self.assertEqual(set(budgets), {901}, operation)
        self.assertEqual([timeout for command, timeout in observed
                          if command[:3] == ["-c", "fetch.fsckObjects=true", "fetch"]], [901])
        self.assertEqual([timeout for command, timeout in observed if command[0] == "push"], [300])

    def test_long_budget_retention_failure_keeps_recovery_push_at_300(self):
        tool.plan_retirement(self.root, self.out, self.selection(), long_git_timeout_seconds=901)
        digest = tool.sha256(self.out / "plan.json")
        observed = []
        original_run = subprocess.run

        def observe(command, *args, **kwargs):
            if command[:2] == ["git", "-C"]:
                observed.append((command[3:], kwargs.get("timeout")))
            return original_run(command, *args, **kwargs)

        with patch.object(tool.subprocess, "run", observe):
            receipt = self.apply_with_main_race(digest)
        self.assertTrue(receipt["recoveryComplete"])
        self.assertEqual(receipt["branchesRestored"], ["merged"])
        self.assertEqual(receipt["longGitTimeoutSeconds"], 901)
        pushes = [(command, budget) for command, budget in observed if command[0] == "push"]
        self.assertEqual(len(pushes), 2)
        self.assertTrue(all(budget == 300 for _, budget in pushes))
        self.assertIn("--atomic", pushes[0][0])
        self.assertNotIn("--atomic", pushes[1][0])
        self.assertTrue(any(command[:3] == ["fetch", "--no-tags", "origin"] and budget == 901
                            for command, budget in observed))

    def test_invalid_or_changed_read_budget_fails_before_remote_access(self):
        selection = self.selection()
        before = tool.remote_heads(self.root)
        for budget in (0, -1, 7201, True, 1.5, "901", None):
            with self.subTest(budget=budget), patch.object(tool, "validated_remote_url") as validate:
                with self.assertRaisesRegex(tool.RefSafetyError, "integer from 1 to 7200"):
                    tool.plan_retirement(self.root, self.out, selection, long_git_timeout_seconds=budget)
                validate.assert_not_called()
                self.assertFalse(self.out.exists())
        tool.plan_retirement(self.root, self.out, selection, long_git_timeout_seconds=7200)
        digest = tool.sha256(self.out / "plan.json")
        with patch.object(tool, "validated_remote_url") as validate:
            with self.assertRaisesRegex(tool.RefSafetyError, "differs from the frozen plan"):
                tool.apply_retirement(self.root, self.out, digest, long_git_timeout_seconds=901)
            validate.assert_not_called()
        self.assertFalse((self.out / "receipt.json").exists())
        self.assertEqual(tool.remote_heads(self.root), before)
        with patch.object(tool.subprocess, "run") as run:
            with self.assertRaisesRegex(tool.RefSafetyError, "Every push"):
                tool.git(self.root, "push", "origin", ":refs/heads/merged", timeout_seconds=901)
            run.assert_not_called()


    def test_cli_freezes_explicit_budget_and_reuses_it_without_an_apply_override(self):
        import io
        from contextlib import redirect_stderr, redirect_stdout
        selection = self.home / "selection.json"
        selection.write_text(json.dumps(self.selection()))
        arguments = ["retirement", "plan", "--root", str(self.root), "--output", str(self.out),
                     "--selection", str(selection), "--batch-inventory", "--long-git-timeout-seconds", "901"]
        with patch.object(sys, "argv", arguments), patch.dict(os.environ, {"GITHUB_OUTPUT": ""}):
            with redirect_stdout(io.StringIO()):
                self.assertEqual(tool.main(), 0)
        plan = json.loads((self.out / "plan.json").read_text())
        self.assertTrue(plan["batchInventory"])
        self.assertEqual(plan["longGitTimeoutSeconds"], 901)
        self.assertIn("mergePreview", next(row for row in plan["branches"] if row["branch"] == "unmerged"))
        apply = ["retirement", "apply", "--root", str(self.root), "--output", str(self.out),
                 "--expected-plan-sha256", tool.sha256(self.out / "plan.json")]
        with patch.object(sys, "argv", apply + ["--batch-inventory"]):
            with patch.object(tool, "validated_remote_url") as validate:
                with self.assertRaisesRegex(tool.RefSafetyError, "only valid for planning"):
                    tool.main()
                validate.assert_not_called()
        for value in ("0", "7201", "nan"):
            with self.subTest(value=value), patch.object(sys, "argv", apply + [
                "--long-git-timeout-seconds", value,
            ]), patch.object(tool, "validated_remote_url") as validate, redirect_stderr(io.StringIO()):
                with self.assertRaises((tool.RefSafetyError, SystemExit)):
                    tool.main()
                validate.assert_not_called()
        with patch.object(sys, "argv", apply), redirect_stdout(io.StringIO()):
            self.assertEqual(tool.main(), 0)
        receipt = json.loads((self.out / "receipt.json").read_text())
        self.assertEqual(receipt["longGitTimeoutSeconds"], 901)
        self.assertEqual(receipt["branchesDeleted"], ["merged"])

    def test_invalid_frozen_budgets_are_rejected_and_older_verified_v2_defaults_to_300(self):
        plan, _ = self.prepare()
        before = tool.remote_heads(self.root)
        path = self.out / "plan.json"
        for field, value in (("longGitTimeoutSeconds", 0), ("longGitTimeoutSeconds", True),
                             ("longGitTimeoutSeconds", 7201), ("longGitTimeoutSeconds", "901"),
                             ("batchInventory", 1)):
            with self.subTest(field=field, value=value):
                changed = json.loads(json.dumps(plan))
                changed[field] = value
                path.write_text(json.dumps(changed))
                with patch.object(tool, "validated_remote_url") as validate:
                    with self.assertRaises(tool.RefSafetyError):
                        tool.apply_retirement(self.root, self.out, tool.sha256(path))
                    validate.assert_not_called()
                self.assertFalse((self.out / "receipt.json").exists())
                self.assertEqual(tool.remote_heads(self.root), before)
        plan.pop("longGitTimeoutSeconds")
        plan.pop("batchInventory")
        path.write_text(json.dumps(plan))
        receipt = tool.apply_retirement(self.root, self.out, tool.sha256(path))
        self.assertEqual(receipt["longGitTimeoutSeconds"], 300)
        self.assertEqual(receipt["branchesDeleted"], ["merged"])

    def read_budget_timeout_runner(self, stage):
        original_run = subprocess.run

        def time_out(command, *args, **kwargs):
            operation = command[3:] if command[:2] == ["git", "-C"] else []
            matched = (
                (stage == "origin-fetch" and operation[:3] == ["fetch", "--no-tags", "origin"])
                or (stage == "history" and len(operation) == 2 and operation[0] == "rev-list")
                or (stage == "bundle-create" and operation[:2] == ["bundle", "create"])
                or (stage == "restore-fetch" and operation[:3] == ["-c", "fetch.fsckObjects=true", "fetch"])
                or (stage == "strict-fsck" and operation[:2] == ["fsck", "--full"])
            )
            if matched:
                self.assertEqual(kwargs["timeout"], 1)
                return original_run([sys.executable, "-c", "import time; time.sleep(5)"],
                                    *args, **kwargs)
            return original_run(command, *args, **kwargs)

        return time_out

    def test_real_read_stage_timeouts_never_publish_a_plan_or_skip_cold_restore(self):
        selection = self.selection()
        before = tool.remote_heads(self.root)
        for stage in ("origin-fetch", "history", "bundle-create", "restore-fetch", "strict-fsck"):
            with self.subTest(stage=stage):
                output = self.home / f"timeout-{stage}"
                with patch.object(tool.subprocess, "run", self.read_budget_timeout_runner(stage)):
                    with self.assertRaises(subprocess.TimeoutExpired):
                        tool.plan_retirement(self.root, output, selection, batch_inventory=True,
                                             long_git_timeout_seconds=1)
                self.assertFalse((output / "plan.json").exists())
                self.assertFalse((output / "SHA256SUMS").exists())
                self.assertFalse(list(output.glob("independent-restore-*")))
                self.assertEqual(tool.remote_heads(self.root), before)

    def test_real_apply_fetch_timeout_does_not_attempt_any_deletion(self):
        tool.plan_retirement(self.root, self.out, self.selection(), long_git_timeout_seconds=1)
        before = tool.remote_heads(self.root)
        digest = tool.sha256(self.out / "plan.json")
        with patch.object(tool.subprocess, "run", self.read_budget_timeout_runner("origin-fetch")):
            with self.assertRaises(subprocess.TimeoutExpired):
                tool.apply_retirement(self.root, self.out, digest)
        self.assertFalse((self.out / "receipt.json").exists())
        self.assertEqual(tool.remote_heads(self.root), before)



    def test_skip_previews_preserves_frozen_refs_protection_and_independent_backup(self):
        main = tool.remote_heads(self.root)["main"]
        tool.git(self.remote, "update-ref", "refs/heads/hia/keep", main)
        tool.git(self.remote, "update-ref", "refs/heads/ordinary-kept", main)
        before = tool.remote_heads(self.root)
        selection = self.selection()
        selection["excludedBranches"]["ordinary-kept"] = selection["branches"].pop("ordinary-kept")
        normal = tool.plan_retirement(self.root, self.out, selection)
        skipped_output = self.home / "skipped-backup"
        original_git = tool.git

        def no_preview_commands(root, *args, **kwargs):
            self.assertNotIn(args[0], ("diff", "merge-tree"))
            return original_git(root, *args, **kwargs)

        with patch.object(tool, "git", no_preview_commands):
            skipped = tool.plan_retirement(
                self.root, skipped_output, selection,
                skip_unmerged_previews=True,
            )
        normal_rows = {row["branch"]: row for row in normal["branches"]}
        self.assertFalse(normal["skipUnmergedPreviews"])
        self.assertIn("mergePreview", normal_rows["unmerged"])
        self.assertEqual(normal_rows["unmerged"]["changedPaths"], ["unique.txt"])
        self.assertTrue(skipped["skipUnmergedPreviews"])
        self.assertEqual(skipped["backupVerification"], normal["backupVerification"])
        self.assertTrue(skipped["backupVerification"]["independent"])
        for row in skipped["branches"]:
            expected = dict(normal_rows[row["branch"]])
            actual = dict(row)
            if not row["ancestorOfMain"]:
                self.assertEqual(actual.pop("unmergedPreviewStatus"), "skipped_by_request")
                for key in ("changedPaths", "mergePreview", "mergePreviewClean"):
                    self.assertNotIn(key, actual)
                    expected.pop(key, None)
            self.assertEqual(actual, expected)
        receipt = tool.apply_retirement(
            self.root, skipped_output, tool.sha256(skipped_output / "plan.json"),
        )
        self.assertEqual(receipt["branchesDeleted"], ["merged"])
        self.assertEqual(tool.remote_heads(self.root), {k: v for k, v in before.items() if k != "merged"})

    def test_cli_skip_previews_is_plan_only_and_changed_heads_remain_protected(self):
        import io
        from contextlib import redirect_stdout
        selection = self.home / "selection.json"
        selection.write_text(json.dumps(self.selection()))
        arguments = ["retirement", "plan", "--root", str(self.root),
                     "--output", str(self.out), "--selection", str(selection),
                     "--skip-unmerged-previews"]
        with patch.object(sys, "argv", arguments), patch.dict(os.environ, {"GITHUB_OUTPUT": ""}):
            with redirect_stdout(io.StringIO()):
                self.assertEqual(tool.main(), 0)
        plan = json.loads((self.out / "plan.json").read_text())
        digest = tool.sha256(self.out / "plan.json")
        self.assertTrue(plan["skipUnmergedPreviews"])
        before = tool.remote_heads(self.root)
        arguments[1] = "apply"
        arguments += ["--expected-plan-sha256", digest]
        with patch.object(sys, "argv", arguments):
            with self.assertRaisesRegex(tool.RefSafetyError, "only valid when planning"):
                tool.main()
        self.assertEqual(tool.remote_heads(self.root), before)
        tool.git(self.remote, "update-ref", "refs/heads/merged", before["unmerged"])
        receipt = tool.apply_retirement(self.root, self.out, digest)
        self.assertEqual(receipt["branchesDeleted"], [])
        self.assertIn({"branch": "merged", "reason": "ref_changed_or_absent"}, receipt["skipped"])
        self.assertEqual(tool.remote_heads(self.root)["merged"], before["unmerged"])


if __name__ == "__main__":
    unittest.main()
