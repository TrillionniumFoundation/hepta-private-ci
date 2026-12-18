"""Protect actual source and dependency trees using isolated local Git remotes."""

import json

import hepta_branch_consolidation as tool
from hepta_source_inspection import SourceInspectionError
from test_hepta_branch_consolidation import GitRetirementFixture


class SourceProtectionTests(GitRetirementFixture):
    def commit_files(self, files, message):
        for relative, text in files.items():
            path = self.root / relative
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(text, encoding="utf-8")
        tool.git(self.root, "add", ".")
        tool.git(self.root, "commit", "-m", message)

    def test_nested_real_sources_preserve_ordinary_named_merged_heads(self):
        for suffix in ("HEPTA", "hia"):
            name = "research/plain-language-" + str(len(suffix))
            tool.git(self.root, "switch", "-c", name)
            self.commit_files(
                {f"research/cell/operators/program.{suffix}": "native source\n"},
                "nested native source",
            )
            tool.git(self.root, "push", "origin", name)
            tool.git(self.root, "switch", "main")
            tool.git(self.root, "merge", "--ff-only", name)
        tool.git(self.root, "push", "origin", "main")
        plan, digest = self.prepare()
        rows = {row["branch"]: row for row in plan["branches"]}
        for name in ("research/plain-language-5", "research/plain-language-3"):
            self.assertEqual(
                (rows[name]["ancestorOfMain"], rows[name]["preservationReason"]),
                (True, "hia_source_tree"),
            )
        before = tool.remote_heads(self.root)
        tool.apply_retirement(self.root, self.out, digest)
        after = tool.remote_heads(self.root)
        for name in ("research/plain-language-5", "research/plain-language-3"):
            self.assertEqual(after[name], before[name])

    def test_plain_native_directory_protects_different_host_build_input(self):
        self.commit_files(
            {
                "runtime/Cargo.toml": "[package]\nname = 'fixture'\n",
                "runtime/build.rs": "fn main() {}\n",
                "runtime/src/lib.rs": "pub fn host() {}\n",
            },
            "host baseline",
        )
        tool.git(self.root, "branch", "runtime-original")
        tool.git(self.root, "push", "origin", "main", "runtime-original")
        tool.git(self.root, "switch", "-c", "native-source")
        self.commit_files(
            {
                "research/experiment/native/deeper/program.hepta": "native source\n",
                "research/experiment/native/migration.json": json.dumps(
                    {"candidate_modules": [{"source_path": "runtime/src/lib.rs"}]}
                ),
            },
            "declare native dependency in a plain ancestor directory",
        )
        tool.git(self.root, "push", "origin", "native-source")
        tool.git(self.root, "switch", "main")
        self.commit_files(
            {"runtime/build.rs": 'fn main() { println!("changed"); }\n'}, "host advance"
        )
        tool.git(self.root, "push", "origin", "main")
        plan, digest = self.prepare()
        row = next(row for row in plan["branches"] if row["branch"] == "runtime-original")
        self.assertEqual(row["preservationReason"], "hia_dependency_delta")
        self.assertIn("runtime/build.rs", plan["preservePaths"])
        before = tool.remote_heads(self.root)["runtime-original"]
        tool.apply_retirement(self.root, self.out, digest)
        self.assertEqual(tool.remote_heads(self.root)["runtime-original"], before)

    def test_explicit_dependency_directory_is_frozen_and_rechecked(self):
        self.commit_files({"abi/wire.json": '{"version":2}\n'}, "advance ABI")
        tool.git(self.root, "push", "origin", "main")
        plan = tool.plan_retirement(self.root, self.out, preserve_paths=("abi",))
        self.assertEqual(plan["preservePaths"], ["abi"])
        before = tool.remote_heads(self.root)
        receipt = tool.apply_retirement(self.root, self.out, tool.sha256(self.out / "plan.json"))
        self.assertEqual(receipt["branchesDeleted"], [])
        self.assertEqual(tool.remote_heads(self.root), before)

    def test_invalid_dependency_path_refuses_plan_without_deletion(self):
        before = tool.remote_heads(self.root)
        with self.assertRaises(SourceInspectionError):
            tool.plan_retirement(self.root, self.out, preserve_paths=("../outside",))
        self.assertEqual(tool.remote_heads(self.root), before)

    def test_legacy_plan_rechecks_nested_native_source(self):
        tool.git(self.root, "switch", "-c", "ordinary-source")
        self.commit_files({"deep/kernel/native.hepta": "native source\n"}, "native")
        tool.git(self.root, "push", "origin", "ordinary-source")
        tool.git(self.root, "switch", "main")
        tool.git(self.root, "merge", "--ff-only", "ordinary-source")
        tool.git(self.root, "push", "origin", "main")
        plan, _ = self.prepare()
        plan.pop("preservePaths")
        for row in plan["branches"]:
            if row["branch"] == "ordinary-source":
                row["disposition"] = "eligible_merged"
                row.pop("preservationReason")
        path = self.out / "plan.json"
        path.write_text(json.dumps(plan), encoding="utf-8")
        receipt = tool.apply_retirement(self.root, self.out, tool.sha256(path))
        self.assertNotIn("ordinary-source", receipt["branchesDeleted"])
        self.assertIn("ordinary-source", tool.remote_heads(self.root))
