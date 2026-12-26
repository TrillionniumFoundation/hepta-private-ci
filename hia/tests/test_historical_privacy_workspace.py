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


    def test_mixed_metadata_requeries_without_fetching_missing_objects(self):
        clone = self.partial_clone()
        projected = privacy.projection(clone, self.revision, self.tree, self.value)[2]
        oids = sorted({row["git_blob"] for row in projected})
        self.assertGreaterEqual(len(oids), 3)
        kept, missing, later = oids[:3]
        privacy.git(clone, "fetch", "--no-tags", "--no-write-fetch-head",
                    "--recurse-submodules=no", "--filter=blob:none", "--stdin", "origin",
                    env=self.environment, stdin=(kept + "\n" + later + "\n").encode(),
                    materialize=True)
        withdrawn = next(row for row in self.value["workspaces"][0]["protected"]
                         if row["path"] == "research/removed.zip")["original_oid"]
        objects = clone / ".git" / "objects"
        def population():
            return {p.relative_to(objects).as_posix():
                    (p.lstat().st_mode, p.lstat().st_ino, p.lstat().st_size,
                     p.lstat().st_mtime_ns, p.lstat().st_ctime_ns,
                     privacy.sha(p.read_bytes()) if p.is_file() else None)
                    for p in sorted(objects.rglob("*"))}
        before = population()
        requested = [kept, missing, later, withdrawn, kept]
        raw = privacy.git(clone, "cat-file",
                          "--batch-check=%(objectname) %(objecttype) %(objectsize)",
                          env=self.environment, stdin=("\n".join(requested) + "\n").encode())
        wanted = []
        for oid in requested:
            if oid in (missing, withdrawn):
                wanted.append((oid + " missing").encode())
            else:
                size = self.command("cat-file", "-s", oid).strip()
                wanted.append(oid.encode() + b" blob " + size)
        self.assertEqual(raw, b"\n".join(wanted) + b"\n")
        self.assertEqual(population(), before)
        self.assertEqual(
            privacy.git(clone, "cat-file", "--batch-check=%(objectname) %(objecttype)",
                        stdin=(withdrawn + "\n").encode()),
            (withdrawn + " missing\n").encode())



