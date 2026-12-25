#!/usr/bin/env python3
"""Real Git regressions for the explicit privacy projection, using synthetic data."""
import copy
import hashlib
import json
import os
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest import mock

import historical_privacy_workspace as privacy


class HistoricalPrivacyWorkspaceTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory(prefix="hia-privacy-test-")
        self.addCleanup(self.temporary.cleanup)
        self.base = Path(self.temporary.name)
        self.repo = self.base / "repo"
        self.repo.mkdir()
        self.environment = dict(os.environ, GIT_AUTHOR_NAME="Fixture",
                                GIT_AUTHOR_EMAIL="fixture@example.invalid",
                                GIT_COMMITTER_NAME="Fixture",
                                GIT_COMMITTER_EMAIL="fixture@example.invalid")
        self.command("init", "-q")
        self.write("codex-rs/Cargo.lock", "version = 4\n")
        self.write("codex-rs/src/main.rs", "fn main() {}\n")
        self.write("codex-rs/executable.txt", "fixture executable\n")
        (self.repo / "codex-rs/executable.txt").chmod(0o755)
        (self.repo / "codex-rs/src/link.rs").symlink_to("main.rs")
        self.write("research/archive.dat", "synthetic private example only\n")
        self.write("research/removed.zip", "synthetic withdrawal only\n")
        self.revision = self.commit("fixture baseline")
        self.tree = self.command("rev-parse", "HEAD^{tree}").decode().strip()
        raw = self.command("ls-tree", "-r", "-z", "--full-tree", self.revision)
        original = {r["path"]: r for r in privacy.tree_rows(raw)}
        self.lock_sha = privacy.sha((self.repo / "codex-rs/Cargo.lock").read_bytes())
        commits, parent = [], self.revision
        for number in range(5):
            self.write("research/archive.dat", "public projection " + str(number) + "\n")
            if number == 4:
                (self.repo / "research/removed.zip").unlink()
                self.write("research/notice.md", "Synthetic canonical notice.\n")
            revision = self.commit("fixture privacy " + str(number))
            tree = self.command("rev-parse", "HEAD^{tree}").decode().strip()
            delta = self.command("diff-tree", "--no-commit-id", "--no-renames",
                                 "--no-abbrev", "-r", "--raw", "-z", parent, revision)
            commits.append(dict(revision=revision, parent=parent, tree=tree,
                                complete_raw_diff_sha256=privacy.sha(delta)))
            parent = revision
        final = {r["path"]: r for r in privacy.tree_rows(
            self.command("ls-tree", "-r", "-z", "--full-tree", parent))}
        protected = []
        for name in ("research/archive.dat", "research/notice.md", "research/removed.zip"):
            row = final.get(name)
            protected.append({"path": name, "canonical": None if row is None else {
                "mode": row["mode"], "kind": row["kind"], "git_blob": row["git_blob"],
                "bytes": (self.repo / name).stat().st_size}})
        historical = [{"path": name, "original_mode": row["mode"],
                       "original_kind": row["kind"], "original_oid": row["git_blob"],
                       "original_bytes": size}
                      for name, size in (("research/archive.dat", 31),
                                         ("research/removed.zip", 26))
                      for row in (original[name],)]
        self.value = {
            "schema": "codex.hia.historical-privacy-authority.v1",
            "profile": privacy.PROFILE,
            "governance": {"commits": commits, "canonical_revision": parent,
                           "canonical_tree": commits[-1]["tree"],
                           "notice_path": "research/notice.md",
                           "notice_git_blob": final["research/notice.md"]["git_blob"]},
            "protected_paths": protected,
            "workspaces": [{"revision": self.revision, "tree": self.tree,
                            "complete_tree_sha256": privacy.sha(raw),
                            "leaf_count": len(original), "protected": historical}],
            "independent_backup": {"strict_fsck": True, "independent_restore": True,
                                   "zero_bundle_prerequisites": True, "objects": 100,
                                   "sdk_sha256": "test-only", "result_sha256": "test-only"},
        }
        self.policy = self.base / "policy.json"
        self.policy.write_text(json.dumps(self.value))
        self.stack = []
        for key, value in (("AUTHORITY", self.policy),
                           ("AUTHORITY_BYTES", self.policy.stat().st_size),
                           ("AUTHORITY_SHA256", privacy.sha(self.policy.read_bytes())),
                           ("PROTECTED_COUNT", 3), ("WITHDRAWN_COUNT", 1),
                           ("REVISIONS", {self.revision: self.tree})):
            patch = mock.patch.object(privacy, key, value)
            patch.start()
            self.addCleanup(patch.stop)
        self.destination = self.base / "projection"
        privacy.prepare_projected_workspace(self.repo, self.destination,
                                            self.revision, self.tree, env=self.environment)

    def command(self, *arguments):
        result = subprocess.run(["git", "-c", "core.hooksPath=/dev/null",
                                 "-c", "gc.auto=0", "-C", str(self.repo), *arguments],
                                env=self.environment, capture_output=True, timeout=10)
        self.assertEqual(result.returncode, 0, result.stderr.decode(errors="replace"))
        return result.stdout

    def write(self, name, text):
        path = self.repo / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text)

    def commit(self, message):
        self.command("add", "--all")
        self.command("commit", "-qm", message)
        return self.command("rev-parse", "HEAD").decode().strip()

    def state(self):
        return privacy.state(self.destination, self.revision, self.tree, self.repo,
                             "codex-rs/Cargo.lock", self.lock_sha, "workspace_lock_sha256")

    def changed_authority(self, value):
        raw = json.dumps(value).encode()
        self.policy.write_bytes(raw)
        return mock.patch.multiple(privacy, AUTHORITY_BYTES=len(raw),
                                   AUTHORITY_SHA256=privacy.sha(raw))

    def test_real_projection_preserves_source_and_accounts_for_complete_original_tree(self):
        before = self.state()
        self.assertTrue(before["canonical_privacy_projection_qualified"])
        self.assertEqual(before["original_complete_checkout_qualification"], "not_executed")
        self.assertFalse(before["protected_original_blob_content_requested"])
        self.assertEqual(before["complete_original_tree_files"], before["files"] + 1)
        self.assertEqual((self.destination / "codex-rs/src/main.rs").read_text(), "fn main() {}\n")
        self.assertEqual((self.destination / "research/archive.dat").read_text(), "public projection 4\n")
        self.assertFalse((self.destination / "research/removed.zip").exists())
        self.assertFalse((self.destination / "research/notice.md").exists())
        self.assertEqual(self.state(), before)

    def test_creation_never_checks_out_the_full_original_tree(self):
        target = self.base / "another"
        original_git = privacy.git
        calls = []
        def audited(root, *args, **kwargs):
            calls.append(args)
            result = original_git(root, *args, **kwargs)
            if args[:2] == ("worktree", "add"):
                self.assertIn("--no-checkout", args)
                self.assertEqual({p.name for p in target.iterdir()}, {".git"})
            return result
        with mock.patch.object(privacy, "git", audited):
            privacy.prepare_projected_workspace(self.repo, target, self.revision,
                                                self.tree, env=self.environment)
        self.assertFalse(any(args[:2] == ("cat-file", "blob") for args in calls))
        self.assertFalse((target / "research/removed.zip").exists())

    def test_extra_retained_path_rejected(self):
        (self.destination / "extra.rs").write_text("extra")
        with self.assertRaisesRegex(AssertionError, "extra or missing"):
            self.state()

    def test_missing_retained_source_rejected(self):
        (self.destination / "codex-rs/executable.txt").unlink()
        with self.assertRaisesRegex(AssertionError, "extra or missing"):
            self.state()

    def test_changed_source_rejected(self):
        (self.destination / "codex-rs/src/main.rs").write_text("fn changed() {}\n")
        with self.assertRaisesRegex(AssertionError, "bytes differ"):
            self.state()

    def test_changed_source_mode_rejected(self):
        (self.destination / "codex-rs/src/main.rs").chmod(0o755)
        with self.assertRaisesRegex(AssertionError, "type or mode"):
            self.state()

    def test_withdrawn_archive_revival_rejected_before_body_read(self):
        path = self.destination / "research/removed.zip"
        path.write_text("synthetic revival")
        with mock.patch.object(privacy, "physical_leaf", side_effect=AssertionError("body read")):
            with self.assertRaisesRegex(AssertionError, "revived"):
                self.state()

    def test_protected_source_path_rejected(self):
        value = copy.deepcopy(self.value)
        value["protected_paths"][0]["path"] = "codex-rs/src/main.rs"
        with self.changed_authority(value):
            with self.assertRaisesRegex(AssertionError, "production source"):
                privacy.authority()

    def test_protected_hia_source_path_rejected(self):
        for name in ("tools/program.hia", "tools/program.hepta"):
            with self.subTest(path=name):
                value = copy.deepcopy(self.value)
                value["protected_paths"][0]["path"] = name
                with self.changed_authority(value):
                    with self.assertRaisesRegex(AssertionError, "production source"):
                        privacy.authority()

    def test_protected_bazel_rule_path_rejected(self):
        value = copy.deepcopy(self.value)
        value["protected_paths"][0]["path"] = "tools/native_rules.bzl"
        with self.changed_authority(value):
            with self.assertRaisesRegex(AssertionError, "production source"):
                privacy.authority()

    def test_protected_bazel_build_paths_rejected(self):
        for name in ("BUILD", "BUILD.bazel", "BUILD.generated", "WORKSPACE",
                     "WORKSPACE.bazel", "MODULE.bazel", "REPO.bazel",
                     ".bazelrc", ".bazelversion"):
            with self.subTest(path=name):
                value = copy.deepcopy(self.value)
                value["protected_paths"][0]["path"] = "tools/" + name
                with self.changed_authority(value):
                    with self.assertRaisesRegex(AssertionError, "production source"):
                        privacy.authority()

    def test_duplicate_protected_entry_rejected(self):
        value = copy.deepcopy(self.value)
        value["protected_paths"][1] = copy.deepcopy(value["protected_paths"][0])
        with self.changed_authority(value):
            with self.assertRaisesRegex(AssertionError, "unique protected"):
                privacy.authority()

    def test_duplicate_json_key_rejected(self):
        raw = self.policy.read_bytes()
        raw = b'{"schema":"duplicate",' + raw[1:]
        self.policy.write_bytes(raw)
        with mock.patch.multiple(privacy, AUTHORITY_BYTES=len(raw), AUTHORITY_SHA256=privacy.sha(raw)):
            with self.assertRaisesRegex(AssertionError, "duplicate privacy"):
                privacy.authority()

    def test_wrong_backup_qualification_rejected(self):
        value = copy.deepcopy(self.value)
        value["independent_backup"]["independent_restore"] = False
        with self.changed_authority(value):
            with self.assertRaisesRegex(AssertionError, "full backup"):
                privacy.authority()

    def test_changed_pinned_backup_or_policy_bytes_rejected(self):
        value = copy.deepcopy(self.value)
        value["independent_backup"]["sdk_sha256"] = "wrong"
        self.policy.write_text(json.dumps(value))
        with self.assertRaisesRegex(AssertionError, "authority differs"):
            privacy.authority()

    def test_wrong_original_tree_population_rejected(self):
        value = copy.deepcopy(self.value)
        value["workspaces"][0]["complete_tree_sha256"] = "0" * 64
        with self.changed_authority(value):
            with self.assertRaisesRegex(AssertionError, "original Git population"):
                self.state()

    def test_wrong_actual_head_rejected(self):
        privacy.git(self.destination, "update-ref", "HEAD",
                    self.value["governance"]["canonical_revision"])
        with self.assertRaisesRegex(AssertionError, "HEAD or tree"):
            self.state()

    def test_original_protected_blob_in_index_rejected(self):
        old = self.value["workspaces"][0]["protected"][0]
        entry = ("100644 " + old["original_oid"] + "\t" + old["path"] + "\0").encode()
        privacy.git(self.destination, "update-index", "-z", "--index-info", stdin=entry)
        with self.assertRaisesRegex(AssertionError, "projected index"):
            self.state()

    def test_canonical_after_bytes_must_match(self):
        (self.destination / "research/archive.dat").write_text("wrong public projection")
        with self.assertRaisesRegex(AssertionError, "bytes differ"):
            self.state()

    def test_unknown_profile_is_rejected(self):
        with mock.patch.dict(os.environ, {privacy.PROFILE_ENV: "old-complete"}):
            with self.assertRaisesRegex(AssertionError, "unknown historical"):
                privacy.selected()

    def test_explicit_fetch_configuration_retained_without_root_redirection(self):
        environment = {"PATH": os.environ["PATH"], "GIT_CONFIG_COUNT": "1",
                       "GIT_CONFIG_KEY_0": "test.fixture", "GIT_CONFIG_VALUE_0": "test-only",
                       "GIT_DIR": "/wrong", "GIT_NO_LAZY_FETCH": "1"}
        with mock.patch.object(privacy.subprocess, "run",
                               return_value=subprocess.CompletedProcess([], 0, b"", b"")) as run:
            privacy.git(self.repo, "rev-parse", "HEAD", env=environment)
        actual = run.call_args.kwargs["env"]
        self.assertEqual(actual["GIT_CONFIG_COUNT"], "1")
        self.assertEqual(actual["GIT_CONFIG_VALUE_0"], "test-only")
        self.assertNotIn("GIT_DIR", actual)
        self.assertEqual(actual["GIT_NO_LAZY_FETCH"], "1")


    def partial_clone(self):
        remote = self.base / "promisor.git"
        result = subprocess.run(["git", "clone", "--bare", "--no-local", str(self.repo), str(remote)],
                                env=self.environment, capture_output=True, timeout=10)
        self.assertEqual(result.returncode, 0, result.stderr.decode(errors="replace"))
        for key in ("uploadpack.allowFilter", "uploadpack.allowAnySHA1InWant"):
            result = subprocess.run(["git", "-C", str(remote), "config", key, "true"],
                                    env=self.environment, capture_output=True, timeout=10)
            self.assertEqual(result.returncode, 0)
        clone = self.base / "partial"
        result = subprocess.run(["git", "clone", "--no-checkout", "--filter=blob:none",
                                 "--no-local", remote.as_uri(), str(clone)],
                                env=self.environment, capture_output=True, timeout=10)
        self.assertEqual(result.returncode, 0, result.stderr.decode(errors="replace"))
        return clone

    def test_real_partial_clone_batches_only_exact_projected_blobs(self):
        clone = self.partial_clone()
        withdrawn = next(row for row in self.value["workspaces"][0]["protected"]
                         if row["path"] == "research/removed.zip")["original_oid"]
        def absent(oid):
            raw = privacy.git(clone, "cat-file", "--batch-check=%(objectname) %(objecttype)",
                              stdin=(oid + "\n").encode())
            self.assertEqual(raw, (oid + " missing\n").encode())
        absent(withdrawn)
        original_git, calls = privacy.git, []
        def audited(root, *args, **kwargs):
            calls.append((args, kwargs.get("stdin"), kwargs.get("materialize", False)))
            return original_git(root, *args, **kwargs)
        target = self.base / "partial-projection"
        with mock.patch.object(privacy, "git", audited):
            prepared = privacy.prepare_projected_workspace(clone, target, self.revision,
                                                           self.tree, env=self.environment)
        fetches = [(args, data) for args, data, _ in calls if args and args[0] == "fetch"]
        self.assertEqual(len(fetches), 1)
        self.assertGreater(prepared["projected_blob_prefetch"]["missing_before"], 1)
        self.assertEqual(prepared["projected_blob_prefetch"]["missing_after"], 0)
        expected = privacy.projection(clone, self.revision, self.tree, self.value)[2]
        self.assertEqual(set(fetches[0][1].decode().splitlines()), {r["git_blob"] for r in expected})
        self.assertTrue(all(not materialize for args, _, materialize in calls
                            if args[:1] == ("checkout-index",)))
        absent(withdrawn)
        observed = privacy.state(target, self.revision, self.tree, self.repo,
                                 "codex-rs/Cargo.lock", self.lock_sha, "workspace_lock_sha256")
        self.assertTrue(observed["canonical_privacy_projection_qualified"])

    def test_missing_nonpromisor_projected_object_is_refused(self):
        clone = self.partial_clone()
        privacy.git(clone, "config", "remote.origin.promisor", "false")
        target = self.base / "refused-projection"
        with self.assertRaisesRegex(AssertionError, "original blob:none promisor"):
            privacy.prepare_projected_workspace(clone, target, self.revision,
                                                self.tree, env=self.environment)
        self.assertEqual({p.name for p in target.iterdir()}, {".git"})



if __name__ == "__main__":
    unittest.main()
