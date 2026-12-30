#!/usr/bin/env python3
"""Scope and orchestration fixtures; no fabricated native execution or public corpus pass."""
import argparse
import ast
import copy
import hashlib
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "hia"))
import patch_application_ci as application
import patch_application_public_ci as public
import validate
import validation_matrix as matrix


class PublicScopeTests(unittest.TestCase):
    def test_policy_keeps_the_actual_nextest_and_v2_input_bindings(self):
        with tempfile.TemporaryDirectory(prefix="application-policy-") as temporary:
            root = Path(temporary)
            repo, output = root / "source", root / "output"
            names = [repo / "hia/tests" / name for name in public.SCRIPTS]
            names += [repo / "hia/similar_policy.py", output / "policy/config.json", output / "nextest.toml"]
            for path in names:
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_text(path.name)
            def row(path):
                return {key: public.custody.identity(path)[key] for key in ("path", "bytes", "sha256")}
            value = {"toolchain": {"policy": {"config": row(names[-2]), "wrapper": row(names[-3]),
                "receipt_root": str(output / "policy/receipts"), "source_inputs": [row(path) for path in [*names[:3], names[-1]]]}}}
            public.bind_policy(repo, output, value, repo, output)
            names[-1].write_text("changed nextest configuration")
            with self.assertRaisesRegex(ValueError, "input changed"):
                public.bind_policy(repo, output, value, repo, output)
            names[-1].write_text(names[-1].name)
            value["toolchain"]["policy"]["source_inputs"].pop(0)
            with self.assertRaisesRegex(ValueError, "omitted"):
                public.bind_policy(repo, output, value, repo, output)

    def test_archived_physical_fixture_must_match_the_actual_observed_tree(self):
        tree = ["path_hex=;kind=directory", "path_hex=61;kind=file;contents_hex=6263",
                "path_hex=64;kind=symlink;target_hex=61"]
        rows = {"case": {"kind": "directory"}, "case/a": {"kind": "file", "bytes": 2,
                "sha256": hashlib.sha256(b"bc").hexdigest()}, "case/d": {"kind": "symlink", "target": "a"}}
        public.check_fixture(tree, "case", set(rows), rows)
        for path, field, value in (("case/a", "sha256", "0" * 64), ("case/d", "target", "elsewhere")):
            changed = copy.deepcopy(rows)
            changed[path][field] = value
            with self.assertRaises(ValueError):
                public.check_fixture(tree, "case", set(changed), changed)
        with self.assertRaises(ValueError):
            public.check_fixture(tree, "case", {*rows, "case/unobserved"}, rows)

    def test_scope_rejects_stale_partial_skipped_and_overclaimed_results(self):
        source = {"revision": "1" * 40, "tree": "2" * 40}
        rust = {"sha256": public.policy.RUSTC_SHA, "version": "rustc 1.96.0 (fixture)"}
        value = {"schema": "codex.hia.native-patch-application-caller.v2", "passed": True,
            "reference_domain": "published-write-error-a53d660", "v1_contract_replaced": False,
            "historical_dependency_domain_equivalence_claimed": False, "complete_standalone_program_qualified": False,
            "global_migration_qualified": False, "complete_public_pairs": 2940, "actual_observer_processes": 5880,
            "source_and_artifacts_unchanged": True, "source_admission": {"passed": True,
                "producer": {"commit": source["revision"], "tree": source["tree"]}, "reference": {
                    "commit": "a53d6606382f736cc1069078a7b5589b015094c3", "crate_tree": "44ae31b5929f5c057e82ffef68a5fd75edd0ce3d",
                    "crate_files": 102, "files": {str(n): {} for n in range(102)}}},
            "reference_tests": {"passed": sorted({"tests::" + name for name in public.REFERENCE_TESTS} | {public.REGRESSION}), "skipped": 0},
            "toolchain": {"rustc_sha256": rust["sha256"], "rustc_version": rust["version"],
                          "cargo_version": "cargo 1.96.0 (fixture)", "historical_v1_compiler_replaced": False}}
        for label, (baseline, candidate) in public.COMPARISONS.items():
            value[label] = {"schema": "codex.hia.patch-application-public-observations.v1", "passed": True,
                "defined_pairs": 1470, "compared_pairs": 1470, "actual_processes": 2940, "skipped": 0,
                "mismatches": 0, "baseline": baseline, "candidate": candidate,
                "controlled_pending_or_cancellation_qualified": False}
        public.admit_scope(value, source, rust)
        for keys, changed in ((["complete_public_pairs"], 1), (["global_migration_qualified"], True),
                              (["source_admission", "producer", "commit"], "3" * 40),
                              (["reference_tests", "skipped"], 1),
                              (["published-reference-to-native", "actual_processes"], 2939),
                              (["published-reference-to-default", "mismatches"], 1),
                              (["toolchain", "rustc_sha256"], "4" * 64)):
            with self.subTest(keys=keys):
                wrong = copy.deepcopy(value)
                parent = wrong
                for key in keys[:-1]:
                    parent = parent[key]
                parent[keys[-1]] = changed
                with self.assertRaises(ValueError):
                    public.admit_scope(wrong, source, rust)

    def test_v2_plan_requires_both_comparisons_only_in_native_selected_lanes(self):
        data = {"lock": {"modules": ["patch_application"]}, "owners": [],
                "platform_components": [], "domain_abi_modules": ["patch_application"]}
        for mode in ("default", "native", "all"):
            selected = matrix.plan(data, mode, True)
            self.assertEqual(application.CALLER_STAGE in selected["reports"], mode != "default")
            self.assertEqual(application.CALLER_STAGE + "-target" in selected["stages"], mode != "default")
            self.assertIn(application.ABI_STAGE, selected["reports"])
            self.assertEqual(selected["junit"], {})

    def test_actual_caller_parser_and_critical_dependencies_are_connected(self):
        with tempfile.TemporaryDirectory(prefix="application-public-routing-") as temporary:
            root = Path(temporary)
            data = {"lock": {"revision": "a" * 40, "modules": ["patch_application"]}, "owners": [], "link_owners": [],
                    "domain_abi_modules": ["patch_application"], "platform_count": 0, "platform_components": []}
            real_stage = validate.Run.stage
            for failure in (None, "dispatch-original", "native-build", "policy-admission", application.ABI_STAGE, "reused-target"):
                output = root / (failure or "success")
                output.mkdir()
                commands = {}
                marker = output / "executed"
                if failure == "reused-target":
                    (output / "cargo" / application.CALLER_STAGE).mkdir(parents=True)
                def stage(run, name, command=None, **options):
                    commands[name] = command
                    if name == application.CALLER_STAGE + "-target":
                        return real_stage(run, name, command, **options)
                    if name == application.CALLER_STAGE:
                        probe = [sys.executable, "-c", "from pathlib import Path;Path(" + repr(str(marker)) + ").touch()"]
                        return real_stage(run, name, probe, cwd=root, depends=options["depends"],
                                          check=lambda _: {"orchestration_fixture_only": True})
                    result = {"temporary-directory": {"path": str(root)}, "manifest": data,
                              "rustc": {"path": sys.executable}, "nextest-configuration": {"sha256": "fixture"}}.get(name, {})
                    item = {"name": name, "status": "failed" if name == failure else "passed", "result": result}
                    run.summary["stages"].append(item)
                    return item
                with patch.object(validate.Run, "stage", stage), \
                     patch.object(validate, "prepare_runtime_support", return_value={}), patch.object(validate, "owner_tests"):
                    returned = validate.validate(root, output, root / "compiler", None, consumer_mode="native")
                self.assertEqual((returned, marker.exists()), (0, True) if failure is None else (1, False))
                command = commands[application.CALLER_STAGE]
                source = ast.parse((REPO / "hia/tests/test_native_patch_application_v2_caller.py").read_text())
                main = next(node for node in source.body if isinstance(node, ast.FunctionDef) and node.name == "main")
                nodes = main.body[:3]
                self.assertEqual(ast.unparse(nodes[-1]), "args = parser.parse_args()")
                namespace = {"argparse": argparse, "Path": Path, "__doc__": "actual parser"}
                with patch.object(sys, "argv", [str(command[1]), *map(str, command[2:])]):
                    exec(compile(ast.Module(body=nodes, type_ignores=[]), "actual-v2-parser", "exec"), namespace)
                self.assertEqual(vars(namespace["args"]), {"producer": root, "reference_repo": root,
                    "library_dir": output / "native", "rustc": Path(sys.executable),
                    "work_dir": output / (application.CALLER_STAGE + "-work"),
                    "report": output / "reports" / (application.CALLER_STAGE + ".json")})
                prepare = list(map(str, commands["policy-prepare"]))
                for name in public.SCRIPTS:
                    at = prepare.index(str(root / "hia/tests" / name))
                    self.assertEqual(prepare[at - 1], "--bind-input")


if __name__ == "__main__":
    unittest.main()
