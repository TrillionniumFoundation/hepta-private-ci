"""Source decisions bind immutable Git objects without a merge or retirement."""

import json

import hepta_branch_consolidation as tool
from hepta_source_inspection import SourceInspectionError
from hepta_source_inventory import inventory_sources, read_heads
from test_hepta_branch_consolidation import GitRetirementFixture


class SourceInventoryFixture(GitRetirementFixture):
    def setUp(self):
        super().setUp()
        self.registry = self.root / "docs/modules/MODULES.json"
        self.registry.parent.mkdir(parents=True)
        self.registry.write_text(json.dumps({"modules": [
            {"id": "neuron.runtime", "rootBindings": [{"path": "owners/neuron"}]}
        ]}))
        self.commit_files({"owners/neuron/runtime.rs": "host reference\n"}, "module registry")
        tool.git(self.root, "push", "origin", "main")

    def commit_files(self, files, message):
        for relative, contents in files.items():
            path = self.root / relative
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(contents)
        tool.git(self.root, "add", ".")
        tool.git(self.root, "commit", "-m", message)

    def observe(self, **kwargs):
        return inventory_sources(self.root, tool.remote_heads(self.root), [], tool.REPOSITORY, **kwargs)

    def source_branch(self):
        tool.git(self.root, "switch", "-c", "research/native-donor")
        self.commit_files({"deep/source/kernel.hepta": "native implementation\n"}, "native donor")
        tool.git(self.root, "push", "origin", "research/native-donor")
        sha = tool.git(self.root, "rev-parse", "HEAD").stdout.strip()
        tool.git(self.root, "switch", "main")
        return sha

    def choice(self, revision, **overrides):
        selection = {"module": "neuron.runtime", "revision": revision,
                     "paths": ["deep/source/kernel.hepta"], "reason": "candidate for parity review"}
        selection.update(overrides)
        return {"sources": [selection]}

class SourceInventoryTests(SourceInventoryFixture):
    def test_inventory_is_reproducible_and_reads_frozen_registry(self):
        before = tool.git(self.root, "for-each-ref").stdout
        heads = tool.remote_heads(self.root)
        snapshot = self.home / "heads.tsv"
        snapshot.write_text("".join(f"{sha}\trefs/heads/{name}\n" for name, sha in heads.items()))
        self.assertEqual(read_heads(snapshot), heads)
        first = inventory_sources(self.root, heads, [], tool.REPOSITORY)
        self.registry.write_text("dirty invalid registry must not affect frozen inputs")
        second = inventory_sources(self.root, dict(reversed(list(heads.items()))), [], tool.REPOSITORY)
        self.assertEqual(first, second)
        self.assertEqual(tool.git(self.root, "for-each-ref").stdout, before)
        self.assertEqual(tool.remote_heads(self.root), heads)
        self.assertFalse(self.out.exists())
        self.assertFalse(first["retirementAuthorized"])
        self.assertFalse(first["currentRemoteStateVerified"])
        module = first["moduleSources"][0]
        self.assertEqual(module["referenceRevision"], heads["main"])
        self.assertEqual(module["referenceRoots"][0]["entry"][0], "40000")
        self.assertEqual(module["status"], "needs_source_selection")

    def test_selection_records_exact_donor_objects_without_qualification(self):
        donor = self.source_branch()
        before = tool.remote_heads(self.root)
        result = self.observe(selections=self.choice(donor))
        row = next(row for row in result["branches"] if row["sha"] == donor)
        self.assertEqual(row["preservationReason"], "hia_source_tree")
        self.assertEqual(row["hiaPaths"], ["deep/source/kernel.hepta"])
        self.assertEqual(row["disposition"], "keep_preserved")
        module = result["moduleSources"][0]
        selected = module["selection"]
        self.assertEqual(selected["revision"], donor)
        self.assertEqual(selected["tree"], tool.git(self.root, "rev-parse", f"{donor}^{{tree}}").stdout.strip())
        self.assertEqual(selected["paths"][0]["entry"][1], tool.git(self.root, "rev-parse", f"{donor}:deep/source/kernel.hepta").stdout.strip())
        self.assertFalse(selected["retainedByMain"])
        self.assertFalse(module["runtimeQualified"])
        self.assertEqual(module["status"], "source_selected_pending_behavior_validation")
        self.assertEqual(tool.remote_heads(self.root), before)

    def test_same_tree_history_and_pr_alias_are_kept(self):
        tool.git(self.root, "switch", "-c", "same-tree-history")
        tool.git(self.root, "commit", "--allow-empty", "-m", "unmerged provenance")
        tool.git(self.root, "branch", "same-commit-alias")
        tool.git(self.root, "push", "origin", "same-tree-history", "same-commit-alias")
        heads = tool.remote_heads(self.root)
        prs = [{"number": 1, "state": "open", "head_ref": "merged", "head_sha": heads["merged"],
                "head_repo": tool.REPOSITORY, "base_ref": "main", "base_sha": heads["main"]}]
        result = inventory_sources(self.root, heads, prs, tool.REPOSITORY)
        rows = {row["branch"]: row for row in result["branches"]}
        self.assertEqual(rows["merged"]["disposition"], "keep_pull_request")
        self.assertEqual(rows["same-tree-history"]["disposition"], "keep_unmerged")
        self.assertEqual(rows["same-commit-alias"]["disposition"], "keep_unmerged")
        self.assertEqual(rows["same-tree-history"]["tree"], rows["main"]["tree"])
        self.assertIn(["same-commit-alias", "same-tree-history"], result["aliases"]["sameCommit"].values())
        self.assertFalse(any(row["automaticallyDelete"] for row in rows.values()))

    def test_invalid_source_choices_fail_without_changing_refs(self):
        donor = self.source_branch()
        before = tool.git(self.root, "for-each-ref").stdout
        choices = [self.choice(donor, module="unregistered"),
                   self.choice("0" * 40), self.choice(donor, paths=["missing.hepta"]),
                   self.choice(donor, paths=["../escape"]), self.choice(donor, reason=""),
                   {"sources": None}, []]
        for choice in choices:
            with self.subTest(choice=choice), self.assertRaises(SourceInspectionError):
                self.observe(selections=choice)
        self.assertEqual(tool.git(self.root, "for-each-ref").stdout, before)

    def test_ref_or_pr_mismatch_is_rejected(self):
        heads = tool.remote_heads(self.root)
        with self.assertRaises(SourceInspectionError):
            inventory_sources(self.root, {**heads, "main": "--all"}, [], tool.REPOSITORY)
        prs = [{"number": 1, "state": "open", "head_ref": "merged", "head_sha": "0" * 40,
                "head_repo": tool.REPOSITORY, "base_ref": "main", "base_sha": heads["main"]}]
        with self.assertRaises(SourceInspectionError):
            inventory_sources(self.root, heads, prs, tool.REPOSITORY)
        snapshot = self.home / "duplicate-heads.tsv"
        snapshot.write_text(f"{heads['main']}\trefs/heads/main\n" * 2)
        with self.assertRaises(SourceInspectionError):
            read_heads(snapshot)
        self.assertEqual(tool.remote_heads(self.root), heads)

    def test_malformed_canonical_registry_is_not_replaced_by_a_new_plan(self):
        self.registry.write_text(json.dumps({"modules": [{"rootBindings": []}]}))
        self.commit_files({}, "invalid registry")
        tool.git(self.root, "push", "origin", "main")
        before = tool.remote_heads(self.root)
        with self.assertRaises(SourceInspectionError):
            self.observe()
        self.assertEqual(tool.remote_heads(self.root), before)
