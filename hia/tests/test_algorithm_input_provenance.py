#!/usr/bin/env python3
"""Check immutable algorithm provenance across current compiler lock upgrades."""
import copy
import hashlib
import json
from pathlib import Path
import shutil
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "hia"))
import consumer_qualification as qualification

PROFILES = (
    ("ef784f65c50bcc3c72ffffbb715caadcf0f96b44",
     "8aeb7481ff89ac73e4ba9fa6fb276302a967895d9d9528d456c1f541382caf0a"),
    ("dc7c2d68440cc030426054e19665b6f20a85290a",
     "515c38463d19e40c88f136b70386902d5dfc9b6cc7ca8ddd2f18bee7a702aa3a"),
)


class AlgorithmInputProvenanceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.capsule = qualification.capsule(ROOT, "p3")
        cls.lock = json.loads((ROOT / "hia/toolchain.json").read_bytes())
        cls.bindings = cls.capsule["unchanged_algorithm_input_bindings"]
        if len(cls.bindings) != 8:
            raise AssertionError("the complete original algorithm inventory is required")

    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory(prefix="algorithm-input-provenance-")
        self.addCleanup(self.temporary.cleanup)
        self.repo = Path(self.temporary.name)
        relative, _ = qualification.CAPSULES["p3"]
        self.capsule_path = self.repo / "hia/tests/fixtures" / relative
        for name in (
            "hia/toolchain.json",
            "hia/tests/fixtures/" + relative,
            *(row["path"] for row in self.bindings),
        ):
            destination = self.repo / name
            destination.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(ROOT / name, destination)
        self.lock_path = self.repo / "hia/toolchain.json"

    def write_lock(self, value):
        self.lock_path.write_text(json.dumps(value, sort_keys=True) + "\n")

    def test_both_real_compiler_locks_preserve_the_original_source_authority(self):
        original_capsule = self.capsule_path.read_bytes()
        for revision, bootstrap in PROFILES:
            with self.subTest(revision=revision):
                lock = copy.deepcopy(self.lock)
                lock.update(revision=revision, bootstrap_sha256=bootstrap)
                self.write_lock(lock)
                result = qualification.admit_algorithm_inputs(self.repo)
                self.assertEqual(result["original_algorithm_inputs_verified"], 8)
                self.assertEqual(result["original_compiler_revision"], self.capsule["compiler_revision"])
                self.assertEqual(result["original_bootstrap_sha256"], self.capsule["bootstrap_sha256"])
                self.assertEqual(result["current_compiler_revision"], revision)
                self.assertEqual(result["current_bootstrap_sha256"], bootstrap)
                self.assertEqual(result["current_toolchain_lock_sha256"],
                                 hashlib.sha256(self.lock_path.read_bytes()).hexdigest())
                self.assertIs(result["historical_pass_transferred"], False)
                self.assertIs(result["current_build_qualified"], False)
                self.assertEqual(self.capsule_path.read_bytes(), original_capsule)

    def test_every_original_algorithm_input_is_still_required(self):
        for row in self.bindings:
            path = self.repo / row["path"]
            original = path.read_bytes()
            with self.subTest(path=row["path"], mutation="changed"):
                path.write_bytes(original + b"\n")
                with self.assertRaises(ValueError):
                    qualification.admit_algorithm_inputs(self.repo)
                path.write_bytes(original)
            with self.subTest(path=row["path"], mutation="missing"):
                path.unlink()
                with self.assertRaises(ValueError):
                    qualification.admit_algorithm_inputs(self.repo)
                path.write_bytes(original)

    def test_historical_capsule_cannot_be_rebound_or_reduced(self):
        original = self.capsule_path.read_bytes()
        mutations = []
        value = copy.deepcopy(self.capsule)
        value["compiler_revision"] = PROFILES[0][0]
        mutations.append(value)
        value = copy.deepcopy(self.capsule)
        value["canonical_source"]["commit"] = "0" * 40
        mutations.append(value)
        value = copy.deepcopy(self.capsule)
        value["unchanged_algorithm_input_bindings"].pop()
        mutations.append(value)
        value = copy.deepcopy(self.capsule)
        value["old_success_transferred"] = True
        mutations.append(value)
        for index, value in enumerate(mutations):
            with self.subTest(mutation=index):
                self.capsule_path.write_text(json.dumps(value))
                with self.assertRaises(ValueError):
                    qualification.admit_algorithm_inputs(self.repo)
                self.capsule_path.write_bytes(original)

    def test_malformed_current_compiler_identities_are_refused(self):
        mutations = [[], None]
        for field, value in (
            ("schema", "unknown"),
            ("revision", None),
            ("revision", PROFILES[0][0][:-1]),
            ("revision", "G" * 40),
            ("bootstrap_sha256", None),
            ("bootstrap_sha256", PROFILES[0][1][:-1]),
            ("bootstrap_sha256", "G" * 64),
        ):
            lock = copy.deepcopy(self.lock)
            lock[field] = value
            mutations.append(lock)
        for index, lock in enumerate(mutations):
            with self.subTest(mutation=index):
                self.write_lock(lock)
                with self.assertRaises(ValueError):
                    qualification.admit_algorithm_inputs(self.repo)

    def test_current_target_and_unique_timestamp_inventory_remain_required(self):
        for modules in ([], "objective_timestamp", ["unrelated"],
                        ["objective_timestamp", "objective_timestamp"],
                        ["objective_timestamp", None]):
            with self.subTest(modules=modules):
                lock = copy.deepcopy(self.lock)
                lock["modules"] = modules
                self.write_lock(lock)
                with self.assertRaises(ValueError):
                    qualification.admit_algorithm_inputs(self.repo)
        lock = copy.deepcopy(self.lock)
        lock["target"] = "aarch64-unknown-linux-gnu"
        self.write_lock(lock)
        with self.assertRaises(ValueError):
            qualification.admit_algorithm_inputs(self.repo)

    def test_missing_or_symlinked_current_lock_is_refused(self):
        self.lock_path.unlink()
        with self.assertRaises(ValueError):
            qualification.admit_algorithm_inputs(self.repo)
        self.lock_path.symlink_to(ROOT / "hia/toolchain.json")
        with self.assertRaises(ValueError):
            qualification.admit_algorithm_inputs(self.repo)

    def test_original_algorithm_symlinks_are_refused(self):
        row = self.bindings[0]
        path = self.repo / row["path"]
        path.unlink()
        path.symlink_to(ROOT / row["path"])
        with self.assertRaises(ValueError):
            qualification.admit_algorithm_inputs(self.repo)


if __name__ == "__main__":
    unittest.main()
