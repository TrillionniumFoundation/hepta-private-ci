#!/usr/bin/env python3
"""Exercise orchestration and byte custody fixtures; these are not native executions."""
import argparse
import ast
import copy
import json
from pathlib import Path
import shutil
import sys
import tempfile
import unittest
from unittest.mock import patch

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "hia"))
import patch_application_ci as application
import qualification_custody as custody
import validate


class ApplicationAbiTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory(prefix="application-ci-")
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        self.repo, self.native = self.root / "repo", self.root / "native"
        for relative in ("hia/tests/test_patch_application_abi.py", "hia/patch_application.hepta",
                         "hia/patch_application_buffer_contract.json", "hia/build.py", "hia/cargo_build.rs"):
            path = self.repo / relative
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(b"raw ABI input fixture\n")
        for relative in ("patch_application.o", "patch_application.input.bin", "patch_application.namespaced.o",
                         "libcodex_hia_patch_application.a", "libcodex_hia_patch_application.so",
                         "bootstrap/B1.image.bin", "bootstrap/B2.image.bin", "bootstrap/B3.image.bin"):
            path = self.native / relative
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(b"native artifact binding fixture\n")
        lock = {"modules": ["patch_application"], "bootstrap_sha256": "a" * 64}
        (self.repo / "hia/toolchain.json").write_text(json.dumps(lock))
        (self.native / "build.json").write_text(json.dumps({"status": "built", "compiler_fixed_point": True,
            "compiler_sha256": "a" * 64, "toolchain": lock, "modules": {"patch_application": {}}}))
        self.value = {"schema": "codex.hia.patch-application-abi.v1", "passed": True,
            "native_calls": 2790, "error_no_write_cases": 1841, "legal_transitions": 25,
            "concurrent_calls": 512, "unaligned_disjoint_buffers": True, "skipped": 0,
            "source_and_artifacts_unchanged": True, "public_original_qualified": False,
            "cargo_qualified": False, "whole_product_qualified": False, "legacy_retirement_qualified": False,
            "build_report_sha256": custody.sha(self.native / "build.json"), "compiler_sha256": "a" * 64,
            "inputs": {str(path): {key: custody.identity(path)[key] for key in ("bytes", "sha256")}
                       for root in (self.repo, self.native) for path in root.rglob("*") if path.is_file()}}
        self.path = self.root / "raw.json"
        self.path.write_text(json.dumps(self.value))

    def test_complete_bindings_survive_relocated_matrix_replay(self):
        original = application.admit_abi(self.repo, self.native, self.path)
        repo, native = self.root / "new-source", self.root / "new-native"
        shutil.copytree(self.repo, repo)
        shutil.copytree(self.native, native)
        self.assertEqual(application.admit_abi(repo, native, self.path,
                         source_root=self.repo, native_root=self.native), original)
        (native / "patch_application.o").write_bytes(b"changed artifact")
        with self.assertRaisesRegex(ValueError, "input bytes changed"):
            application.admit_abi(repo, native, self.path, source_root=self.repo, native_root=self.native)

    def test_partial_stale_skipped_or_overclaimed_report_is_rejected(self):
        for changed in ({"native_calls": 1}, {"legal_transitions": 24}, {"skipped": 1},
                        {"passed": 1}, {"global_migration_qualified": True, "public_original_qualified": True},
                        {"build_report_sha256": "b" * 64}, {"compiler_sha256": "b" * 64}, {"inputs": {}}):
            with self.subTest(changed=changed):
                self.path.write_text(json.dumps({**self.value, **changed}))
                with self.assertRaises(ValueError):
                    application.admit_abi(self.repo, self.native, self.path)

    def test_input_cannot_escape_or_change_after_execution(self):
        escaped = self.root / "unrelated"
        escaped.write_bytes(b"unrelated")
        value = copy.deepcopy(self.value)
        value["inputs"][str(escaped)] = {key: custody.identity(escaped)[key] for key in ("bytes", "sha256")}
        self.path.write_text(json.dumps(value))
        with self.assertRaisesRegex(ValueError, "escaped"):
            application.admit_abi(self.repo, self.native, self.path)
        self.path.write_text(json.dumps(self.value))
        (self.repo / "hia/patch_application.hepta").write_bytes(b"changed source")
        with self.assertRaisesRegex(ValueError, "input bytes changed"):
            application.admit_abi(self.repo, self.native, self.path)

    def test_validator_command_uses_the_original_raw_parser(self):
        data = {"lock": {"revision": "a" * 40}, "owners": [], "link_owners": [], "python_owners": [],
                "domain_abi_modules": ["patch_application"], "platform_count": 0, "platform_components": []}
        captured = []
        def stage(run, name, command=None, **options):
            if name == application.ABI_STAGE:
                captured.append(command)
            result = {"temporary-directory": {"path": str(self.root)}, "manifest": data,
                      "rustc": {"path": sys.executable}, "nextest-configuration": {"sha256": "fixture"}}.get(name, {})
            item = {"name": name, "status": "passed", "result": result}
            run.summary["stages"].append(item)
            return item
        output = self.root / "run"
        output.mkdir()
        with patch.object(validate.Run, "stage", stage), \
             patch.object(validate, "prepare_runtime_support", return_value={}), \
             patch.object(validate, "owner_tests"):
            self.assertEqual(validate.validate(self.repo, output, self.root / "compiler", None,
                                              consumer_mode="default"), 0)
        self.assertEqual(len(captured), 1)
        source = ast.parse((REPO / "hia/tests/test_patch_application_abi.py").read_text())
        main = next(node for node in source.body if isinstance(node, ast.FunctionDef) and node.name == "main")
        parser_nodes = main.body[:5]
        self.assertEqual(ast.unparse(parser_nodes[-1]), "args = parser.parse_args()")
        namespace = {"argparse": argparse, "Path": Path, "ROOT": REPO, "__doc__": "actual parser"}
        with patch.object(sys, "argv", [str(captured[0][1]), *map(str, captured[0][2:])]):
            exec(compile(ast.Module(body=parser_nodes, type_ignores=[]), "actual-raw-parser", "exec"), namespace)
        self.assertEqual(vars(namespace["args"]), {"producer": self.repo,
                         "library_dir": output / "native", "report": output / "reports/patch_application-abi.json"})


if __name__ == "__main__":
    unittest.main()
