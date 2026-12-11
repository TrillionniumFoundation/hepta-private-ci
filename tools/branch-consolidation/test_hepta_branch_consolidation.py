"""Real local Git remotes exercise backup, ancestry, races and atomic deletion."""
from contextlib import redirect_stderr
from contextlib import redirect_stdout
from pathlib import Path
import io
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
        self.out = self.home / "backup"

    def prepare(self):
        plan = tool.plan_retirement(self.root, self.out)
        return plan, tool.sha256(self.out / "plan.json")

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

        from unittest.mock import patch
        with patch.object(tool, "git", racing_git):
            with self.assertRaises(tool.RefSafetyError):
                tool.apply_retirement(self.root, self.out, digest)
        self.assertIn("merged", tool.remote_heads(self.root))
        receipt = json.loads((self.out / "receipt.json").read_text())
        self.assertEqual(receipt["branchesDeleted"], [])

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

    def test_branch_created_after_plan_is_not_touched(self):
        _, digest = self.prepare()
        tool.git(self.root, "branch", "brand-new")
        tool.git(self.root, "push", "origin", "brand-new")
        tool.apply_retirement(self.root, self.out, digest)
        self.assertIn("brand-new", tool.remote_heads(self.root))

    def test_merged_hia_name_is_preserved_without_source_changes(self):
        name = "codex/HIA-native"
        tool.git(self.root, "branch", name)
        tool.git(self.root, "push", "origin", name)
        expected = tool.remote_heads(self.root)[name]
        plan, digest = self.prepare()
        row = next(row for row in plan["branches"] if row["branch"] == name)
        self.assertEqual(row["disposition"], "keep_preserved")
        receipt = tool.apply_retirement(self.root, self.out, digest)
        self.assertEqual(tool.remote_heads(self.root)[name], expected)
        self.assertEqual(receipt["branchesDeleted"], ["merged"])
        self.assertTrue(receipt["preservedHeadsUnchanged"])

    def test_merged_hia_source_is_preserved_under_an_ordinary_name(self):
        tool.git(self.root, "switch", "-c", "codex/platform-work")
        (self.root / "hia").mkdir()
        (self.root / "hia" / "program.hepta").write_text("HIA source fixture\n")
        tool.git(self.root, "add", "hia")
        tool.git(self.root, "commit", "-m", "native source")
        tool.git(self.root, "push", "origin", "codex/platform-work")
        expected = tool.remote_heads(self.root)["codex/platform-work"]
        tool.git(self.root, "switch", "main")
        tool.git(self.root, "merge", "--ff-only", "codex/platform-work")
        tool.git(self.root, "push", "origin", "main")
        plan, digest = self.prepare()
        row = next(row for row in plan["branches"] if row["branch"] == "codex/platform-work")
        self.assertTrue(row["ancestorOfMain"])
        self.assertEqual(row["preservationReason"], "hia_source_tree")
        tool.apply_retirement(self.root, self.out, digest)
        self.assertEqual(tool.remote_heads(self.root)["codex/platform-work"], expected)

    def test_explicit_preservation_is_bound_to_the_plan(self):
        plan = tool.plan_retirement(self.root, self.out, preserve_branches=("merged",))
        self.assertEqual(plan["preserveBranches"], ["merged"])
        before = tool.remote_heads(self.root)
        receipt = tool.apply_retirement(self.root, self.out, tool.sha256(self.out / "plan.json"))
        self.assertEqual(receipt["branchesDeleted"], [])
        self.assertEqual(tool.remote_heads(self.root), before)

    def test_unknown_preserved_name_refuses_to_plan(self):
        with self.assertRaisesRegex(tool.RefSafetyError, "absent from the inventory"):
            tool.plan_retirement(self.root, self.out, preserve_branches=("misspelled",))

    def test_apply_rechecks_hia_for_a_legacy_plan(self):
        name = "codex/hia-native"
        tool.git(self.root, "branch", name)
        tool.git(self.root, "push", "origin", name)
        plan, _ = self.prepare()
        plan.pop("preserveBranches")
        for row in plan["branches"]:
            if row["branch"] == name:
                row["disposition"] = "eligible_merged"
                row.pop("preservationReason")
        path = self.out / "plan.json"
        path.write_text(json.dumps(plan))
        before = tool.remote_heads(self.root)[name]
        receipt = tool.apply_retirement(self.root, self.out, tool.sha256(path))
        self.assertEqual(receipt["branchesDeleted"], ["merged"])
        self.assertEqual(tool.remote_heads(self.root)[name], before)

    def test_inventory_accepts_more_than_one_thousand_real_remote_refs(self):
        sha = tool.remote_heads(self.root)["main"]
        updates = "".join(f"create refs/heads/batch/{i} {sha}\n" for i in range(1001))
        subprocess.run(["git", "-C", str(self.remote), "update-ref", "--stdin"],
                       input=updates, text=True, check=True, capture_output=True)
        self.assertEqual(len(tool.remote_heads(self.root)), 1004)

    def test_remote_inventory_bound_still_refuses_excessive_counts(self):
        from unittest.mock import patch
        with patch.object(tool, "MAX_REMOTE_HEADS", 2):
            with self.assertRaisesRegex(tool.RefSafetyError, "excessive branch count"):
                tool.remote_heads(self.root)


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

    def test_push_destination_is_rechecked_immediately_before_deletion(self):
        _, digest = self.prepare()
        before = tool.remote_heads(self.root)
        original_default = tool.remote_default

        def move_push_destination(root):
            result = original_default(root)
            tool.git(root, "remote", "set-url", "--push", "origin", str(self.home / "other.git"))
            return result

        with patch.object(tool, "remote_default", move_push_destination):
            with self.assertRaisesRegex(tool.RefSafetyError, "was not sent"):
                tool.apply_retirement(self.root, self.out, digest)
        receipt = json.loads((self.out / "receipt.json").read_text())
        self.assertFalse(receipt["pushAttempted"])
        self.assertEqual(receipt["branchesDeleted"], [])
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
            tool.plan_retirement(shallow, self.out)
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

    def test_skip_previews_preserves_frozen_refs_protection_and_independent_backup(self):
        main = tool.remote_heads(self.root)["main"]
        tool.git(self.remote, "update-ref", "refs/heads/hia/keep", main)
        tool.git(self.remote, "update-ref", "refs/heads/ordinary-kept", main)
        before = tool.remote_heads(self.root)
        preserved = ("ordinary-kept",)
        normal = tool.plan_retirement(self.root, self.out, preserve_branches=preserved)
        skipped_output = self.home / "skipped-backup"
        original_git = tool.git

        def no_preview_commands(root, *args, **kwargs):
            self.assertNotIn(args[0], ("diff", "merge-tree"))
            return original_git(root, *args, **kwargs)

        with patch.object(tool, "git", no_preview_commands):
            skipped = tool.plan_retirement(
                self.root, skipped_output, preserve_branches=preserved,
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
        arguments = ["retirement", "plan", "--root", str(self.root),
                     "--output", str(self.out), "--skip-unmerged-previews"]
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

    def test_skip_analysis_preserves_real_ancestry_protection_backup_and_exact_deletion(self):
        main = tool.remote_heads(self.root)["main"]
        tool.git(self.remote, "update-ref", "refs/heads/hia/keep", main)
        tool.git(self.remote, "update-ref", "refs/heads/ordinary-kept", main)
        tool.git(self.root, "switch", "-c", "ordinary-platform", "unmerged")
        (self.root / "hia").mkdir()
        (self.root / "hia" / "program.hepta").write_text("preserved source\n")
        tool.git(self.root, "add", "hia")
        tool.git(self.root, "commit", "-m", "unmerged HIA source")
        tool.git(self.root, "push", "origin", "ordinary-platform")
        tool.git(self.root, "switch", "main")
        before = tool.remote_heads(self.root)
        original_git = tool.git
        calls = []

        def recording_git(root, *args, **kwargs):
            calls.append(args)
            return original_git(root, *args, **kwargs)

        with patch.object(tool, "git", recording_git):
            normal = tool.plan_retirement(
                self.root, self.out, preserve_branches=("ordinary-kept",),
            )
        self.assertTrue(any(args[:2] == ("merge-base", "--all") for args in calls))
        calls.clear()
        fast_output = self.home / "fast-backup"
        with patch.object(tool, "git", recording_git):
            fast = tool.plan_retirement(
                self.root, fast_output, preserve_branches=("ordinary-kept",),
                skip_unmerged_previews=True, skip_unmerged_analysis=True,
            )
        self.assertFalse(any(args[:2] == ("merge-base", "--all") for args in calls))
        self.assertFalse(any(args[0] in ("diff", "merge-tree") for args in calls))
        self.assertCountEqual(
            [args[2] for args in calls if args[:2] == ("merge-base", "--is-ancestor")],
            list(before.values()),
        )
        self.assertIn(("fsck", "--full", "--strict", "--no-reflogs"), calls)
        self.assertFalse(normal["skipUnmergedAnalysis"])
        self.assertTrue(fast["skipUnmergedAnalysis"])
        self.assertEqual(fast["backupVerification"], normal["backupVerification"])
        self.assertTrue(fast["backupVerified"])
        self.assertTrue(fast["backupVerification"]["independent"])
        self.assertEqual(fast["backupVerification"]["frozenHeadCount"], len(before))
        diagnostics = {
            "mergeBases", "changedPaths", "mergePreviewClean", "mergePreview",
            "unmergedPreviewStatus", "unmergedAnalysisStatus",
        }
        normal_rows = {row["branch"]: row for row in normal["branches"]}
        for row in fast["branches"]:
            expected = normal_rows[row["branch"]]
            self.assertEqual(
                {key: value for key, value in row.items() if key not in diagnostics},
                {key: value for key, value in expected.items() if key not in diagnostics},
            )
            if not row["ancestorOfMain"]:
                self.assertEqual(row["unmergedAnalysisStatus"], "skipped_by_request")
                self.assertEqual(row["unmergedPreviewStatus"], "skipped_with_analysis")
                for key in diagnostics - {"unmergedAnalysisStatus", "unmergedPreviewStatus"}:
                    self.assertNotIn(key, row)
                self.assertNotEqual(row["disposition"], "eligible_merged")
        calls.clear()
        with patch.object(tool, "git", recording_git):
            receipt = tool.apply_retirement(
                self.root, fast_output, tool.sha256(fast_output / "plan.json"),
            )
        self.assertEqual(receipt["branchesDeleted"], ["merged"])
        self.assertTrue(receipt["preservedHeadsUnchanged"])
        self.assertEqual(
            tool.remote_heads(self.root), {name: sha for name, sha in before.items() if name != "merged"},
        )
        self.assertEqual([args for args in calls if args[0] == "push"], [(
            "push", "--atomic", "--porcelain",
            f"--force-with-lease=refs/heads/merged:{before['merged']}",
            "origin", ":refs/heads/merged",
        )])

    def test_skip_analysis_still_rejects_remote_movement_before_backup(self):
        before = tool.remote_heads(self.root)
        replacement = self.remote_commit(parent=before["unmerged"])
        original_git = tool.git
        inventory_reads = 0

        def racing_git(root, *args, **kwargs):
            nonlocal inventory_reads
            if args == ("ls-remote", "--heads", "origin"):
                inventory_reads += 1
                if inventory_reads == 2:
                    original_git(self.remote, "update-ref", "refs/heads/unmerged", replacement)
            return original_git(root, *args, **kwargs)

        with patch.object(tool, "git", racing_git):
            with self.assertRaisesRegex(tool.RefSafetyError, "Remote changed before backup"):
                tool.plan_retirement(self.root, self.out, skip_unmerged_analysis=True)
        self.assertEqual(inventory_reads, 2)
        self.assertFalse((self.out / "all-branches.bundle").exists())
        self.assertFalse((self.out / "plan.json").exists())
        self.assertEqual(tool.remote_heads(self.root), {**before, "unmerged": replacement})

    def test_cli_skip_analysis_records_omission_and_rejects_apply_before_remote_access(self):
        arguments = ["retirement", "plan", "--root", str(self.root),
                     "--output", str(self.out), "--skip-unmerged-analysis"]
        with patch.object(sys, "argv", arguments), patch.dict(os.environ, {"GITHUB_OUTPUT": ""}):
            with redirect_stdout(io.StringIO()):
                self.assertEqual(tool.main(), 0)
        plan = json.loads((self.out / "plan.json").read_text())
        self.assertTrue(plan["skipUnmergedAnalysis"])
        self.assertFalse(plan["skipUnmergedPreviews"])
        unmerged = next(row for row in plan["branches"] if row["branch"] == "unmerged")
        self.assertEqual(unmerged["unmergedAnalysisStatus"], "skipped_by_request")
        self.assertNotIn("mergeBases", unmerged)
        before = tool.remote_heads(self.root)
        arguments[1] = "apply"
        arguments += ["--expected-plan-sha256", tool.sha256(self.out / "plan.json")]
        with patch.object(sys, "argv", arguments), patch.object(tool, "validated_remote_url") as validate:
            with self.assertRaisesRegex(tool.RefSafetyError, "--skip-unmerged-analysis is only valid"):
                tool.main()
        validate.assert_not_called()
        self.assertEqual(tool.remote_heads(self.root), before)

    def test_batch_inventory_matches_all_rows_and_backup_for_merge_and_unrelated_heads(self):
        tool.git(self.root, "switch", "-c", "merged-side")
        (self.root / "side.txt").write_text("second-parent source\n")
        tool.git(self.root, "add", ".")
        tool.git(self.root, "commit", "-m", "side")
        tool.git(self.root, "switch", "main")
        tool.git(self.root, "merge", "--no-ff", "merged-side", "-m", "retain both parents")
        self.assertEqual(len(tool.git(self.root, "rev-list", "--parents", "-n", "1", "main").stdout.split()), 3)
        tool.git(self.root, "push", "origin", "main", "merged-side")
        main = tool.remote_heads(self.root)["main"]
        tool.git(self.remote, "update-ref", "refs/heads/hia/keep", main)
        tool.git(self.remote, "update-ref", "refs/heads/ordinary-kept", main)
        unrelated = self.remote_commit()
        tool.git(self.remote, "update-ref", "refs/heads/unrelated", unrelated)
        tool.git(self.root, "switch", "-c", "ordinary-platform", "unmerged")
        (self.root / "hia").mkdir()
        (self.root / "hia" / "program.hepta").write_text("preserved source\n")
        tool.git(self.root, "add", "hia")
        tool.git(self.root, "commit", "-m", "ordinary name with HIA source")
        tool.git(self.root, "push", "origin", "ordinary-platform")
        tool.git(self.root, "switch", "main")
        tool.git(self.root, "symbolic-ref", "refs/remotes/origin/HEAD", "refs/remotes/origin/main")
        tool.git(self.root, "update-ref", "refs/remotes/origin/stale-local", main)
        before = tool.remote_heads(self.root)
        original_git = tool.git
        calls = []

        def recording_git(root, *args, **kwargs):
            calls.append((root, args))
            return original_git(root, *args, **kwargs)

        for skip_analysis in (False, True):
            with self.subTest(skip_analysis=skip_analysis):
                normal = tool.plan_retirement(
                    self.root, self.home / f"normal-{skip_analysis}",
                    preserve_branches=("ordinary-kept",),
                    skip_unmerged_analysis=skip_analysis,
                )
                calls.clear()
                batched_output = self.home / f"batch-{skip_analysis}"
                with patch.object(tool, "git", recording_git):
                    batched = tool.plan_retirement(
                        self.root, batched_output, preserve_branches=("ordinary-kept",),
                        skip_unmerged_analysis=skip_analysis, batch_inventory=True,
                    )
                self.assertFalse(normal["batchInventory"])
                self.assertTrue(batched["batchInventory"])
                self.assertEqual(batched["branches"], normal["branches"])
                self.assertEqual(batched["backupVerification"], normal["backupVerification"])
                self.assertTrue(batched["backupVerified"])
                self.assertTrue(batched["backupVerification"]["independent"])
                source_calls = [args for root, args in calls if root == self.root]
                self.assertEqual([args for args in source_calls if args[0] == "for-each-ref"], [(
                    "for-each-ref",
                    "--format=%(refname)%00%(objectname)%00%(objecttype)%00%(tree)",
                    "refs/remotes/origin/",
                )])
                self.assertEqual(source_calls.count(("rev-list", main)), 1)
                self.assertFalse(any(args[:2] == ("merge-base", "--is-ancestor") for args in source_calls))
                self.assertTrue(any(args == ("fsck", "--full", "--strict", "--no-reflogs") for _, args in calls))
                rows = {row["branch"]: row for row in batched["branches"]}
                self.assertTrue(rows["merged-side"]["ancestorOfMain"])
                self.assertFalse(rows["unrelated"]["ancestorOfMain"])
                self.assertEqual(rows["unrelated"]["disposition"], "keep_unmerged")
                self.assertEqual(rows["hia/keep"]["preservationReason"], "hia_branch_name")
                self.assertEqual(rows["ordinary-platform"]["preservationReason"], "hia_source_tree")
                self.assertEqual(rows["ordinary-kept"]["preservationReason"], "explicit_preservation")
                self.assertNotIn("stale-local", rows)
                self.assertNotIn("HEAD", rows)
                if skip_analysis:
                    self.assertNotIn("mergeBases", rows["unrelated"])
                else:
                    self.assertEqual(rows["unrelated"]["mergeBases"], [])
        calls.clear()
        with patch.object(tool, "git", recording_git):
            receipt = tool.apply_retirement(
                self.root, batched_output, tool.sha256(batched_output / "plan.json"),
            )
        eligible = ["merged", "merged-side"]
        self.assertEqual(receipt["branchesDeleted"], eligible)
        self.assertTrue(receipt["preservedHeadsUnchanged"])
        self.assertEqual(tool.remote_heads(self.root), {k: v for k, v in before.items() if k not in eligible})
        self.assertEqual([args for _, args in calls if args[0] == "push"], [tuple(
            ["push", "--atomic", "--porcelain"]
            + [f"--force-with-lease=refs/heads/{name}:{before[name]}" for name in eligible]
            + ["origin"] + [f":refs/heads/{name}" for name in eligible]
        )])

    def test_batch_inventory_rejects_real_tracking_ref_mismatch(self):
        before = tool.remote_heads(self.root)
        original_git = tool.git
        changed = False

        def changed_tracking_git(root, *args, **kwargs):
            nonlocal changed
            if root == self.root and args[0] == "for-each-ref" and not changed:
                changed = True
                original_git(self.root, "update-ref", "refs/remotes/origin/merged", before["unmerged"])
            return original_git(root, *args, **kwargs)

        with patch.object(tool, "git", changed_tracking_git):
            with self.assertRaisesRegex(tool.RefSafetyError, "Remote changed during inventory"):
                tool.plan_retirement(self.root, self.out, batch_inventory=True)
        self.assertTrue(changed)
        self.assertFalse((self.out / "all-branches.bundle").exists())
        self.assertFalse((self.out / "plan.json").exists())
        self.assertEqual(tool.remote_heads(self.root), before)

    def test_batch_inventory_rejects_real_noncommit_remote_heads(self):
        before = tool.remote_heads(self.root)
        blob = tool.git(self.remote, "hash-object", "-w", "--stdin", input_text="not a commit\n").stdout.strip()
        tree = tool.git(self.remote, "rev-parse", "main^{tree}").stdout.strip()
        for kind, sha in (("blob", blob), ("tree", tree)):
            with self.subTest(kind=kind):
                # A malformed server can advertise an arbitrary loose head.
                # Real fetch and for-each-ref must inspect and reject its type.
                bad_ref = self.remote / "refs" / "heads" / "noncommit"
                bad_ref.write_text(sha + "\n")
                output = self.home / f"noncommit-{kind}"
                with self.assertRaisesRegex(tool.RefSafetyError, "must identify a commit and tree"):
                    tool.plan_retirement(self.root, output, batch_inventory=True)
                self.assertFalse((output / "all-branches.bundle").exists())
                self.assertFalse((output / "plan.json").exists())
                self.assertEqual(tool.remote_heads(self.root), {**before, "noncommit": sha})
                bad_ref.unlink()

    def test_batch_inventory_still_rejects_live_remote_movement(self):
        before = tool.remote_heads(self.root)
        replacement = self.remote_commit(parent=before["unmerged"])
        original_git = tool.git
        inventory_reads = 0

        def racing_git(root, *args, **kwargs):
            nonlocal inventory_reads
            if args == ("ls-remote", "--heads", "origin"):
                inventory_reads += 1
                if inventory_reads == 2:
                    original_git(self.remote, "update-ref", "refs/heads/unmerged", replacement)
            return original_git(root, *args, **kwargs)

        with patch.object(tool, "git", racing_git):
            with self.assertRaisesRegex(tool.RefSafetyError, "Remote changed before backup"):
                tool.plan_retirement(
                    self.root, self.out, batch_inventory=True, skip_unmerged_analysis=True,
                )
        self.assertEqual(inventory_reads, 2)
        self.assertFalse((self.out / "all-branches.bundle").exists())
        self.assertFalse((self.out / "plan.json").exists())
        self.assertEqual(tool.remote_heads(self.root), {**before, "unmerged": replacement})

    def test_cli_batch_inventory_is_plan_only_and_keeps_default_diagnostics(self):
        arguments = ["retirement", "plan", "--root", str(self.root),
                     "--output", str(self.out), "--batch-inventory"]
        with patch.object(sys, "argv", arguments), patch.dict(os.environ, {"GITHUB_OUTPUT": ""}):
            with redirect_stdout(io.StringIO()):
                self.assertEqual(tool.main(), 0)
        plan = json.loads((self.out / "plan.json").read_text())
        self.assertTrue(plan["batchInventory"])
        self.assertFalse(plan["skipUnmergedAnalysis"])
        unmerged = next(row for row in plan["branches"] if row["branch"] == "unmerged")
        self.assertIn("mergePreview", unmerged)
        before = tool.remote_heads(self.root)
        arguments[1] = "apply"
        arguments += ["--expected-plan-sha256", tool.sha256(self.out / "plan.json")]
        with patch.object(sys, "argv", arguments), patch.object(tool, "validated_remote_url") as validate:
            with self.assertRaisesRegex(tool.RefSafetyError, "--batch-inventory is only valid"):
                tool.main()
        validate.assert_not_called()
        self.assertEqual(tool.remote_heads(self.root), before)

    def test_long_timeout_reaches_backup_and_apply_without_extending_pushes(self):
        observed = []
        original_run = subprocess.run

        def recording_run(command, *args, **kwargs):
            if command[:2] == ["git", "-C"]:
                observed.append((command[3:], kwargs.get("timeout")))
            return original_run(command, *args, **kwargs)

        with patch.object(tool.subprocess, "run", recording_run):
            plan = tool.plan_retirement(
                self.root, self.out, long_git_timeout_seconds=901,
            )
            receipt = tool.apply_retirement(
                self.root, self.out, tool.sha256(self.out / "plan.json"),
                long_git_timeout_seconds=902,
            )
        self.assertTrue(plan["backupVerification"]["independent"])
        self.assertEqual(plan["longGitTimeoutSeconds"], 901)
        self.assertEqual(receipt["longGitTimeoutSeconds"], 902)
        self.assertEqual(receipt["branchesDeleted"], ["merged"])
        for prefix, expected in (
            (["fetch", "--no-tags", "origin"], [901, 902]),
            (["bundle", "create"], [901]),
            (["bundle", "verify"], [901, 902]),
            (["-c", "fetch.fsckObjects=true", "fetch"], [901]),
            (["fsck", "--full", "--strict", "--no-reflogs"], [901]),
            (["rev-list", "--objects", "--no-object-names", "--stdin"], [901, 901]),
            (["push", "--atomic", "--porcelain"], [300]),
        ):
            self.assertEqual(
                [timeout for command, timeout in observed if command[:len(prefix)] == prefix],
                expected, prefix,
            )

    def timeout_git_runner(self, stage):
        original_run = subprocess.run

        def timing_out_run(command, *args, **kwargs):
            operation = command[3:] if command[:2] == ["git", "-C"] else []
            if (
                (stage == "bundle-create" and operation[:2] == ["bundle", "create"])
                or (stage == "restore-fetch" and operation[:3] == [
                    "-c", "fetch.fsckObjects=true", "fetch",
                ])
                or (stage == "strict-fsck" and operation[:1] == ["fsck"])
                or (stage == "origin-fetch" and operation[:3] == [
                    "fetch", "--no-tags", "origin",
                ])
            ):
                # Use the same timeout and subprocess options on every platform.
                # Only the selected operation is replaced by an actual slow child.
                return original_run(
                    [sys.executable, "-c", "import time; time.sleep(10)"], *args, **kwargs,
                )
            return original_run(command, *args, **kwargs)

        return timing_out_run

    def test_real_backup_stage_timeouts_never_publish_a_verified_plan(self):
        before = tool.remote_heads(self.root)
        for stage in ("bundle-create", "restore-fetch", "strict-fsck"):
            with self.subTest(stage=stage):
                output = self.home / f"timed-out-{stage}"
                with patch.object(tool.subprocess, "run", self.timeout_git_runner(stage)):
                    with self.assertRaises(subprocess.TimeoutExpired):
                        tool.plan_retirement(
                            self.root, output, long_git_timeout_seconds=1,
                        )
                self.assertFalse((output / "plan.json").exists())
                self.assertFalse((output / "SHA256SUMS").exists())
                self.assertFalse(list(output.glob("independent-restore-*")))
                self.assertEqual(tool.remote_heads(self.root), before)

    def test_real_apply_fetch_timeout_never_deletes_refs(self):
        _, digest = self.prepare()
        before = tool.remote_heads(self.root)
        with patch.object(tool.subprocess, "run", self.timeout_git_runner("origin-fetch")):
            with self.assertRaises(subprocess.TimeoutExpired):
                tool.apply_retirement(
                    self.root, self.out, digest, long_git_timeout_seconds=1,
                )
        self.assertEqual(tool.remote_heads(self.root), before)
        self.assertFalse((self.out / "receipt.json").exists())

    def test_cli_records_explicit_long_timeout_for_plan_and_apply(self):
        arguments = ["retirement", "plan", "--root", str(self.root),
                     "--output", str(self.out), "--long-git-timeout-seconds", "901"]
        with patch.object(sys, "argv", arguments), patch.dict(os.environ, {"GITHUB_OUTPUT": ""}):
            with redirect_stdout(io.StringIO()):
                self.assertEqual(tool.main(), 0)
        plan = json.loads((self.out / "plan.json").read_text())
        self.assertEqual(plan["longGitTimeoutSeconds"], 901)
        arguments[1] = "apply"
        arguments += ["--expected-plan-sha256", tool.sha256(self.out / "plan.json")]
        with patch.object(sys, "argv", arguments):
            with redirect_stdout(io.StringIO()):
                self.assertEqual(tool.main(), 0)
        receipt = json.loads((self.out / "receipt.json").read_text())
        self.assertEqual(receipt["longGitTimeoutSeconds"], 901)
        self.assertEqual(receipt["branchesDeleted"], ["merged"])

    def test_cli_refuses_unbounded_or_nonpositive_timeouts_before_planning(self):
        before = tool.remote_heads(self.root)
        for value in ("0", "-1", "nan", "inf", "1.5"):
            with self.subTest(value=value):
                arguments = ["retirement", "plan", "--root", str(self.root),
                             "--output", str(self.out), "--long-git-timeout-seconds", value]
                with patch.object(sys, "argv", arguments), redirect_stderr(io.StringIO()):
                    with self.assertRaises(SystemExit) as error:
                        tool.main()
                self.assertEqual(error.exception.code, 2)
                self.assertFalse(self.out.exists())
        self.assertEqual(tool.remote_heads(self.root), before)


if __name__ == "__main__":
    unittest.main()
