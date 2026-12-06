"""Real local Git remotes exercise backup, ancestry, races and atomic deletion."""
from pathlib import Path
import json
import os
import subprocess
import tempfile
import unittest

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
        self.out = self.home / "backup"

    def prepare(self, **kwargs):
        plan = tool.plan_retirement(self.root, self.out, **kwargs)
        return plan, tool.sha256(self.out / "plan.json")

    def manifest(self, branches):
        path = self.home / "protected.json"
        path.write_text(json.dumps({
            "schema": "hepta.protected-refs.v1", "repository": tool.REPOSITORY,
            "branches": branches,
        }))
        return path

    def rebind_bundle(self, plan):
        plan["bundleSha256"] = tool.sha256(self.out / "all-branches.bundle")
        (self.out / "plan.json").write_text(json.dumps(plan))
        return tool.sha256(self.out / "plan.json")

    def test_backup_restores_without_source_repositories_or_git_environment(self):
        plan, _ = self.prepare()
        expected = {row["branch"]: row["sha"] for row in plan["branches"]}
        self.root.rename(self.home / "disconnected-work")
        self.remote.rename(self.home / "disconnected-remote.git")
        from unittest.mock import patch
        with patch.dict(os.environ, {
            "GIT_DIR": str(self.root / ".git"),
            "GIT_OBJECT_DIRECTORY": str(self.root / ".git/objects"),
            "GIT_ALTERNATE_OBJECT_DIRECTORIES": str(self.remote / "objects"),
        }):
            self.assertEqual(
                tool.verify_independent_backup(self.out / "all-branches.bundle", expected),
                expected,
            )

    def test_missing_backup_cannot_delete_branches(self):
        _, digest = self.prepare()
        before = tool.remote_heads(self.root)
        (self.out / "all-branches.bundle").unlink()
        with self.assertRaises((OSError, tool.RefSafetyError)):
            tool.apply_retirement(self.root, self.out, digest)
        self.assertEqual(tool.remote_heads(self.root), before)

    def test_backup_changed_during_independent_restore_cannot_delete_branches(self):
        _, digest = self.prepare()
        before = tool.remote_heads(self.root)
        original_run = subprocess.run

        def changing_run(args, **kwargs):
            result = original_run(args, **kwargs)
            if "fsck" in args:
                with (self.out / "all-branches.bundle").open("ab") as stream:
                    stream.write(b"concurrent corruption")
            return result

        from unittest.mock import patch
        with patch.object(tool.subprocess, "run", changing_run):
            with self.assertRaisesRegex(tool.RefSafetyError, "changed during independent restoration"):
                tool.apply_retirement(self.root, self.out, digest)
        self.assertEqual(tool.remote_heads(self.root), before)

    def test_rehashed_truncated_pack_cannot_delete_branches(self):
        plan, _ = self.prepare()
        before = tool.remote_heads(self.root)
        bundle = self.out / "all-branches.bundle"
        bundle.write_bytes(bundle.read_bytes()[:-32])
        # Header verification in the populated source cannot detect this failure.
        tool.git(self.root, "bundle", "verify", str(bundle))
        with self.assertRaises(tool.RefSafetyError):
            tool.apply_retirement(self.root, self.out, self.rebind_bundle(plan))
        self.assertEqual(tool.remote_heads(self.root), before)

    def test_rehashed_prerequisite_bundle_cannot_delete_branches(self):
        plan, _ = self.prepare()
        before = tool.remote_heads(self.root)
        bundle = self.out / "all-branches.bundle"
        tool.git(self.root, "bundle", "create", str(bundle), "--all", f"^{before['main']}")
        tool.git(self.root, "bundle", "verify", str(bundle))
        with self.assertRaises(tool.RefSafetyError):
            tool.apply_retirement(self.root, self.out, self.rebind_bundle(plan))
        self.assertEqual(tool.remote_heads(self.root), before)

    def test_rehashed_pack_missing_blob_cannot_borrow_source_objects(self):
        plan, _ = self.prepare()
        before = tool.remote_heads(self.root)
        bundle = self.out / "all-branches.bundle"
        header = bundle.read_bytes().split(b"\n\n", 1)[0] + b"\n\n"
        pack = subprocess.run(
            ["git", "-C", str(self.root), "pack-objects", "--stdout", "--revs", "--filter=blob:none"],
            input="\n".join(before.values()).encode() + b"\n", capture_output=True, check=True,
            timeout=30,
        ).stdout
        bundle.write_bytes(header + pack)
        tool.git(self.root, "bundle", "verify", str(bundle))
        with self.assertRaises(tool.RefSafetyError):
            tool.apply_retirement(self.root, self.out, self.rebind_bundle(plan))
        self.assertEqual(tool.remote_heads(self.root), before)

    def test_strict_fsck_rejects_malformed_tree_in_backup(self):
        plan, _ = self.prepare()
        before = tool.remote_heads(self.root)
        bundle = self.out / "all-branches.bundle"
        header = bundle.read_bytes().split(b"\n\n", 1)[0] + b"\n\n"
        blob = tool.git(self.root, "rev-parse", "HEAD:source.txt").stdout.strip()
        broken_tree = subprocess.run(
            ["git", "-C", str(self.root), "hash-object", "--literally", "-t", "tree", "-w", "--stdin"],
            input=b"100644 .git\0" + bytes.fromhex(blob),
            capture_output=True, check=True, timeout=30,
        ).stdout.strip()
        objects = [line.split(" ", 1)[0].encode() for line in
                   tool.git(self.root, "rev-list", "--objects", "--all").stdout.splitlines()]
        pack = subprocess.run(
            ["git", "-C", str(self.root), "pack-objects", "--stdout"],
            input=b"\n".join([*objects, broken_tree]) + b"\n", capture_output=True,
            check=True, timeout=30,
        ).stdout
        bundle.write_bytes(header + pack)
        tool.git(self.root, "bundle", "verify", str(bundle))
        with self.assertRaisesRegex(tool.RefSafetyError, "Independent backup fsck failed"):
            tool.apply_retirement(self.root, self.out, self.rebind_bundle(plan))
        self.assertEqual(tool.remote_heads(self.root), before)

    def test_rehashed_bundle_missing_frozen_head_cannot_delete_branches(self):
        plan, _ = self.prepare()
        before = tool.remote_heads(self.root)
        bundle = self.out / "all-branches.bundle"
        tool.git(self.root, "bundle", "create", str(bundle), "main")
        tool.git(self.root, "bundle", "verify", str(bundle))
        with self.assertRaises(tool.RefSafetyError):
            tool.apply_retirement(self.root, self.out, self.rebind_bundle(plan))
        self.assertEqual(tool.remote_heads(self.root), before)

    def test_shallow_source_cannot_claim_recoverable_history(self):
        shallow = self.home / "shallow"
        subprocess.run(
            ["git", "clone", "--depth=1", "--no-single-branch", self.remote.as_uri(), str(shallow)],
            capture_output=True, check=True, timeout=30,
        )
        self.assertEqual(tool.git(shallow, "rev-parse", "--is-shallow-repository").stdout.strip(), "true")
        before = tool.remote_heads(shallow)
        with self.assertRaisesRegex(tool.RefSafetyError, "Shallow history"):
            tool.plan_retirement(shallow, self.out)
        self.assertEqual(tool.remote_heads(shallow), before)
        self.assertFalse((self.out / "plan.json").exists())

    def test_hia_names_survive_without_an_explicit_manifest(self):
        base = tool.remote_heads(self.root)["main"]
        tool.git(self.root, "merge", "--ff-only", "unmerged")
        tool.git(self.root, "push", "origin", "main")
        names = ["codex/hia-already-merged", "integration/HIA/current"]
        for name in names:
            tool.git(self.remote, "update-ref", f"refs/heads/{name}", base)
        _, digest = self.prepare()
        before = tool.remote_heads(self.root)
        receipt = tool.apply_retirement(self.root, self.out, digest)
        self.assertEqual(tool.remote_heads(self.root), {
            "main": before["main"], **dict.fromkeys(names, base),
        })
        self.assertEqual(receipt["branchesDeleted"], ["merged", "unmerged"])
        self.assertTrue(receipt["mainAndProtectedRefsVerified"])

    def test_protected_names_survive_ancestry_and_external_advance(self):
        base = tool.remote_heads(self.root)["main"]
        tool.git(self.root, "merge", "--ff-only", "unmerged")
        tool.git(self.root, "push", "origin", "main")
        names = ["hia/already-merged", "research/hcsn-boundary-transfer-20261126-a620"]
        for name in names:
            tool.git(self.remote, "update-ref", f"refs/heads/{name}", base)
        manifest = self.manifest(dict.fromkeys(names, base))
        plan, digest = self.prepare(protected_refs=manifest)
        self.assertEqual(
            {row["branch"]: (row["disposition"], row["ancestorOfMain"])
             for row in plan["branches"] if row["branch"] in names},
            dict.fromkeys(names, ("keep_protected", True)),
        )
        before = tool.remote_heads(self.root)
        (self.root / "external.txt").write_text("external protected advance\n")
        tool.git(self.root, "add", ".")
        tool.git(self.root, "commit", "-m", "advance protected branch only")
        tool.git(self.root, "push", "origin", f"HEAD:refs/heads/{names[0]}")
        advanced = tool.remote_heads(self.root)[names[0]]
        receipt = tool.apply_retirement(self.root, self.out, digest, protected_refs=manifest)
        self.assertEqual(receipt["branchesDeleted"], ["merged", "unmerged"])
        self.assertEqual(tool.remote_heads(self.root), {
            "main": before["main"], names[0]: advanced, names[1]: base,
        })
        self.assertTrue(receipt["mainAndProtectedRefsVerified"])
        self.assertFalse(receipt["singleMainRefVerified"])

    def test_protected_manifest_is_required_and_bound_to_plan(self):
        manifest = self.manifest({"merged": tool.remote_heads(self.root)["merged"]})
        _, digest = self.prepare(protected_refs=manifest)
        before = tool.remote_heads(self.root)
        with self.assertRaises(tool.RefSafetyError):
            tool.apply_retirement(self.root, self.out, digest)
        original = manifest.read_bytes()
        manifest.write_bytes(original + b" ")
        with self.assertRaises(tool.RefSafetyError):
            tool.apply_retirement(self.root, self.out, digest, protected_refs=manifest)
        manifest.write_bytes(original)
        (self.out / "protected-refs.json").write_bytes(original + b" ")
        with self.assertRaises(tool.RefSafetyError):
            tool.apply_retirement(self.root, self.out, digest, protected_refs=manifest)
        self.assertEqual(tool.remote_heads(self.root), before)

    def test_protected_unmerged_source_is_backed_up_without_merge_preview(self):
        before = tool.remote_heads(self.root)
        protected_sha = before["unmerged"]
        manifest = self.manifest({"unmerged": protected_sha})
        original_git = tool.git
        previews = []

        def recording_git(root, *args, **kwargs):
            if args and args[0] == "merge-tree":
                previews.append(args)
            return original_git(root, *args, **kwargs)

        from unittest.mock import patch
        with patch.object(tool, "git", recording_git):
            plan, digest = self.prepare(protected_refs=manifest)
        row = next(row for row in plan["branches"] if row["branch"] == "unmerged")
        self.assertEqual(row["disposition"], "keep_protected")
        self.assertFalse(row["ancestorOfMain"])
        self.assertEqual(row["mergePreviewSkippedReason"], "protected_by_manifest")
        self.assertNotIn("mergePreview", row)
        self.assertEqual(previews, [])
        self.assertEqual(tool.remote_heads(self.root), before)

        recovered = self.home / "protected-recovered"
        recovered.mkdir()
        tool.git(recovered, "init")
        tool.git(recovered, "fetch", str(self.out / "all-branches.bundle"),
                 "refs/remotes/origin/unmerged:refs/heads/recovered")
        self.assertEqual(tool.git(recovered, "rev-parse", "recovered").stdout.strip(), protected_sha)
        self.assertEqual(tool.git(recovered, "show", "recovered:unique.txt").stdout, "must survive\n")

        receipt = tool.apply_retirement(self.root, self.out, digest, protected_refs=manifest)
        self.assertEqual(receipt["branchesDeleted"], ["merged"])
        self.assertEqual(tool.remote_heads(self.root), {"main": before["main"], "unmerged": protected_sha})

    def test_unprotected_unmerged_source_retains_real_merge_preview(self):
        plan, _ = self.prepare()
        row = next(row for row in plan["branches"] if row["branch"] == "unmerged")
        self.assertEqual(row["disposition"], "keep_unmerged")
        self.assertFalse(row["ancestorOfMain"])
        self.assertNotIn("mergePreviewSkippedReason", row)
        self.assertEqual(row["changedPaths"], ["unique.txt"])
        self.assertTrue(row["mergePreviewClean"])
        tree = row["mergePreview"].splitlines()[0]
        self.assertEqual(tool.git(self.root, "show", f"{tree}:unique.txt").stdout, "must survive\n")

    def test_replacement_ancestry_cannot_authorize_branch_retirement(self):
        (self.root / "source.txt").write_text("main-only change\n")
        tool.git(self.root, "commit", "-am", "advance main without unique source")
        tool.git(self.root, "push", "origin", "main")
        before = tool.remote_heads(self.root)
        tool.git(self.root, "replace", "--graft", before["main"], before["unmerged"])
        replaced = subprocess.run(
            ["git", "-C", str(self.root), "merge-base", "--is-ancestor",
             before["unmerged"], before["main"]],
            capture_output=True, timeout=30,
        )
        self.assertEqual(replaced.returncode, 0, "fixture must forge local ancestry")
        plan, digest = self.prepare()
        unmerged = next(row for row in plan["branches"] if row["branch"] == "unmerged")
        self.assertEqual(
            (unmerged["ancestorOfMain"], unmerged["disposition"]),
            (False, "keep_unmerged"),
        )
        receipt = tool.apply_retirement(self.root, self.out, digest)
        self.assertEqual(receipt["branchesDeleted"], ["merged"])
        self.assertEqual(
            tool.remote_heads(self.root),
            {"main": before["main"], "unmerged": before["unmerged"]},
        )

    def test_legacy_grafts_cannot_authorize_branch_retirement(self):
        (self.root / "source.txt").write_text("main-only change\n")
        tool.git(self.root, "commit", "-am", "advance main without unique source")
        tool.git(self.root, "push", "origin", "main")
        before = tool.remote_heads(self.root)
        grafts = self.root / ".git" / "info" / "grafts"
        grafts.write_text(f"{before['main']} {before['unmerged']}\n")
        plan, digest = self.prepare()
        unmerged = next(row for row in plan["branches"] if row["branch"] == "unmerged")
        self.assertEqual(
            (unmerged["ancestorOfMain"], unmerged["disposition"]),
            (False, "keep_unmerged"),
        )
        receipt = tool.apply_retirement(self.root, self.out, digest)
        self.assertEqual(receipt["branchesDeleted"], ["merged"])
        self.assertEqual(
            tool.remote_heads(self.root),
            {"main": before["main"], "unmerged": before["unmerged"]},
        )

    def test_rehashed_protected_disposition_tampering_is_rejected(self):
        manifest = self.manifest({"merged": tool.remote_heads(self.root)["merged"]})
        plan, _ = self.prepare(protected_refs=manifest)
        before = tool.remote_heads(self.root)
        next(row for row in plan["branches"] if row["branch"] == "merged")["disposition"] = "eligible_merged"
        (self.out / "plan.json").write_text(json.dumps(plan))
        with self.assertRaises(tool.RefSafetyError):
            tool.apply_retirement(
                self.root, self.out, tool.sha256(self.out / "plan.json"), protected_refs=manifest,
            )
        self.assertEqual(tool.remote_heads(self.root), before)

    def test_rehashed_unmerged_disposition_cannot_use_later_main(self):
        plan, _ = self.prepare()
        tool.git(self.root, "merge", "--ff-only", "unmerged")
        tool.git(self.root, "push", "origin", "main")
        before = tool.remote_heads(self.root)
        next(row for row in plan["branches"] if row["branch"] == "unmerged")["disposition"] = "eligible_merged"
        (self.out / "plan.json").write_text(json.dumps(plan))
        with self.assertRaises(tool.RefSafetyError):
            tool.apply_retirement(self.root, self.out, tool.sha256(self.out / "plan.json"))
        self.assertEqual(tool.remote_heads(self.root), before)

    def test_more_than_1000_refs_obey_inventory_limit(self):
        sha = tool.remote_heads(self.root)["main"]
        updates = "".join(f"create refs/heads/bulk/{i} {sha}\n" for i in range(1001))
        subprocess.run(
            ["git", "-C", str(self.remote), "update-ref", "--stdin"], input=updates,
            text=True, capture_output=True, check=True, timeout=30,
        )
        heads = tool.remote_heads(self.root)
        self.assertEqual(len(heads), 1004)
        self.assertEqual(tool.remote_heads(self.root, 1004), heads)
        with self.assertRaises(tool.RefSafetyError):
            tool.remote_heads(self.root, 1003)

    def test_frozen_branch_limit_cannot_be_bypassed(self):
        plan, digest = self.prepare()
        before = tool.remote_heads(self.root)
        with self.assertRaises(tool.RefSafetyError):
            tool.apply_retirement(self.root, self.out, digest, max_branches=9999)
        for limit in (0, -1, 100001, 2, 10000.0):
            with self.subTest(limit=limit):
                plan["maxBranches"] = limit
                (self.out / "plan.json").write_text(json.dumps(plan))
                with self.assertRaises(tool.RefSafetyError):
                    tool.apply_retirement(self.root, self.out, tool.sha256(self.out / "plan.json"))
                self.assertEqual(tool.remote_heads(self.root), before)

    def test_invalid_or_ambiguous_protected_manifest_is_rejected(self):
        sha = tool.remote_heads(self.root)["main"]
        for branches in ({"bad..name": sha}, {"refs/heads/merged": sha}, {"merged": "not-a-sha"}):
            manifest = self.manifest(branches)
            with self.subTest(branches=branches), self.assertRaises(tool.RefSafetyError):
                self.prepare(protected_refs=manifest)
        manifest = self.manifest({"merged": sha})
        manifest.write_text(manifest.read_text().replace('"branches":', '"branches": {}, "branches":'))
        with self.assertRaises(tool.RefSafetyError):
            self.prepare(protected_refs=manifest)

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

    def test_branch_created_after_plan_is_not_touched(self):
        tool.git(self.root, "merge", "--ff-only", "unmerged")
        tool.git(self.root, "push", "origin", "main")
        _, digest = self.prepare()
        tool.git(self.root, "branch", "brand-new")
        tool.git(self.root, "push", "origin", "brand-new")
        receipt = tool.apply_retirement(self.root, self.out, digest)
        self.assertEqual(set(tool.remote_heads(self.root)), {"main", "brand-new"})
        self.assertFalse(receipt["mainAndProtectedRefsVerified"])


if __name__ == "__main__":
    unittest.main()
