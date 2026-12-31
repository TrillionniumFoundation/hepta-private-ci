#!/usr/bin/env python3
"""Exercise current-source readers with both admitted binding formats."""

import copy
import hashlib
import importlib
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

ROOT = Path(__file__).resolve().parents[2]
MODULES = (
    "cognitive_learned_order", "memory_engram_resource_budget",
    "memory_engram_active_confidence", "memory_engram_path_compare",
    "agent_run_context", "objective_timestamp", "tabular_cell_bounds",
    "tabular_statistics", "tabular_grid_lookup", "ndu_aggregation", "ndu_preference",
)


def blob(raw):
    return hashlib.sha1(b"blob " + str(len(raw)).encode() + b"\0" + raw).hexdigest()


def identity(path, relative, extended):
    raw = path.read_bytes()
    row = {"path": relative, "bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}
    if extended:
        row["git_blob"] = blob(raw)
    return row


class QualificationSourceBindingTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory(prefix="hia-source-binding-")
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name).resolve()

    def fixture(self, module, extended):
        root = self.root / module
        contract = json.loads((ROOT / f"hia/{module}.buffer_contract.json").read_bytes())
        for row in contract["qualification_sources"]:
            path = root / row["path"]
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(b"x")
        source = root / f"hia/{module}.hepta"
        source.parent.mkdir(parents=True, exist_ok=True)
        source.write_bytes(b"x")
        lock = root / "hia/toolchain.json"
        lock.write_text(json.dumps({
            "revision": "dc7c2d68440cc030426054e19665b6f20a85290a",
            "bootstrap_sha256": "515c38463d19e40c88f136b70386902d5dfc9b6cc7ca8ddd2f18bee7a702aa3a",
        }) + "\n")
        contract["source_bytes"] = 1
        contract["source_sha256"] = hashlib.sha256(b"x").hexdigest()
        contract["qualification_sources"] = [
            identity(root / row["path"], row["path"], extended)
            for row in contract["qualification_sources"]]
        path = root / f"hia/{module}.buffer_contract.json"
        path.write_text(json.dumps(contract) + "\n")
        return root, path, contract

    def admit(self, module, root, contract):
        report = {"inputs": {str(root / "hia/toolchain.json"):
                             hashlib.sha256((root / "hia/toolchain.json").read_bytes()).hexdigest()},
                  "native_build": {"current_manifest_verified": True}}
        if module == "agent_run_context":
            gate = importlib.import_module("agent_run_context_original")
            with mock.patch.object(gate, "ROOT", root):
                gate.admit_sources(report)
        elif module.startswith("ndu_"):
            gate = importlib.import_module("ndu_abi_worker")
            shared = len(gate.SHARED_QUALIFICATION_PATHS)
            declared = json.loads((ROOT / f"hia/{module}.buffer_contract.json").read_bytes())
            paths = tuple(row["path"] for row in declared["qualification_sources"][:-shared])
            with mock.patch.object(gate, "ROOT", root):
                gate.current_sources(module, paths, report)
        else:
            gate = importlib.import_module(f"test_{module}_abi")
            with mock.patch.object(gate, "ROOT", root):
                if module == "objective_timestamp":
                    gate.qualification_sources(contract, report)
                elif module == "tabular_grid_lookup":
                    gate.admit_current_sources(report, {})
                elif module in ("tabular_cell_bounds", "tabular_statistics"):
                    gate.current_sources(root / f"hia/{module}.hepta", report)
                else:
                    gate.current_sources(report)
        return report

    def test_each_reader_accepts_original_and_git_blob_binding(self):
        for module in MODULES:
            for extended in (False, True):
                with self.subTest(module=module, git_blob=extended):
                    root, _, contract = self.fixture(module, extended)
                    report = self.admit(module, root, contract)
                    if module != "agent_run_context":
                        self.assertEqual(report["current_qualification_sources"],
                                         contract["qualification_sources"])

    def test_each_reader_rejects_malformed_fields_and_stale_identity(self):
        for module in MODULES:
            root, path, original = self.fixture(module, True)
            for case in ("extra-field", "missing-sha256", "boolean-size", "negative-size",
                         "wrong-size", "wrong-sha256", "wrong-git-blob", "invalid-git-blob",
                         "missing-row", "duplicate-row", "reordered-row", "different-path"):
                with self.subTest(module=module, mutation=case):
                    contract = copy.deepcopy(original)
                    rows = contract["qualification_sources"]
                    row = rows[0]
                    if case == "extra-field":
                        row["unrecognized_identity"] = "ignored metadata must not pass"
                    elif case == "missing-sha256":
                        row.pop("sha256")
                    elif case == "boolean-size":
                        row["bytes"] = True
                    elif case == "negative-size":
                        row["bytes"] = -1
                    elif case == "wrong-size":
                        row["bytes"] += 1
                    elif case == "wrong-sha256":
                        row["sha256"] = "0" * 64
                    elif case == "wrong-git-blob":
                        row["git_blob"] = "0" * 40
                    elif case == "invalid-git-blob":
                        row["git_blob"] = False
                    elif case == "missing-row":
                        rows.pop()
                    elif case == "duplicate-row":
                        rows[1] = copy.deepcopy(row)
                    elif case == "reordered-row":
                        rows[0], rows[1] = rows[1], rows[0]
                    else:
                        row["path"] = "../different.rs"
                    path.write_text(json.dumps(contract) + "\n")
                    with self.assertRaises((ValueError, AssertionError)):
                        self.admit(module, root, contract)

    def test_rehashed_current_bytes_do_not_hide_a_stale_git_blob(self):
        for module in MODULES:
            with self.subTest(module=module):
                root, path, contract = self.fixture(module, True)
                row = next(row for row in contract["qualification_sources"]
                           if row["path"].startswith("codex-rs/"))
                source = root / row["path"]
                source.write_bytes(b"changed caller\n")
                row.update(bytes=source.stat().st_size,
                           sha256=hashlib.sha256(source.read_bytes()).hexdigest())
                path.write_text(json.dumps(contract) + "\n")
                with self.assertRaisesRegex((ValueError, AssertionError), "Git blob"):
                    self.admit(module, root, contract)
                row["git_blob"] = blob(source.read_bytes())
                path.write_text(json.dumps(contract) + "\n")
                self.admit(module, root, contract)


class KnowledgeInputBindingTests(unittest.TestCase):
    def test_git_blob_extension_preserves_hash_and_format_checks(self):
        gate = importlib.import_module("test_knowledge_query_rules_abi")
        with tempfile.TemporaryDirectory(prefix="hia-knowledge-binding-") as directory:
            root = Path(directory).resolve()
            path = root / "caller.rs"
            path.write_bytes(b"x")
            for extended in (False, True):
                row = identity(path, "caller.rs", extended)
                gate.qualification_inputs(root, {"qualification_inputs": [row]}, {"inputs": {}})
            row = identity(path, "caller.rs", True)
            for key, value in (("bytes", True), ("bytes", 2), ("sha256", "0" * 64),
                               ("git_blob", "0" * 40), ("unknown", "value")):
                with self.subTest(field=key, value=value):
                    changed = dict(row, **{key: value})
                    with self.assertRaises(AssertionError):
                        gate.qualification_inputs(root, {"qualification_inputs": [changed]}, {"inputs": {}})


if __name__ == "__main__":
    unittest.main()
