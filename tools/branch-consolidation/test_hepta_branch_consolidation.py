"""Real local Git remotes exercise backup, ancestry, races and atomic deletion."""
from pathlib import Path
import json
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


if __name__ == "__main__":
    unittest.main()
