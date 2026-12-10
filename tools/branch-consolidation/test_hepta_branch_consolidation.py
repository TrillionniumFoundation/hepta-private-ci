"""Real local Git remotes exercise backup, ancestry, races and atomic deletion."""
from pathlib import Path
import json
import subprocess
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

    def test_shared_baseline_hia_is_preserved_conservatively(self):
        (self.root / "baseline.hia").write_text("shared source\n")
        tool.git(self.root, "add", ".")
        tool.git(self.root, "commit", "-m", "shared baseline")
        tool.git(self.root, "push", "origin", "main")
        self.baseline = tool.remote_heads(self.root)["main"]
        tool.git(self.root, "branch", "rust-work")
        tool.git(self.root, "push", "origin", "rust-work")
        _, digest = self.prepare()
        receipt = tool.apply_retirement(self.root, self.out, digest)
        self.assertEqual(receipt["branchesDeleted"], ["merged"])
        self.assertIn("rust-work", tool.remote_heads(self.root))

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

    def test_remote_inventory_bound_still_refuses_excessive_counts(self):
        with patch.object(tool, "MAX_BRANCHES", 2):
            with self.assertRaisesRegex(tool.RefSafetyError, "excessive branch count"):
                tool.remote_heads(self.root)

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
            with self.assertRaisesRegex(tool.RefSafetyError, "Main retention"):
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
            with self.assertRaisesRegex(tool.RefSafetyError, "Main retention"):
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
            with self.assertRaisesRegex(tool.RefSafetyError, "Main retention"):
                tool.apply_retirement(self.root, self.out, digest)
        self.assertTrue(failed_observation)
        self.assertEqual(tool.remote_heads(self.root)["merged"], plan["main"])
        receipt = json.loads((self.out / "receipt.json").read_text())
        self.assertIsNone(receipt["branchesDeletedBeforeRecovery"])
        self.assertTrue(receipt["recoveryComplete"])

    def test_merged_nested_hia_source_is_preserved_under_an_ordinary_name(self):
        name = "codex/platform-worker"
        tool.git(self.root, "switch", "-c", name)
        native = self.root / "native" / "runtime"
        native.mkdir(parents=True)
        (native / "program.hepta").write_text("HIA source fixture\n")
        tool.git(self.root, "add", "native")
        tool.git(self.root, "commit", "-m", "nested native source")
        tool.git(self.root, "push", "origin", name)
        tool.git(self.root, "switch", "main")
        tool.git(self.root, "merge", "--ff-only", name)
        tool.git(self.root, "push", "origin", "main")
        before = tool.remote_heads(self.root)
        plan, digest = self.prepare()
        row = next(row for row in plan["branches"] if row["branch"] == name)
        self.assertTrue(row["ancestorOfMain"])
        self.assertEqual(row["disposition"], "keep_hia")
        receipt = tool.apply_retirement(self.root, self.out, digest)
        self.assertEqual(receipt["branchesDeleted"], ["merged"])
        self.assertEqual(
            tool.remote_heads(self.root),
            {branch: sha for branch, sha in before.items() if branch != "merged"},
        )
        self.assertTrue(receipt["preservedHeadsUnchanged"])

    def test_merged_empty_hia_tree_is_preserved_under_an_ordinary_name(self):
        name = "codex/platform-empty"
        empty_tree = subprocess.run(
            ["git", "-C", str(self.root), "mktree"],
            input="", text=True, capture_output=True, check=True,
        ).stdout.strip()
        entries = tool.git(self.root, "ls-tree", "HEAD").stdout
        tree = subprocess.run(
            ["git", "-C", str(self.root), "mktree"],
            input=entries + f"040000 tree {empty_tree}\thia\n",
            text=True, capture_output=True, check=True,
        ).stdout.strip()
        sha = tool.git(
            self.root, "commit-tree", tree, "-p", "HEAD", "-m", "empty HIA tree",
        ).stdout.strip()
        tool.git(self.root, "push", "origin", f"{sha}:refs/heads/{name}", f"{sha}:refs/heads/main")
        before = tool.remote_heads(self.root)
        plan, digest = self.prepare()
        row = next(row for row in plan["branches"] if row["branch"] == name)
        self.assertEqual(row["disposition"], "keep_hia")
        receipt = tool.apply_retirement(self.root, self.out, digest)
        self.assertEqual(receipt["branchesDeleted"], ["merged"])
        self.assertEqual(
            tool.remote_heads(self.root),
            {branch: head for branch, head in before.items() if branch != "merged"},
        )

    def test_unnamed_hepta_history_survives_net_zero_diff_and_ours_merge(self):
        name = "feature/new-language"
        tool.git(self.root, "switch", "-c", name)
        source = self.root / "program.hepta"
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


    def test_later_batch_main_replacement_restores_all_attempted_heads(self):
        tool.git(self.root, "branch", "merged-a")
        tool.git(self.root, "push", "origin", "merged-a")
        plan, digest = self.prepare()
        replacement = self.remote_commit()
        original_git = tool.git
        pushed = 0

        def replace_during_second_batch(root, *args, **kwargs):
            nonlocal pushed
            if args and args[0] == "push" and "--atomic" in args:
                pushed += 1
                if pushed == 2:
                    original_git(self.remote, "update-ref", "refs/heads/main", replacement)
            return original_git(root, *args, **kwargs)

        with patch.object(tool, "DELETE_BATCH_SIZE", 1), patch.object(
            tool, "git", replace_during_second_batch,
        ):
            with self.assertRaisesRegex(tool.RefSafetyError, "Main retention"):
                tool.apply_retirement(self.root, self.out, digest)
        receipt = json.loads((self.out / "receipt.json").read_text())
        self.assertEqual(pushed, 2)
        self.assertEqual(receipt["branchesDeletedBeforeRecovery"], ["merged", "merged-a"])
        self.assertEqual(receipt["branchesRestored"], ["merged", "merged-a"])
        self.assertEqual(receipt["branchesDeleted"], [])
        self.assertTrue(receipt["recoveryComplete"])
        heads = tool.remote_heads(self.root)
        self.assertEqual({name: heads[name] for name in ("merged", "merged-a")},
                         {"merged": plan["main"], "merged-a": plan["main"]})
        self.assertEqual(heads["main"], replacement)

    def test_main_replacement_between_batches_restores_prior_completed_batch(self):
        tool.git(self.root, "branch", "merged-a")
        tool.git(self.root, "push", "origin", "merged-a")
        plan, digest = self.prepare()
        replacement = self.remote_commit()
        original_git = tool.git
        pushed = False
        replaced = False

        def replace_before_next_batch(root, *args, **kwargs):
            nonlocal pushed, replaced
            if args and args[0] == "push" and "--atomic" in args:
                pushed = True
            elif args and args[0] == "fetch" and pushed and not replaced:
                replaced = True
                original_git(self.remote, "update-ref", "refs/heads/main", replacement)
            return original_git(root, *args, **kwargs)

        with patch.object(tool, "DELETE_BATCH_SIZE", 1), patch.object(
            tool, "git", replace_before_next_batch,
        ):
            with self.assertRaisesRegex(tool.RefSafetyError, "Main retention"):
                tool.apply_retirement(self.root, self.out, digest)
        receipt = json.loads((self.out / "receipt.json").read_text())
        self.assertTrue(replaced)
        self.assertEqual([batch["requested"] for batch in receipt["batches"]], [["merged"]])
        self.assertEqual(receipt["branchesRestored"], ["merged"])
        self.assertEqual(receipt["branchesDeleted"], [])
        self.assertEqual(tool.remote_heads(self.root)["merged"], plan["main"])
        self.assertIn("merged-a", tool.remote_heads(self.root))

    def test_uncertain_push_stops_batches_and_records_observed_absence(self):
        tool.git(self.root, "branch", "merged-a")
        tool.git(self.root, "branch", "merged-b")
        tool.git(self.root, "push", "origin", "merged-a", "merged-b")
        _, digest = self.prepare()
        original_git = tool.git
        pushed = 0

        def lose_push_response(root, *args, **kwargs):
            nonlocal pushed
            result = original_git(root, *args, **kwargs)
            if args and args[0] == "push" and "--atomic" in args:
                pushed += 1
                if pushed == 2:
                    raise subprocess.TimeoutExpired(["git", *args], 300)
            return result

        with patch.object(tool, "DELETE_BATCH_SIZE", 1), patch.object(tool, "git", lose_push_response):
            with self.assertRaisesRegex(tool.RefSafetyError, "outcome could not be confirmed"):
                tool.apply_retirement(self.root, self.out, digest)
        receipt = json.loads((self.out / "receipt.json").read_text())
        self.assertEqual([batch["requested"] for batch in receipt["batches"]],
                         [["merged"], ["merged-a"]])
        self.assertEqual(receipt["branchesDeleted"], ["merged", "merged-a"])
        self.assertEqual(receipt["batches"][1]["status"], "outcome_unknown")
        self.assertNotIn("pushExitCode", receipt)
        self.assertTrue(receipt["deletionStateKnown"])
        self.assertTrue(receipt["retentionVerifiedAfterPush"])
        self.assertIn("merged-b", tool.remote_heads(self.root))
        self.assertNotIn("restorationAttempts", receipt)

    def test_concurrently_advanced_excluded_head_is_reported_and_not_overwritten(self):
        name = "feature/HiA-native"
        tool.git(self.root, "branch", name)
        tool.git(self.root, "push", "origin", name)
        selection = self.selection()
        selection["excludedBranches"][name] = selection["branches"].pop(name)
        _, digest = self.prepare(selection)
        original_git = tool.git
        concurrent = tool.remote_heads(self.root)["unmerged"]

        def advance_excluded(root, *args, **kwargs):
            if args and args[0] == "push" and "--atomic" in args:
                original_git(self.remote, "update-ref", f"refs/heads/{name}", concurrent)
            return original_git(root, *args, **kwargs)

        with patch.object(tool, "git", advance_excluded):
            receipt = tool.apply_retirement(self.root, self.out, digest)
        self.assertEqual(receipt["branchesDeleted"], ["merged"])
        self.assertEqual(tool.remote_heads(self.root)[name], concurrent)
        self.assertFalse(receipt["preservedHeadsUnchanged"])


if __name__ == "__main__":
    unittest.main()