class HistoricalObjectMetadataCompatibilityTests(unittest.TestCase):
    A, B, C, D, E = (c.encode() * 40 for c in "abcde")
    PLAIN = "--batch-check=%(objectname) %(objecttype)"
    SIZED = PLAIN + " %(objectsize)"

    @staticmethod
    def missing(oid):
        return (b"warning: lazy fetching disabled; some objects may not be available\n"
                b"fatal: could not fetch " + oid + b" from promisor remote\n")

    def test_complete_prefix_and_every_unresolved_suffix_are_actually_queried(self):
        requested = b"\n".join((self.A, self.B, self.C, self.D, self.E)) + b"\n"
        for format in (self.PLAIN, self.SIZED):
            with self.subTest(format=format):
                suffix = b" blob 7\n" if format == self.SIZED else b" blob\n"
                answers = [
                    subprocess.CompletedProcess([], 128, self.A + suffix, self.missing(self.B)),
                    subprocess.CompletedProcess([], 128, self.C + suffix, self.missing(self.D)),
                    subprocess.CompletedProcess([], 0, self.E + suffix, b""),
                ]
                with mock.patch.object(privacy.subprocess, "run", side_effect=answers) as run:
                    actual = privacy.git("/fixture", "cat-file", format, stdin=requested)
                self.assertEqual(actual, self.A + suffix + self.B + b" missing\n"
                                 + self.C + suffix + self.D + b" missing\n" + self.E + suffix)
                self.assertEqual([call.kwargs["input"] for call in run.call_args_list],
                                 [requested, b"\n".join((self.C, self.D, self.E)) + b"\n",
                                  self.E + b"\n"])
                for call in run.call_args_list:
                    self.assertEqual(call.args[0], run.call_args_list[0].args[0])
                    self.assertEqual(call.kwargs["env"]["GIT_NO_LAZY_FETCH"], "1")
                    self.assertEqual(call.kwargs["env"], run.call_args_list[0].kwargs["env"])
                    self.assertLessEqual(call.kwargs["timeout"], 180)

    def test_unrelated_failure_or_wrong_requested_oid_is_refused(self):
        requested = self.A + b"\n" + self.B + b"\n"
        cases = [
            (1, self.missing(self.A)),
            (128, b"fatal: not a git repository\n"),
            (128, self.missing(self.B)),
            (128, self.missing(self.C)),
            (128, b"fatal: could not fetch " + self.A + b" from promisor remote\n"),
            (128, self.missing(self.A) + b"fatal: another error\n"),
        ]
        for code, stderr in cases:
            with self.subTest(code=code, stderr=stderr):
                with mock.patch.object(privacy.subprocess, "run", return_value=
                                       subprocess.CompletedProcess([], code, b"", stderr)) as run:
                    with self.assertRaisesRegex(AssertionError, "metadata command failed"):
                        privacy.git("/fixture", "cat-file", self.SIZED, stdin=requested)
                self.assertEqual(run.call_count, 1)

    def test_incomplete_out_of_order_or_invalid_prefix_is_refused(self):
        requested = self.A + b"\n" + self.B + b"\n"
        for prefix in (self.A + b" blob 7", self.C + b" blob 7\n",
                       self.A + b" invalid 7\n", self.A + b" blob -1\n",
                       self.A + b" blob 7\n" + self.B + b" blob 7\n",
                       b"\n", self.A + b" blob 7\ntruncated"):
            with self.subTest(prefix=prefix):
                with mock.patch.object(privacy.subprocess, "run", return_value=
                                       subprocess.CompletedProcess([], 128, prefix,
                                                                   self.missing(self.B))) as run:
                    with self.assertRaises(AssertionError):
                        privacy.git("/fixture", "cat-file", self.SIZED, stdin=requested)
                self.assertEqual(run.call_count, 1)

    def test_success_requires_a_complete_ordered_response(self):
        for stdout in (b"", self.A + b" blob 7\n", self.C + b" blob 7\n",
                       self.A + b" blob 7\n" + self.C + b" blob 7\n"):
            with self.subTest(stdout=stdout):
                with mock.patch.object(privacy.subprocess, "run", return_value=
                                       subprocess.CompletedProcess([], 0, stdout, b"")):
                    with self.assertRaises(AssertionError):
                        privacy.git("/fixture", "cat-file", self.SIZED,
                                    stdin=self.A + b"\n" + self.B + b"\n")

    def test_compatibility_is_limited_to_exact_readonly_metadata_requests(self):
        for arguments, materialize, requested in (
                (("cat-file", "--batch"), False, self.A + b"\n"),
                (("cat-file", self.SIZED), True, self.A + b"\n"),
                (("cat-file", "--batch-check"), False, self.A + b"\n"),
                (("cat-file", self.SIZED), False, b"HEAD\n"),
                (("cat-file", self.SIZED), False, self.A),
                (("cat-file", self.SIZED), False, self.A + b"\n\n")):
            with self.subTest(arguments=arguments, materialize=materialize, requested=requested):
                with mock.patch.object(privacy.subprocess, "run", return_value=
                                       subprocess.CompletedProcess([], 128, b"",
                                                                   self.missing(self.A))) as run:
                    with self.assertRaises(AssertionError):
                        privacy.git("/fixture", *arguments, stdin=requested,
                                    materialize=materialize)
                self.assertEqual(run.call_count, 1)

    def test_missing_object_retry_cannot_restart_the_original_deadline(self):
        with mock.patch.object(privacy.time, "monotonic", side_effect=[10, 191]):
            with mock.patch.object(privacy.subprocess, "run", return_value=
                                   subprocess.CompletedProcess([], 128, b"",
                                                               self.missing(self.A))) as run:
                with self.assertRaisesRegex(AssertionError, "deadline exhausted"):
                    privacy.git("/fixture", "cat-file", self.SIZED,
                                stdin=self.A + b"\n" + self.B + b"\n")
        self.assertEqual(run.call_count, 1)


if __name__ == "__main__":
    unittest.main()
