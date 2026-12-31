#!/usr/bin/env python3
"""Regression coverage for compiler upgrades and stale qualification bindings."""
import copy
import hashlib
import json
from pathlib import Path
import tempfile
import unittest
from unittest import mock

import refresh_qualification_contracts as refresh
import test_memory_engram_resource_budget_abi as budget

OLD_REVISION = "ef784f65c50bcc3c72ffffbb715caadcf0f96b44"
NEW_REVISION = "dc7c2d68440cc030426054e19665b6f20a85290a"
OLD_IMAGE = "8aeb7481ff89ac73e4ba9fa6fb276302a967895d9d9528d456c1f541382caf0a"
NEW_IMAGE = "515c38463d19e40c88f136b70386902d5dfc9b6cc7ca8ddd2f18bee7a702aa3a"


class QualificationRefreshTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.root = Path(self.temporary.name).resolve()
        self.contracts = {}
        for module in refresh.MODULES:
            source = "hia/" + module + ".hepta"
            gate = "hia/tests/test_" + module + "_abi.py"
            paths = (budget.QUALIFICATION_PATHS if module == budget.MODULE
                     else (source, gate, "hia/toolchain.json"))
            for relative in paths:
                path = self.root / relative
                path.parent.mkdir(parents=True, exist_ok=True)
                if not path.exists():
                    path.write_bytes(("fixture " + relative + "\n").encode())
            self.contracts[module] = {
                "schema": "codex.hia." + module.replace("_", "-") + "-buffer-contract.v1",
                "abi": "borrowed-buffers-u32-v1",
                "symbol": "codex_hia_" + module,
                "source_bytes": (self.root / source).stat().st_size,
                "source_sha256": budget.sha(self.root / source),
                "source_authority": copy.deepcopy(budget.AUTHORITY),
                "hepta_revision": OLD_REVISION,
                "qualification_sources": [{"path": path, "bytes": 0, "sha256": "0" * 64}
                                          for path in paths],
                "validation": {"source_state": "SOURCE_ONLY",
                               "historical_qualification_transferred": False,
                               "raw_current_locked_abi": "NOT_RUN", "raw_gate": gate},
            }
        self.set_lock(OLD_REVISION, OLD_IMAGE)
        for module, contract in self.contracts.items():
            for row in contract["qualification_sources"]:
                raw = (self.root / row["path"]).read_bytes()
                row.update(bytes=len(raw), sha256=hashlib.sha256(raw).hexdigest())
            self.save_contract(module, contract)

    def set_lock(self, revision, image):
        self.lock_path = self.root / "hia/toolchain.json"
        self.lock_path.write_text(json.dumps({
            "schema": "codex.hia.toolchain.v1", "revision": revision,
            "bootstrap_sha256": image, "target": "x86_64-unknown-linux-gnu",
            "modules": list(refresh.MODULES),
        }, indent=2) + "\n")

    def contract_path(self, module):
        return self.root / ("hia/" + module + ".buffer_contract.json")

    def save_contract(self, module, value):
        self.contract_path(module).write_text(json.dumps(value, indent=2) + "\n")

    def contract_bytes(self):
        return {module: self.contract_path(module).read_bytes() for module in refresh.MODULES}

    def report(self):
        return {"native_build": {"current_manifest_verified": True},
                "inputs": {str(self.lock_path): budget.sha(self.lock_path)}}

    def test_upgrade_refreshes_all_four_and_preserves_original_authority(self):
        before = self.contract_bytes()
        self.set_lock(NEW_REVISION, NEW_IMAGE)
        preview = refresh.refresh(self.root)
        self.assertEqual(len(preview["changed_contracts"]), 4)
        self.assertEqual(before, self.contract_bytes())
        result = refresh.refresh(self.root, write=True)
        self.assertFalse(result["qualification_executed"])
        for module, old_raw in before.items():
            old = json.loads(old_raw)
            new = json.loads(self.contract_path(module).read_bytes())
            self.assertEqual(new["hepta_revision"], NEW_REVISION)
            self.assertEqual([row["path"] for row in old["qualification_sources"]],
                             [row["path"] for row in new["qualification_sources"]])
            for key in old.keys() - {"hepta_revision", "qualification_sources"}:
                self.assertEqual(new[key], old[key])
        self.assertEqual(refresh.refresh(self.root)["changed_contracts"], [])

    def test_original_budget_gate_binds_each_actual_admitted_lock(self):
        for revision, image in ((OLD_REVISION, OLD_IMAGE), (NEW_REVISION, NEW_IMAGE)):
            with self.subTest(revision=revision):
                self.set_lock(revision, image)
                refresh.refresh(self.root, write=True)
                with mock.patch.object(budget, "ROOT", self.root):
                    bound = budget.current_sources(self.report())
                self.assertEqual(bound[str(self.lock_path)], budget.sha(self.lock_path))

    def test_budget_gate_rejects_missing_admission_stale_lock_and_wrong_authority(self):
        original = self.contract_bytes()
        for case in ("missing-admission", "wrong-lock-digest", "wrong-revision",
                     "wrong-authority", "missing-row", "changed-input"):
            with self.subTest(case=case):
                for module, raw in original.items():
                    self.contract_path(module).write_bytes(raw)
                report = self.report()
                contract = json.loads(original[budget.MODULE])
                if case == "missing-admission":
                    report.pop("native_build")
                elif case == "wrong-lock-digest":
                    report["inputs"][str(self.lock_path)] = "0" * 64
                elif case == "wrong-revision":
                    contract["hepta_revision"] = NEW_REVISION
                elif case == "wrong-authority":
                    contract["source_authority"]["revision"] = "0" * 40
                elif case == "missing-row":
                    contract["qualification_sources"].pop()
                else:
                    contract["qualification_sources"][-1]["sha256"] = "0" * 64
                self.save_contract(budget.MODULE, contract)
                with mock.patch.object(budget, "ROOT", self.root), self.assertRaises(ValueError):
                    budget.current_sources(report)

    def test_changed_hia_source_prevents_all_publication(self):
        before = self.contract_bytes()
        self.set_lock(NEW_REVISION, NEW_IMAGE)
        source = self.root / ("hia/" + refresh.MODULES[-1] + ".hepta")
        source.write_bytes(source.read_bytes() + b"changed\n")
        with self.assertRaisesRegex(ValueError, "HIA source changed"):
            refresh.refresh(self.root, write=True)
        self.assertEqual(before, self.contract_bytes())

    def test_invalid_lock_prevents_all_publication(self):
        before = self.contract_bytes()
        self.set_lock(NEW_REVISION, "not-a-compiler-image")
        with self.assertRaises(RuntimeError):
            refresh.refresh(self.root, write=True)
        self.assertEqual(before, self.contract_bytes())

    def test_duplicate_paths_and_escape_paths_are_rejected(self):
        for invalid in ("duplicate", "../outside", ".git/config"):
            with self.subTest(invalid=invalid):
                contract = copy.deepcopy(self.contracts[budget.MODULE])
                row = copy.deepcopy(contract["qualification_sources"][0])
                if invalid != "duplicate":
                    row["path"] = invalid
                contract["qualification_sources"].append(row)
                self.save_contract(budget.MODULE, contract)
                before = self.contract_bytes()
                with self.assertRaises(ValueError):
                    refresh.refresh(self.root, write=True)
                self.assertEqual(before, self.contract_bytes())

    def test_symlinked_inputs_are_not_followed(self):
        relative = budget.QUALIFICATION_PATHS[-1]
        path = self.root / relative
        target = self.root / "outside-input"
        target.write_bytes(path.read_bytes())
        path.unlink()
        path.symlink_to(target)
        before = self.contract_bytes()
        with self.assertRaisesRegex(ValueError, "physical"):
            refresh.refresh(self.root, write=True)
        self.assertEqual(before, self.contract_bytes())

    def test_refresh_preserves_and_recomputes_declared_git_blob_identity(self):
        for module in refresh.MODULES:
            contract = json.loads(self.contract_path(module).read_bytes())
            for row in contract["qualification_sources"]:
                raw = (self.root / row["path"]).read_bytes()
                row["git_blob"] = hashlib.sha1(
                    b"blob " + str(len(raw)).encode() + b"\0" + raw).hexdigest()
            self.save_contract(module, contract)
        self.set_lock(NEW_REVISION, NEW_IMAGE)
        refresh.refresh(self.root, write=True)
        for module in refresh.MODULES:
            contract = json.loads(self.contract_path(module).read_bytes())
            for row in contract["qualification_sources"]:
                raw = (self.root / row["path"]).read_bytes()
                self.assertEqual(set(row), {"path", "bytes", "sha256", "git_blob"})
                self.assertEqual(row["git_blob"], hashlib.sha1(
                    b"blob " + str(len(raw)).encode() + b"\0" + raw).hexdigest())
        with mock.patch.object(budget, "ROOT", self.root):
            budget.current_sources(self.report())

    def test_refresh_rejects_unknown_and_ill_typed_identity_fields(self):
        baseline = self.contract_bytes()
        for key, value in (("unknown", True), ("bytes", True), ("bytes", -1),
                           ("sha256", "not-a-digest"), ("git_blob", False),
                           ("git_blob", "0" * 39), ("git_blob", "G" * 40)):
            with self.subTest(field=key, value=value):
                for module, raw in baseline.items():
                    self.contract_path(module).write_bytes(raw)
                contract = json.loads(baseline[budget.MODULE])
                contract["qualification_sources"][0][key] = value
                self.save_contract(budget.MODULE, contract)
                before = self.contract_bytes()
                with self.assertRaisesRegex(ValueError, "fields differ"):
                    refresh.refresh(self.root, write=True)
                self.assertEqual(before, self.contract_bytes())


if __name__ == "__main__":
    unittest.main()
