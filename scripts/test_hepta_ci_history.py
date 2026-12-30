import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest
from unittest.mock import patch

from scripts.hepta_ci_history import fetch_environment
from scripts.hepta_ci_history import materialize_blobs
from scripts.hepta_ci_history import merge_blob_inputs
from scripts.hepta_ci_history import merge_input_commits
from scripts.hepta_ci_history import prepare
from scripts.hepta_ci_history import prepare_qualification
from scripts.hepta_ci_history import prepare_scope


class ExactHistoryTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.root = Path(self.temporary.name)
        self.source = self.root / "source"
        self.source.mkdir()
        self.git(self.source, "init", "-q", "-b", "main")
        self.git(self.source, "config", "user.name", "History test")
        self.git(self.source, "config", "user.email", "history@example.invalid")
        (self.source / "common").write_text("common\n")
        self.commit("common")
        self.common = self.git(self.source, "rev-parse", "HEAD")
        self.git(self.source, "switch", "-q", "-c", "candidate")
        for index in range(3):
            (self.source / "candidate").write_text(f"candidate {index}\n")
            self.commit("candidate")
        self.head = self.git(self.source, "rev-parse", "HEAD")
        self.git(self.source, "switch", "-q", "main")
        (self.source / "base").write_text("independent base change\n")
        self.commit("base")
        self.base = self.git(self.source, "rev-parse", "HEAD")
        self.git(self.source, "switch", "-q", "-c", "unrelated", self.common)
        (self.source / "archive-only").write_text("unrelated archived content\n")
        self.commit("archive")
        self.unrelated = self.git(self.source, "rev-parse", "HEAD")
        self.git(self.source, "tag", "-a", "historical-archive", "-m", "archive")
        self.checkout = self.root / "checkout"
        self.git(
            self.root,
            "clone",
            "-q",
            "--no-tags",
            "--depth=1",
            "--branch",
            "candidate",
            self.source.as_uri(),
            str(self.checkout),
        )
        # Detached auto-maintenance can write pack files during fixture cleanup.
        self.git(self.checkout, "config", "maintenance.auto", "false")

    def git(self, directory, *arguments):
        return subprocess.check_output(
            ["git", *arguments], cwd=directory, stderr=subprocess.PIPE, text=True
        ).strip()

    def commit(self, message):
        self.git(self.source, "add", ".")
        self.git(self.source, "commit", "-qm", message)

    def missing(self, commit):
        with self.assertRaises(subprocess.CalledProcessError):
            self.git(self.checkout, "cat-file", "-e", f"{commit}^{{commit}}")

    def archives_unselected(self):
        self.assertEqual(self.git(self.checkout, "tag"), "")
        with self.assertRaises(subprocess.CalledProcessError):
            self.git(
                self.checkout, "show-ref", "--verify", "refs/remotes/origin/unrelated"
            )

    @patch.dict(os.environ, {"GH_TOKEN": ""})
    def test_comparison_fetch_preserves_dirty_checkout_and_excludes_archives(self):
        self.missing(self.base)
        (self.checkout / "candidate").write_text("local edits\n")
        prepare(self.checkout, [self.base, self.head])
        self.assertEqual(self.git(self.checkout, "rev-parse", "HEAD"), self.head)
        self.assertEqual((self.checkout / "candidate").read_text(), "local edits\n")
        self.assertEqual(
            self.git(
                self.checkout, "diff", "--name-only", self.base, self.head
            ).splitlines(),
            ["base", "candidate"],
        )
        self.archives_unselected()

    @patch.dict(os.environ, {"GH_TOKEN": ""})
    def test_full_history_preserves_actual_merge_base_and_merge_tree(self):
        prepare(self.checkout, [self.base, self.head], full_history=True)
        self.assertEqual(
            self.git(self.checkout, "merge-base", self.base, self.head), self.common
        )
        self.assertEqual(
            self.git(self.checkout, "merge-tree", "--write-tree", self.base, self.head),
            self.git(self.source, "merge-tree", "--write-tree", self.base, self.head),
        )
        self.assertEqual(
            self.git(self.checkout, "rev-parse", "--is-shallow-repository"), "false"
        )
        self.archives_unselected()

    @patch.dict(os.environ, {"GH_TOKEN": ""})
    def test_snapshot_only_fetch_supplies_base_content_without_other_history(self):
        prepare(self.checkout, [self.base, self.head], with_blobs=True)
        self.assertEqual(self.git(self.checkout, "rev-parse", "HEAD"), self.head)
        self.assertEqual(
            self.git(self.checkout, "show", f"{self.base}:base"),
            "independent base change",
        )
        self.assertEqual(
            self.git(self.checkout, "diff", "--numstat", self.base, self.head),
            self.git(self.source, "diff", "--numstat", self.base, self.head),
        )
        self.assertEqual(
            self.git(self.checkout, "rev-parse", "--is-shallow-repository"), "true"
        )
        self.missing(self.common)
        self.missing(self.unrelated)
        self.archives_unselected()

    @patch.dict(os.environ, {"GH_TOKEN": "", "GIT_NO_LAZY_FETCH": "1"})
    def test_snapshot_with_blobs_upgrades_a_cached_blobless_comparison(self):
        self.git(self.source, "config", "uploadpack.allowFilter", "true")
        self.git(self.source, "config", "uploadpack.allowReachableSHA1InWant", "true")
        prepare(self.checkout, [self.base, self.head])
        with self.assertRaises(subprocess.CalledProcessError):
            self.git(self.checkout, "show", f"{self.base}:base")
        prepare(self.checkout, [self.base, self.head], with_blobs=True)
        self.assertEqual(
            self.git(self.checkout, "show", f"{self.base}:base"),
            "independent base change",
        )
        self.missing(self.common)
        self.missing(self.unrelated)
        self.archives_unselected()

    @patch.dict(os.environ, {"GH_TOKEN": "", "GIT_NO_LAZY_FETCH": "1"})
    def test_full_history_with_blobs_upgrades_cached_blobless_history(self):
        self.git(self.source, "config", "uploadpack.allowFilter", "true")
        self.git(self.source, "config", "uploadpack.allowReachableSHA1InWant", "true")
        self.git(self.source, "switch", "-q", "main")
        (self.source / "base").write_text("base after cached snapshot\n")
        self.commit("new base")
        new_base = self.git(self.source, "rev-parse", "HEAD")
        prepare(self.checkout, [new_base, self.head], full_history=True)
        with self.assertRaises(subprocess.CalledProcessError):
            self.git(self.checkout, "show", f"{self.base}:base")
        prepare(
            self.checkout, [new_base, self.head], full_history=True, with_blobs=True
        )
        self.assertEqual(
            self.git(self.checkout, "show", f"{self.base}:base"),
            "independent base change",
        )
        self.assertEqual(
            self.git(self.checkout, "merge-tree", "--write-tree", new_base, self.head),
            self.git(self.source, "merge-tree", "--write-tree", new_base, self.head),
        )
        self.missing(self.unrelated)
        self.archives_unselected()

    @patch.dict(os.environ, {"GH_TOKEN": "", "GIT_NO_LAZY_FETCH": "1"})
    def test_full_history_with_blobs_unshallows_a_cached_blobless_snapshot(self):
        self.git(self.source, "config", "uploadpack.allowFilter", "true")
        self.git(self.source, "config", "uploadpack.allowReachableSHA1InWant", "true")
        prepare(self.checkout, [self.base, self.head])
        self.assertEqual(
            self.git(self.checkout, "rev-parse", "--is-shallow-repository"), "true"
        )
        prepare(
            self.checkout, [self.base, self.head], full_history=True, with_blobs=True
        )
        self.assertEqual(
            self.git(self.checkout, "rev-parse", "--is-shallow-repository"), "false"
        )
        self.assertEqual(
            self.git(self.checkout, "merge-tree", "--write-tree", self.base, self.head),
            self.git(self.source, "merge-tree", "--write-tree", self.base, self.head),
        )
        self.missing(self.unrelated)
        self.archives_unselected()

    @patch.dict(os.environ, {"GH_TOKEN": ""})
    def test_full_history_with_blobs_materializes_merge_without_lazy_fetch(self):
        self.git(self.source, "config", "uploadpack.allowFilter", "true")
        prepare(
            self.checkout, [self.base, self.head], full_history=True, with_blobs=True
        )
        self.git(self.checkout, "remote", "remove", "origin")
        merge = self.git(
            self.checkout, "merge-tree", "--write-tree", self.base, self.head
        )
        self.assertEqual(
            merge,
            self.git(self.source, "merge-tree", "--write-tree", self.base, self.head),
        )
        self.assertEqual(
            self.git(self.checkout, "show", f"{merge}:base"), "independent base change"
        )
        self.missing(self.unrelated)
        self.archives_unselected()

    @patch.dict(os.environ, {"GH_TOKEN": "", "GIT_NO_LAZY_FETCH": "1"})
    def test_selected_merge_blobs_leave_retired_history_unfetched(self):
        self.git(self.source, "config", "uploadpack.allowFilter", "true")
        self.git(self.source, "config", "uploadpack.allowReachableSHA1InWant", "true")
        retired = self.git(self.source, "rev-parse", f"{self.head}~1:candidate")
        prepare(self.checkout, [self.head, self.base], full_history=True)
        materialize_blobs(
            self.checkout, merge_blob_inputs(self.checkout, [self.head, self.base])
        )
        self.assertEqual(self.git(self.checkout, "rev-parse", "HEAD"), self.head)
        self.assertEqual(
            self.git(self.checkout, "rev-parse", "--is-shallow-repository"), "false"
        )
        self.assertEqual(
            self.git(self.checkout, "merge-base", self.base, self.head), self.common
        )
        with self.assertRaises(subprocess.CalledProcessError):
            self.git(self.checkout, "cat-file", "-t", retired)
        self.archives_unselected()
        self.git(self.checkout, "remote", "remove", "origin")
        self.assertEqual(
            self.git(self.checkout, "merge-tree", "--write-tree", self.base, self.head),
            self.git(self.source, "merge-tree", "--write-tree", self.base, self.head),
        )

    @patch.dict(os.environ, {"GH_TOKEN": "", "GIT_NO_LAZY_FETCH": "1"})
    def test_selected_blobs_preserve_real_rename_and_content_merge(self):
        self.git(self.source, "config", "uploadpack.allowFilter", "true")
        self.git(self.source, "config", "uploadpack.allowReachableSHA1InWant", "true")
        self.git(self.source, "switch", "-q", "candidate")
        self.git(self.source, "mv", "common", "renamed")
        self.commit("rename common")
        head = self.git(self.source, "rev-parse", "HEAD")
        self.git(self.source, "switch", "-q", "main")
        (self.source / "common").write_text("changed on base\n")
        self.commit("edit renamed source")
        base = self.git(self.source, "rev-parse", "HEAD")
        self.git(self.checkout, "fetch", "--depth=1", "origin", head)
        self.git(self.checkout, "checkout", "--detach", head)
        prepare(self.checkout, [head, base], full_history=True)
        materialize_blobs(self.checkout, merge_blob_inputs(self.checkout, [head, base]))
        self.git(self.checkout, "remote", "remove", "origin")
        tree = self.git(self.checkout, "merge-tree", "--write-tree", base, head)
        self.assertEqual(
            tree, self.git(self.source, "merge-tree", "--write-tree", base, head)
        )
        self.assertEqual(
            self.git(self.checkout, "show", f"{tree}:renamed"), "changed on base"
        )
        with self.assertRaises(subprocess.CalledProcessError):
            self.git(self.checkout, "show", f"{tree}:common")

    @patch.dict(os.environ, {"GH_TOKEN": "", "GIT_NO_LAZY_FETCH": "1"})
    def test_recursive_merge_bases_are_available_without_historical_blobs(self):
        self.git(self.source, "config", "uploadpack.allowFilter", "true")
        self.git(self.source, "config", "uploadpack.allowReachableSHA1InWant", "true")
        tree = self.git(self.source, "merge-tree", "--write-tree", self.base, self.head)
        left = self.git(
            self.source,
            "commit-tree",
            tree,
            "-p",
            self.head,
            "-p",
            self.base,
            "-m",
            "left",
        )
        right = self.git(
            self.source,
            "commit-tree",
            tree,
            "-p",
            self.base,
            "-p",
            self.head,
            "-m",
            "right",
        )
        self.git(self.source, "update-ref", "refs/heads/left", left)
        self.git(self.source, "update-ref", "refs/heads/right", right)
        self.git(self.checkout, "fetch", "--depth=1", "origin", left)
        self.git(self.checkout, "checkout", "--detach", left)
        prepare(self.checkout, [left, right], full_history=True)
        self.assertEqual(
            set(merge_input_commits(self.checkout, [left, right])),
            {left, right, self.head, self.base, self.common},
        )
        materialize_blobs(
            self.checkout, merge_blob_inputs(self.checkout, [left, right])
        )
        self.git(self.checkout, "remote", "remove", "origin")
        self.assertEqual(
            self.git(self.checkout, "merge-tree", "--write-tree", left, right), tree
        )

    @patch.dict(os.environ, {"GH_TOKEN": "", "GIT_NO_LAZY_FETCH": "1"})
    def test_qualification_fetches_actual_map_observations_only(self):
        self.git(self.source, "config", "uploadpack.allowFilter", "true")
        self.git(self.source, "config", "uploadpack.allowReachableSHA1InWant", "true")
        self.git(self.source, "switch", "-q", "candidate")
        (self.source / "mapped").mkdir()
        (self.source / "mapped/current.rs").write_text("historical mapped source\n")
        self.commit("historical source anchor")
        old = self.git(self.source, "rev-parse", "HEAD")
        (self.source / "mapped/current.rs").write_text("current mapped source\n")
        self.commit("current source observation")
        observed = self.git(self.source, "rev-parse", "HEAD")
        directory = self.source / "docs/modules/fixture"
        directory.mkdir(parents=True)
        (directory.parent / "MODULES.json").write_text(
            json.dumps(
                {"modules": [{"id": "fixture", "rootBindings": [{"path": "mapped"}]}]}
            )
        )
        (directory / "IMPLEMENTATION_MAP.json").write_text(
            json.dumps(
                {
                    "sourceBase": {
                        "commit": old,
                        "tree": self.git(self.source, "rev-parse", f"{old}^{{tree}}"),
                    },
                    "observedAtHead": {
                        "commit": observed,
                        "tree": self.git(
                            self.source, "rev-parse", f"{observed}^{{tree}}"
                        ),
                    },
                    "mappingSourceIdentityMode": "exact_blob",
                    "observedSourcePaths": ["mapped", "mapped/current.rs"],
                    "operations": [{"sourcePath": "mapped/current.rs"}],
                }
            )
        )
        (self.source / "scripts").mkdir()
        for name in ("hepta-implementation-maps.py", "hepta_module_source_roots.py"):
            shutil.copyfile(
                Path(__file__).parent / name, self.source / "scripts" / name
            )
        self.commit("exact map fixtures and actual readers")
        head = self.git(self.source, "rev-parse", "HEAD")
        retired = self.git(self.source, "rev-parse", f"{self.head}~1:candidate")
        self.git(self.checkout, "fetch", "--depth=1", "origin", head)
        self.git(self.checkout, "checkout", "--detach", head)
        prepare_qualification(self.checkout, [head])
        self.assertEqual(self.git(self.checkout, "rev-parse", "HEAD"), head)
        self.assertEqual(self.git(self.checkout, "status", "--porcelain=v1"), "")
        self.assertEqual(
            self.git(self.checkout, "show", f"{old}:mapped/current.rs"),
            "historical mapped source",
        )
        with self.assertRaises(subprocess.CalledProcessError):
            self.git(self.checkout, "cat-file", "-t", retired)
        self.archives_unselected()

    @patch.dict(os.environ, {"GH_TOKEN": "", "GIT_NO_LAZY_FETCH": "1"})
    def test_full_repository_scope_leaves_unused_base_blobs_unfetched(self):
        self.git(self.source, "config", "uploadpack.allowFilter", "true")
        self.git(self.source, "config", "uploadpack.allowReachableSHA1InWant", "true")
        prepare_scope(self.checkout, [self.head, self.base])
        self.assertEqual(self.git(self.checkout, "rev-parse", "HEAD"), self.head)
        self.assertEqual(
            self.git(
                self.checkout,
                "diff",
                "--no-renames",
                "--name-only",
                self.base,
                self.head,
            ),
            self.git(
                self.source, "diff", "--no-renames", "--name-only", self.base, self.head
            ),
        )
        with self.assertRaises(subprocess.CalledProcessError):
            self.git(self.checkout, "show", f"{self.base}:base")
        self.missing(self.common)
        self.archives_unselected()

    @patch.dict(os.environ, {"GH_TOKEN": "", "GIT_NO_LAZY_FETCH": "1"})
    def test_native_only_scope_leaves_unused_base_blobs_unfetched(self):
        self.git(self.source, "config", "uploadpack.allowFilter", "true")
        self.git(self.source, "config", "uploadpack.allowReachableSHA1InWant", "true")
        self.git(self.source, "switch", "-q", "-c", "scope-base", self.head)
        path = "codex-rs/hepta-neuron/src/lib.rs"
        target = self.source / path
        target.parent.mkdir(parents=True)
        target.write_text("pub fn old_source() {}\n")
        self.commit("native base source")
        base = self.git(self.source, "rev-parse", "HEAD")
        prepare_scope(self.checkout, [self.head, base])
        self.assertEqual(self.git(self.checkout, "rev-parse", "HEAD"), self.head)
        with self.assertRaises(subprocess.CalledProcessError):
            self.git(self.checkout, "show", f"{base}:{path}")
        self.archives_unselected()

    @patch.dict(os.environ, {"GH_TOKEN": "", "GIT_NO_LAZY_FETCH": "1"})
    def test_static_scope_materializes_original_snapshot_for_input_graph(self):
        self.git(self.source, "config", "uploadpack.allowFilter", "true")
        self.git(self.source, "config", "uploadpack.allowReachableSHA1InWant", "true")
        self.git(self.source, "switch", "-q", "-c", "scope-base", self.head)
        (self.source / "README.md").write_text("potential embedded input\n")
        self.commit("static base input")
        base = self.git(self.source, "rev-parse", "HEAD")
        prepare_scope(self.checkout, [self.head, base])
        self.git(self.checkout, "remote", "remove", "origin")
        self.assertEqual(self.git(self.checkout, "rev-parse", "HEAD"), self.head)
        self.assertEqual(
            self.git(self.checkout, "show", f"{base}:README.md"),
            "potential embedded input",
        )
        self.missing(self.common)

    @patch.dict(os.environ, {"GH_TOKEN": ""})
    def test_scope_unavailable_base_fails_without_replacing_checkout(self):
        with self.assertRaises(subprocess.CalledProcessError):
            prepare_scope(self.checkout, [self.head, "a" * 40])
        self.assertEqual(self.git(self.checkout, "rev-parse", "HEAD"), self.head)

    @patch.dict(os.environ, {"GH_TOKEN": ""})
    def test_unavailable_exact_commit_fails_without_replacing_checkout(self):
        with self.assertRaises(subprocess.CalledProcessError):
            prepare(self.checkout, ["a" * 40])
        self.assertEqual(self.git(self.checkout, "rev-parse", "HEAD"), self.head)

    def test_ref_names_are_rejected_before_network(self):
        with self.assertRaises(ValueError):
            prepare(self.checkout, ["main"])
        self.missing(self.base)

    @patch.dict(
        os.environ, {"GH_TOKEN": "test-only-token", "GITHUB_REPOSITORY": "owner/repo"}
    )
    def test_ci_token_cannot_be_sent_to_different_origin(self):
        with self.assertRaises(ValueError):
            fetch_environment(self.checkout)


if __name__ == "__main__":
    unittest.main()
