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
from unittest import mock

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
        cls.current_paths = [row["path"] for row in json.loads(
            (ROOT / "hia/objective_timestamp.buffer_contract.json").read_bytes())["qualification_sources"]]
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
            *qualification.TIMESTAMP_ORIGINAL_FIXTURES.values(),
            *self.current_paths,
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


    def test_current_extensions_retain_each_exact_original_input(self):
        result = qualification.admit_algorithm_inputs(self.repo)
        extensions = result["current_input_extensions"]
        self.assertEqual({row["path"] for row in extensions},
                         set(qualification.TIMESTAMP_ORIGINAL_FIXTURES))
        for row in extensions:
            raw = (self.repo / row["original_fixture"]).read_bytes()
            self.assertEqual(len(raw), row["original_bytes"])
            self.assertEqual(hashlib.sha256(raw).hexdigest(), row["original_sha256"])
            self.assertIs(row["original_algorithms_and_tests_preserved"], True)
        self.assertIs(result["current_build_qualified"], False)
        self.assertIs(result["historical_pass_transferred"], False)

    def test_exact_original_route_remains_available(self):
        for relative, fixture in qualification.TIMESTAMP_ORIGINAL_FIXTURES.items():
            (self.repo / relative).write_bytes((self.repo / fixture).read_bytes())
        result = qualification.admit_algorithm_inputs(self.repo)
        self.assertEqual(result["original_algorithm_inputs_verified"], 8)
        self.assertEqual(result["current_input_extensions"], [])

    def test_retained_original_extensions_cannot_be_changed_or_removed(self):
        for fixture in qualification.TIMESTAMP_ORIGINAL_FIXTURES.values():
            path = self.repo / fixture
            original = path.read_bytes()
            with self.subTest(path=fixture, mutation="changed"):
                path.write_bytes(original + b"\n")
                with self.assertRaises(ValueError):
                    qualification.admit_algorithm_inputs(self.repo)
            path.write_bytes(original)
            with self.subTest(path=fixture, mutation="missing"):
                path.unlink()
                with self.assertRaises(ValueError):
                    qualification.admit_algorithm_inputs(self.repo)
            path.write_bytes(original)

    def test_contract_extensions_cannot_change_algorithm_or_source_authority(self):
        path = self.repo / "hia/objective_timestamp.buffer_contract.json"
        original = path.read_bytes()
        value = json.loads(original)
        mutations = []
        changed = copy.deepcopy(value)
        changed["output"]["maximum_microseconds"] += 1
        mutations.append(changed)
        changed = copy.deepcopy(value)
        changed["source_authority"]["fixture_sha256"] = "0" * 64
        mutations.append(changed)
        changed = copy.deepcopy(value)
        changed["source_selection"]["historical_qualification_transferred"] = True
        mutations.append(changed)
        changed = copy.deepcopy(value)
        changed["qualification_sources"].pop()
        mutations.append(changed)
        changed = copy.deepcopy(value)
        changed["unrecognized_extension"] = True
        mutations.append(changed)
        for index, changed in enumerate(mutations):
            with self.subTest(mutation=index):
                path.write_text(json.dumps(changed, indent=2) + "\n")
                with self.assertRaises(ValueError):
                    qualification.admit_algorithm_inputs(self.repo)
        path.write_bytes(original)

    def test_a_reviewed_digest_cannot_hide_changed_original_abi_cases(self):
        path = self.repo / "hia/tests/test_objective_timestamp_abi.py"
        original = path.read_bytes()
        changed = original.replace(b"for size in range(96):", b"for size in range(95):")
        self.assertNotEqual(changed, original)
        path.write_bytes(changed)
        with mock.patch.object(qualification, "TIMESTAMP_CURRENT_ABI",
                               (len(changed), hashlib.sha256(changed).hexdigest())):
            with self.assertRaisesRegex(ValueError, "original timestamp ABI algorithms"):
                qualification.admit_algorithm_inputs(self.repo)

    def test_original_and_extended_inputs_cannot_be_mixed(self):
        for relative, fixture in qualification.TIMESTAMP_ORIGINAL_FIXTURES.items():
            path = self.repo / relative
            current = path.read_bytes()
            with self.subTest(path=relative):
                path.write_bytes((self.repo / fixture).read_bytes())
                with self.assertRaises(ValueError):
                    qualification.admit_algorithm_inputs(self.repo)
            path.write_bytes(current)

    def test_current_binding_refresh_requires_the_actual_caller_bytes(self):
        relative = "codex-rs/hepta-agentd/src/objective_runtime.rs"
        caller = self.repo / relative
        caller.write_bytes(caller.read_bytes() + b"\n// changed current caller\n")
        with self.assertRaises(ValueError):
            qualification.admit_algorithm_inputs(self.repo)
        contract_path = self.repo / "hia/objective_timestamp.buffer_contract.json"
        contract = json.loads(contract_path.read_bytes())
        for row in contract["qualification_sources"]:
            if row["path"] == relative:
                raw = caller.read_bytes()
                row.update(bytes=len(raw), sha256=hashlib.sha256(raw).hexdigest())
        contract_path.write_text(json.dumps(contract, indent=2) + "\n")
        result = qualification.admit_algorithm_inputs(self.repo)
        self.assertEqual(len(result["current_input_extensions"]), 2)
        self.assertIs(result["current_build_qualified"], False)
        self.assertIs(result["historical_pass_transferred"], False)



class LearnedOrderSourceInventoryTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory(prefix="hia-learned-inputs-")
        self.addCleanup(temporary.cleanup)
        self.repo = Path(temporary.name) / "repo"
        self.directory = Path(temporary.name) / "native"
        self.relative = ("callers/rank.rs", "callers/context.rs")
        self.script = self.repo / "hia/tests/test_cognitive_learned_order_abi.py"
        self.contract = self.repo / "hia/cognitive_learned_order.buffer_contract.json"
        files = {
            self.repo / "hia/cognitive_learned_order.hepta": b"selector fixture\n",
            self.script: ("QUALIFICATION_PATHS = " + repr(self.relative) + "\n").encode(),
            self.repo / "hia/tests/cognitive_learned_order_original.py": b"# oracle fixture\n",
            self.directory / "libcodex_hia_cognitive_learned_order.so": b"identity only\n",
        }
        files.update({self.repo / name: name.encode() for name in self.relative})
        for path, raw in files.items():
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(raw)
        self.rows = [{"path": name, "bytes": len(files[self.repo / name]),
                      "sha256": hashlib.sha256(files[self.repo / name]).hexdigest()}
                     for name in self.relative]
        self.contract.write_text(json.dumps({"qualification_sources": self.rows}) + "\n")
        self.value = {
            "current_qualification_sources": copy.deepcopy(self.rows),
            "source_and_library": {str(path): hashlib.sha256(path.read_bytes()).hexdigest()
                                   for path in (*files, self.contract)},
        }

    def admit(self):
        recorded = {}
        def record(path, expected):
            actual = qualification.C.identity(path)
            qualification.C.require(actual["sha256"] == expected, "input bytes differ")
            recorded[str(path)] = expected
        qualification._admit_learned_order_sources(
            self.repo, self.directory, self.value, record)
        return recorded

    def rewrite_inventory(self, rows, declared=None):
        self.contract.write_text(json.dumps({"qualification_sources": rows}) + "\n")
        self.value["current_qualification_sources"] = copy.deepcopy(rows)
        if declared is not None:
            self.script.write_text("QUALIFICATION_PATHS = " + repr(declared) + "\n")
        for path in (self.script, self.contract):
            self.value["source_and_library"][str(path)] = hashlib.sha256(path.read_bytes()).hexdigest()

    def test_current_inventory_preserves_each_original_and_current_input(self):
        self.assertEqual(self.admit(), self.value["source_and_library"])
        self.assertEqual(len(self.admit()), 7)

    def test_historical_four_inputs_do_not_cover_current_callers(self):
        self.value["source_and_library"] = {
            name: digest for name, digest in self.value["source_and_library"].items()
            if name != str(self.contract) and "/callers/" not in name}
        with self.assertRaises(ValueError):
            self.admit()

    def test_coherently_rehashed_contract_cannot_omit_declared_caller(self):
        self.rewrite_inventory(self.rows[:-1])
        with self.assertRaises(ValueError):
            self.admit()

    def test_changed_caller_bytes_are_rejected(self):
        path = self.repo / self.relative[0]
        path.write_bytes(b"x" * path.stat().st_size)
        with self.assertRaises(ValueError):
            self.admit()

    def test_unexpected_input_is_rejected(self):
        path = self.repo / "unexpected.rs"
        path.write_bytes(b"unbound")
        self.value["source_and_library"][str(path)] = hashlib.sha256(path.read_bytes()).hexdigest()
        with self.assertRaises(ValueError):
            self.admit()

    def test_coherent_path_escape_is_rejected(self):
        rows = copy.deepcopy(self.rows)
        rows[0]["path"] = "../outside.rs"
        self.rewrite_inventory(rows, tuple(row["path"] for row in rows))
        with self.assertRaises(ValueError):
            self.admit()

    def test_repeated_current_path_is_rejected(self):
        rows = [self.rows[0], self.rows[0]]
        self.rewrite_inventory(rows, tuple(row["path"] for row in rows))
        with self.assertRaises(ValueError):
            self.admit()

    def test_missing_current_source_observation_is_rejected(self):
        del self.value["current_qualification_sources"]
        with self.assertRaises(ValueError):
            self.admit()

    def test_current_caller_git_blob_is_checked_independently(self):
        rows = copy.deepcopy(self.rows)
        for row in rows:
            raw = (self.repo / row["path"]).read_bytes()
            row["git_blob"] = hashlib.sha1(
                b"blob " + str(len(raw)).encode() + b"\0" + raw).hexdigest()
        self.rewrite_inventory(rows)
        self.assertEqual(self.admit(), self.value["source_and_library"])
        rows[0]["git_blob"] = "0" * 40
        self.rewrite_inventory(rows)
        with self.assertRaisesRegex(ValueError, "Git blob"):
            self.admit()

    def test_unknown_current_caller_identity_extension_is_rejected(self):
        rows = copy.deepcopy(self.rows)
        rows[0]["unknown"] = "metadata must not be ignored"
        self.rewrite_inventory(rows)
        with self.assertRaisesRegex(ValueError, "fields differ"):
            self.admit()


if __name__ == "__main__":
    unittest.main()
