from __future__ import annotations
import copy
import hashlib
import importlib.util
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SPEC = importlib.util.spec_from_file_location("successor_test_verifier", ROOT / "scripts/verify_hepta_callers.py")
MODULE = importlib.util.module_from_spec(SPEC)
sys.modules[SPEC.name] = MODULE
SPEC.loader.exec_module(MODULE)

class SuccessorBoundaryTests(unittest.TestCase):
    old = "struct TypedOwner; fn check() { original_guard(); }\n"
    live = "struct TypedOwner; fn check() { strict_guard(); original_guard(); }\n"

    def fixture(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        root = Path(temporary.name)
        path = "codex-rs/owner/src/lib.rs"
        target = root / path
        target.parent.mkdir(parents=True)
        target.write_text(self.live)
        guards = {
            "path": path, "required": ["struct TypedOwner"], "forbidden": ["RawVerifier"],
            "required_function_order": [{
                "function": "fn check(",
                "sequence": ["fn check(", ") { strict_guard(); original_guard(); }"],
            }],
        }
        record = {
            "schema": "hepta.caller-guard-successor.v1",
            "rule_id": "fixture-original-guard",
            "origin": {
                "commit": "1"*40, "path": path,
                "sha256": hashlib.sha256(self.old.encode()).hexdigest(),
                "source": self.old,
            },
            "live": [{"path": path, "sha256": hashlib.sha256(self.live.encode()).hexdigest(), "guards": guards}],
            "semantics": [{
                "original_requirement": "original_guard before successful return",
                "successor_path": path, "successor_function": "fn check(",
                "contract": "strict guard precedes the preserved original guard",
                "approval_manifest_sha256": "2"*64, "approval_proof_sha256": "3"*64,
            }],
        }
        row = {
            "path": path, "required": ["struct TypedOwner"], "forbidden": ["RawVerifier"],
            "required_function_order": [{"function": "fn check(", "sequence": ["fn check(", "original_guard();"]}],
            "successor_live_path": path, "guard_successor": record,
        }
        return root, target, row

    def verify(self, root, row):
        return MODULE._verify_protected_files(root, {"protected_file": [row]})

    def test_original_and_live_are_both_verified(self):
        root, _, row = self.fixture()
        self.assertEqual(self.verify(root, row), [row["path"]])

    def test_live_drift_is_not_hidden_by_original_source(self):
        root, target, row = self.fixture()
        target.write_text(self.live.replace("strict_guard();", ""))
        with self.assertRaisesRegex(MODULE.VerificationFailure, "live successor drift"):
            self.verify(root, row)

    def test_live_type_change_is_rejected(self):
        root, target, row = self.fixture()
        target.write_text(self.live.replace("TypedOwner", "RawVerifier"))
        with self.assertRaises(MODULE.VerificationFailure):
            self.verify(root, row)

    def test_wrong_module_cannot_supply_the_live_guard(self):
        root, _, row = self.fixture()
        other = "codex-rs/unrelated/src/lib.rs"
        target = root / other
        target.parent.mkdir(parents=True)
        target.write_text(self.live)
        row["guard_successor"]["live"][0]["path"] = other
        row["guard_successor"]["live"][0]["guards"]["path"] = other
        row["guard_successor"]["semantics"][0]["successor_path"] = other
        with self.assertRaisesRegex(MODULE.VerificationFailure, "declared live path"):
            self.verify(root, row)

    def test_missing_live_file_is_rejected(self):
        root, target, row = self.fixture()
        target.unlink()
        with self.assertRaises(MODULE.VerificationFailure):
            self.verify(root, row)

    def test_original_hash_drift_is_rejected(self):
        root, _, row = self.fixture()
        row["guard_successor"]["origin"]["source"] += " "
        with self.assertRaisesRegex(MODULE.VerificationFailure, "historical source binding"):
            self.verify(root, row)

    def test_original_guard_is_checked_even_with_matching_history_hash(self):
        root, _, row = self.fixture()
        origin = row["guard_successor"]["origin"]
        origin["source"] = "struct TypedOwner; fn check() { /* original_guard(); */ }\n"
        origin["sha256"] = hashlib.sha256(origin["source"].encode()).hexdigest()
        with self.assertRaisesRegex(MODULE.VerificationFailure, "required code order"):
            self.verify(root, row)

    def test_live_order_is_checked_even_with_matching_byte_hash(self):
        root, target, row = self.fixture()
        changed = self.live.replace("strict_guard(); original_guard();", "original_guard(); strict_guard();")
        target.write_text(changed)
        row["guard_successor"]["live"][0]["sha256"] = hashlib.sha256(changed.encode()).hexdigest()
        with self.assertRaisesRegex(MODULE.VerificationFailure, "required code order"):
            self.verify(root, row)

    def test_duplicate_and_unknown_records_are_rejected(self):
        root, _, row = self.fixture()
        row["guard_successor"]["live"].append(copy.deepcopy(row["guard_successor"]["live"][0]))
        with self.assertRaisesRegex(MODULE.VerificationFailure, "duplicate live"):
            self.verify(root, row)
        row["guard_successor"]["live"].pop()
        row["guard_successor"]["ignore_live_drift"] = True
        with self.assertRaisesRegex(MODULE.VerificationFailure, "unknown fields"):
            self.verify(root, row)

    def test_symlink_does_not_supply_live_guard(self):
        root, target, row = self.fixture()
        other = target.with_name("other.rs")
        target.rename(other)
        target.symlink_to(other.name)
        with self.assertRaisesRegex(MODULE.VerificationFailure, "regular file"):
            self.verify(root, row)

    def test_parent_escape_is_rejected(self):
        root, _, row = self.fixture()
        row["guard_successor"]["live"][0]["path"] = "../outside.rs"
        row["guard_successor"]["live"][0]["guards"]["path"] = "../outside.rs"
        with self.assertRaisesRegex(MODULE.VerificationFailure, "canonical and relative"):
            self.verify(root, row)

    def test_additional_current_guard_remains_mandatory(self):
        root, _, row = self.fixture()
        row["additional_guards"] = [{
            "path": row["path"], "required": ["missing_current_guard"], "forbidden": [],
        }]
        with self.assertRaisesRegex(MODULE.VerificationFailure, "missing_current_guard"):
            self.verify(root, row)


    def test_objective_sender_history_does_not_replace_live_guards(self):
        path = "codex-rs/hepta-memory/src/objective_sender_read.rs"
        data = MODULE._load_manifest(ROOT / "CALLERS.toml")
        rows = [row for row in data["protected_file"] if row["path"] == path]
        self.assertEqual(len(rows), 1)
        original = rows[0]
        self.assertEqual(
            original["guard_successor"]["rule_id"],
            "source-protected-668:" + path,
        )
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            for live in original["guard_successor"]["live"]:
                target = root / live["path"]
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_bytes((ROOT / live["path"]).read_bytes())
            self.assertEqual(self.verify(root, original), [path])
            source = (root / path).read_text()
            for marker in (
                ".sender_observation_transaction(&mut transaction)",
                "self.writer.sender_observation_authority().await?;",
            ):
                with self.subTest(marker=marker):
                    self.assertIn(marker, source)
                    changed = source.replace(marker, "/* removed live guard */", 1)
                    (root / path).write_text(changed)
                    row = copy.deepcopy(original)
                    live = next(x for x in row["guard_successor"]["live"] if x["path"] == path)
                    live["sha256"] = hashlib.sha256(changed.encode()).hexdigest()
                    with self.assertRaises(MODULE.VerificationFailure):
                        self.verify(root, row)
                    (root / path).write_text(source)

if __name__ == "__main__":
    unittest.main()
