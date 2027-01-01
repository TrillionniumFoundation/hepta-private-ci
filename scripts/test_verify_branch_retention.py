import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

import verify_branch_retention as verifier


class RetentionGitTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix="retention-real-git-")
        self.addCleanup(self.temp.cleanup)
        self.repo = Path(self.temp.name)
        self.git("init", "--initial-branch=main")
        self.git("config", "user.name", "Retention regression")
        self.git("config", "user.email", "retention-test@example.invalid")
        self.git("config", "commit.gpgsign", "false")
        self.write({"change.txt": "old\n", "delete.txt": "keep until deleted\n"})
        self.git("add", "--all")
        self.git("commit", "-m", "base")
        self.base = self.git("rev-parse", "HEAD")

    def git(self, *args):
        env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
        env.update(GIT_CONFIG_GLOBAL=os.devnull, GIT_CONFIG_SYSTEM=os.devnull)
        return (
            subprocess.check_output(
                ["git", "-C", str(self.repo), *args],
                env=env,
                stderr=subprocess.PIPE,
            )
            .decode()
            .strip()
        )

    def write(self, changes):
        for name, content in changes.items():
            path = self.repo / name
            if content is None:
                path.unlink()
            else:
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_text(content, encoding="utf-8")

    def commit_on(self, branch, base, changes):
        self.git("checkout", "-B", branch, base)
        self.write(changes)
        self.git("add", "--all")
        self.git("commit", "--allow-empty", "-m", branch + ": " + repr(changes))
        return self.git("rev-parse", "HEAD")

    def graph_commit(self, tree, parents, message):
        args = ["commit-tree", tree]
        for parent in parents:
            args.extend(["-p", parent])
        return self.git(*args, "-m", message)

    def manifest(self, rows, protected=()):
        return {
            "schema": verifier.INPUT_SCHEMA,
            "ref_prefix": "refs/heads/",
            "main_ref": "refs/heads/main",
            "protected_branches": list(protected),
            "candidates": rows,
        }

    def historical(self, name="candidate"):
        witness = self.commit_on("main", self.base, {"change.txt": "retained\n"})
        tree = self.git("rev-parse", witness + "^{tree}")
        main = self.commit_on("main", witness, {"later.txt": "new main work\n"})
        head = self.graph_commit(tree, [self.base], "independent identical tree")
        self.git("update-ref", "refs/heads/" + name, head)
        return main, {
            "kind": "historical_same_tree",
            "ref": "refs/heads/" + name,
            "head": head,
            "witness": witness,
            "expected_tree": tree,
        }

    def run_audit(self, main, row, protected=()):
        return verifier.audit(self.repo, main, self.manifest([row], protected))

    def assert_rejected(self, result, code):
        self.assertFalse(result["all_candidates_valid"])
        self.assertEqual(result["validated_candidates"], [])
        self.assertEqual(result["rejected_candidates"][0]["code"], code)
        self.assertFalse(result["deletion_authorized"])

    def test_historical_tree_requires_main_witness_and_preserves_repository(self):
        main, row = self.historical()
        self.git("update-ref", "refs/heads/retained-base", self.base)
        self.git("update-ref", "refs/heads/research/HiA-old", self.base)
        before = (
            self.git("show-ref"),
            (self.repo / ".git/index").read_bytes(),
            (self.repo / ".git/HEAD").read_bytes(),
            (self.repo / ".git/config").read_bytes(),
        )
        result = self.run_audit(main, row)
        after = (
            self.git("show-ref"),
            (self.repo / ".git/index").read_bytes(),
            (self.repo / ".git/HEAD").read_bytes(),
            (self.repo / ".git/config").read_bytes(),
        )
        self.assertEqual(before, after)
        self.assertTrue(result["all_candidates_valid"])
        candidate = result["validated_candidates"][0]
        self.assertFalse(candidate["already_in_main"])
        self.assertEqual(
            {r["ref"] for r in candidate["coverable_refs"]},
            {"refs/heads/candidate", "refs/heads/retained-base"},
        )
        self.assertFalse(result["deletion_authorized"])

    def test_changed_head_is_rejected_even_when_the_tree_is_identical(self):
        main, row = self.historical()
        moved = self.graph_commit(
            row["expected_tree"], [row["head"]], "new empty commit"
        )
        self.git("update-ref", row["ref"], moved)
        self.assert_rejected(self.run_audit(main, row), "candidate_head_changed")

    def test_equal_tree_outside_main_history_is_not_a_witness(self):
        main, row = self.historical()
        row["witness"] = self.graph_commit(
            row["expected_tree"], [self.base], "unrelated witness"
        )
        self.assert_rejected(self.run_audit(main, row), "witness_not_in_main")

    def test_different_tree_is_rejected_despite_a_valid_main_ancestor(self):
        main, row = self.historical()
        row["witness"] = self.base
        self.assert_rejected(self.run_audit(main, row), "different_tree")

    def test_endpoint_checks_add_modify_delete_and_keeps_unrelated_main_work(self):
        changes = {
            "change.txt": "new\n",
            "delete.txt": None,
            "unique.txt": "retained\n",
        }
        head = self.commit_on("candidate", self.base, changes)
        main = self.commit_on(
            "main", self.base, {**changes, "main-only.txt": "independent\n"}
        )
        row = {
            "kind": "endpoint_postimages",
            "ref": "refs/heads/candidate",
            "head": head,
            "expected_merge_base": self.base,
        }
        result = self.run_audit(main, row)
        self.assertTrue(result["all_candidates_valid"])
        proof = result["validated_candidates"][0]["proof"]
        self.assertEqual(proof["changed_path_count"], 3)
        self.assertEqual({p["path"] for p in proof["postimages"]}, set(changes))
        deletion = next(p for p in proof["postimages"] if p["path"] == "delete.txt")
        self.assertIsNone(deletion["candidate"])
        self.assertIsNone(deletion["main"])

    def test_canonical_main_remains_protected_when_auditing_an_integration_ref(self):
        changes = {"change.txt": "retained\n"}
        head = self.commit_on("candidate", self.base, changes)
        integration = self.commit_on(
            "integration", self.base, {**changes, "integration-only.txt": "other\n"}
        )
        row = {
            "kind": "endpoint_postimages",
            "ref": "refs/heads/candidate",
            "head": head,
        }
        manifest = self.manifest([row])
        manifest["main_ref"] = "refs/heads/integration"
        result = verifier.audit(self.repo, integration, manifest)
        self.assertTrue(result["all_candidates_valid"])
        coverage = result["validated_candidates"][0]["coverable_refs"]
        self.assertEqual({row["ref"] for row in coverage}, {"refs/heads/candidate"})

    def test_uncovered_unique_file_and_unmatched_deletion_are_rejected(self):
        for changes in ({"unique.txt": "omitted\n"}, {"delete.txt": None}):
            with self.subTest(changes=changes):
                head = self.commit_on("candidate", self.base, changes)
                main = self.commit_on(
                    "main", self.base, {"main-only.txt": "other work\n"}
                )
                row = {
                    "kind": "endpoint_postimages",
                    "ref": "refs/heads/candidate",
                    "head": head,
                }
                self.assert_rejected(self.run_audit(main, row), "postimage_not_in_main")

    def test_deleted_file_replaced_by_a_directory_in_main_is_not_absent(self):
        head = self.commit_on("candidate", self.base, {"delete.txt": None})
        main = self.commit_on(
            "main", self.base, {"delete.txt": None, "delete.txt/child": "new\n"}
        )
        row = {
            "kind": "endpoint_postimages",
            "ref": "refs/heads/candidate",
            "head": head,
        }
        self.assert_rejected(self.run_audit(main, row), "postimage_not_in_main")

    def test_executable_mode_mismatch_is_rejected_with_identical_blob_bytes(self):
        self.git("checkout", "-B", "candidate", self.base)
        self.git("update-index", "--chmod=+x", "change.txt")
        self.git("commit", "-m", "executable mode only")
        head = self.git("rev-parse", "HEAD")
        self.git("checkout", "--", "change.txt")
        main = self.commit_on("main", self.base, {"main-only.txt": "other work\n"})
        row = {
            "kind": "endpoint_postimages",
            "ref": "refs/heads/candidate",
            "head": head,
        }
        self.assert_rejected(self.run_audit(main, row), "postimage_not_in_main")

    def test_crisscross_graph_with_two_merge_bases_is_rejected(self):
        tree = self.git("rev-parse", self.base + "^{tree}")
        left = self.graph_commit(tree, [self.base], "left")
        right = self.graph_commit(tree, [self.base], "right")
        head = self.graph_commit(tree, [left, right], "candidate merge")
        main = self.graph_commit(tree, [right, left], "main merge")
        self.git("update-ref", "refs/heads/candidate", head)
        self.git("update-ref", "refs/heads/main", main)
        row = {
            "kind": "endpoint_postimages",
            "ref": "refs/heads/candidate",
            "head": head,
        }
        self.assert_rejected(self.run_audit(main, row), "merge_base_count")

    def test_hia_and_all_default_dependencies_cannot_be_unprotected_by_empty_input(
        self,
    ):
        main, row = self.historical()
        for name in [
            "research/new-HiA-owner",
            *sorted(verifier.DEFAULT_PROTECTED_BRANCHES),
        ]:
            with self.subTest(name=name):
                ref = "refs/heads/" + name
                self.git("update-ref", ref, row["head"])
                self.assert_rejected(
                    self.run_audit(main, {**row, "ref": ref}),
                    "protected_candidate",
                )
                self.git("update-ref", "-d", ref)

    def test_additional_protection_and_protected_alias_ancestry_are_rejected(self):
        main, row = self.historical()
        self.assert_rejected(
            self.run_audit(main, row, ["candidate"]), "protected_candidate"
        )
        self.git("update-ref", "refs/heads/research/HiA-alias", row["head"])
        self.assert_rejected(self.run_audit(main, row), "new_protected_ancestry")

    def test_cli_rejects_stale_main_and_duplicate_manifest_keys(self):
        _main, row = self.historical()
        path = self.repo / "input.json"
        path.write_text(json.dumps(self.manifest([row])), encoding="utf-8")
        command = [
            sys.executable,
            "-B",
            str(Path(verifier.__file__)),
            "--repo",
            str(self.repo),
            "--main-sha",
            self.base,
            "--candidates",
            str(path),
        ]
        result = subprocess.run(command, capture_output=True, text=True, check=False)
        self.assertEqual(result.returncode, 2)
        self.assertEqual(
            json.loads(result.stdout)["error"]["code"], "main_head_changed"
        )
        path.write_text('{"schema":"one","schema":"two"}', encoding="utf-8")
        result = subprocess.run(command, capture_output=True, text=True, check=False)
        self.assertEqual(result.returncode, 2)
        self.assertEqual(
            json.loads(result.stdout)["error"]["code"], "duplicate_json_key"
        )


if __name__ == "__main__":
    unittest.main()
