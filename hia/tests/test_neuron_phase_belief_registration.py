#!/usr/bin/env python3
"""Exact Phase registration controls; no native, Rust, or owner execution."""

import ast
import copy
import hashlib
import importlib.util
import json
from pathlib import Path
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[2]
SOURCE = ROOT / "hia/memory_projection_digest_composition.py"
SPEC = importlib.util.spec_from_file_location("phase_registration_controls", SOURCE)
assert SPEC is not None and SPEC.loader is not None
API = importlib.util.module_from_spec(SPEC)
sys.modules[SPEC.name] = API
SPEC.loader.exec_module(API)

ORIGINAL_190 = {
    "hia/toolchain.json": (6404, "84fc6b0d2d7c3f32dff3db4903b60872a3b42e3f6dbdd2425df6d103a6654386"),
    "hia/joint_module_roles.json": (312025, "acebd4801f95ad2716befefc84348a18d365472a56608c5e2062601517f7f110"),
}
ORIGINAL_SOURCES = {
    "hia/memory_projection_digest_composition.py": (8603, "7a4216387035ef15893bc26f2f4119ae2b8f56f631a7437f91962ae37c4ea216"),
    "hia/tests/test_memory_projection_digest_composition.py": (7336, "4e9a67e7d4af11d41583b8ab96209a8f6c0b884ad95aef7b74ed3c6d343c1922"),
    "hia/tests/test_memory_projection_digest_source.py": (17641, "9f159c071fe6b90ebca173bc6abbffc55b9766d4a8ba1202575021f177db22a4"),
}
LAYER_SHA256 = "ee73e04d5f084475911364b0ac1cd51e993e85c2a8cb93af5a3e457d980e25bd"
CALL = """        lock, roles = project_phase_registration(self.root, lock, roles)
        modules, module_roles = lock["modules"], roles["modules"]
"""
SETUP = """        cls.lock, cls.roles = MODULE.project_phase_registration(
            ROOT, cls.lock, cls.roles
        )
"""
ADDED_INPUT_LINES = (
    '  "hia/neuron_phase_belief.hepta",\n',
    '  "hia/tests/test_neuron_phase_belief_registration.py",\n',
)

NATIVE_PROFILE_BLOCK = "        entry_profiles = {'token_budget': 'u64-pair-to-u64-v1', 'prefix_admission': 'u64-pair-to-u64-v1'}\n        if profile == 'current-locked' and 'neuron_phase_belief' in modules:\n            entry_profiles['neuron_phase_belief'] = 'borrowed-buffers-u32-v1'\n"
NATIVE_PROFILE_OLD = "                or lock.get('entry_profiles') != {'token_budget': 'u64-pair-to-u64-v1', 'prefix_admission': 'u64-pair-to-u64-v1'}):"
NATIVE_PROFILE_NEW = "                or lock.get('entry_profiles') != entry_profiles):"


def pin(raw):
    return len(raw), hashlib.sha256(raw).hexdigest()


class PhaseRegistrationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.lock = json.loads((ROOT / "hia/toolchain.json").read_bytes())
        cls.roles = json.loads((ROOT / "hia/joint_module_roles.json").read_bytes())
        cls.composition = API.Composition(ROOT)

    def reject(self, lock, roles):
        with self.assertRaises((AssertionError, KeyError, TypeError, ValueError)):
            self.composition.project_registrations(lock, roles)

    def test_complete_191_has_exact_190_inverse_without_mutation(self):
        before_lock = copy.deepcopy(self.lock)
        before_roles = copy.deepcopy(self.roles)
        self.assertEqual(len(self.lock["modules"]), 191)
        self.assertEqual(len(self.roles["modules"]), 191)
        lock, roles = API.project_phase_registration(ROOT, self.lock, self.roles)
        self.assertEqual(pin(API.encoded(lock)), ORIGINAL_190["hia/toolchain.json"])
        self.assertEqual(pin(API.encoded(roles)), ORIGINAL_190["hia/joint_module_roles.json"])
        self.assertEqual(self.lock, before_lock)
        self.assertEqual(self.roles, before_roles)
        self.assertIsNot(lock, self.lock)
        self.assertIsNot(roles, self.roles)

    def test_original_190_and_189_views_are_idempotent(self):
        lock, roles = API.project_phase_registration(ROOT, self.lock, self.roles)
        self.assertEqual(API.project_phase_registration(ROOT, lock, roles), (lock, roles))
        old_lock, old_roles, composed = self.composition.project_registrations(lock, roles)
        self.assertIs(composed, True)
        self.assertEqual(len(old_lock["modules"]), 189)
        self.assertEqual(API.project_phase_registration(ROOT, old_lock, old_roles),
                         (old_lock, old_roles))
        self.assertEqual(self.composition.project_registrations(self.lock, self.roles),
                         (old_lock, old_roles, True))

    def test_missing_duplicate_reordered_and_unknown_phase_entries_reject(self):
        variants = []
        lock = copy.deepcopy(self.lock)
        lock["modules"].pop()
        variants.append((lock, self.roles))
        roles = copy.deepcopy(self.roles)
        roles["modules"].pop()
        variants.append((self.lock, roles))
        for name in ("neuron_phase_belief", "unexpected_phase_module"):
            lock, roles = copy.deepcopy(self.lock), copy.deepcopy(self.roles)
            lock["modules"].append(name)
            roles["modules"].append(dict(roles["modules"][-1], module=name))
            variants.append((lock, roles))
        lock, roles = copy.deepcopy(self.lock), copy.deepcopy(self.roles)
        lock["modules"][-2:] = lock["modules"][-2:][::-1]
        roles["modules"][-2:] = roles["modules"][-2:][::-1]
        variants.append((lock, roles))
        for lock, roles in variants:
            with self.subTest(modules=lock["modules"][-3:]):
                self.reject(lock, roles)

    def test_phase_profile_is_exact_and_never_a_memory_profile(self):
        for value in (None, False, 0, [], {}, "u64-pair-to-u64-v1"):
            lock = copy.deepcopy(self.lock)
            lock["entry_profiles"]["neuron_phase_belief"] = value
            with self.subTest(value=value):
                self.reject(lock, self.roles)
        lock = copy.deepcopy(self.lock)
        del lock["entry_profiles"]["neuron_phase_belief"]
        self.reject(lock, self.roles)
        lock = copy.deepcopy(self.lock)
        lock["memory_profiles"]["neuron_phase_belief"] = "borrowed-buffers-u32-v1"
        self.reject(lock, self.roles)
        old_lock, old_roles = API.project_phase_registration(ROOT, self.lock, self.roles)
        old_lock["entry_profiles"]["neuron_phase_belief"] = "borrowed-buffers-u32-v1"
        self.reject(old_lock, old_roles)

    def test_all_phase_authority_booleans_have_exact_types(self):
        fields = (
            "production_protocol_superseded", "historical_qualification_transferred",
            "performance_qualified", "production_owner_linked",
        )
        for field in fields:
            for value in (True, 0, 0.0, None, "false"):
                roles = copy.deepcopy(self.roles)
                roles["modules"][-1][field] = value
                with self.subTest(field=field, value=value):
                    self.reject(self.lock, roles)
        for value in (False, 1, 1.0, None, "true"):
            roles = copy.deepcopy(self.roles)
            roles["modules"][-1]["static_native_qualification_required"] = value
            with self.subTest(value=value):
                self.reject(self.lock, roles)

    def test_every_phase_metadata_field_and_extra_field_are_bound(self):
        row = self.roles["modules"][-1]
        for field in row:
            roles = copy.deepcopy(self.roles)
            del roles["modules"][-1][field]
            with self.subTest(missing=field):
                self.reject(self.lock, roles)
        for field, value in (
            ("role", "current_opt_in_production"),
            ("replacement", "memory_projection_canonicalize"),
            ("production_link_sites", ["codex-rs/utils/hia-native/build.rs"]),
            ("consumer_packages", [{"package": "codex-hepta-neuron"}]),
            ("source_sha256", "0" * 64),
            ("source_git_blob", "0" * 40),
            ("hia_source", "hia/memory_projection_canonicalize.hepta"),
            ("authored_from_revision", "0" * 40),
            ("raw_abi_gate", "test_neuron_phase_belief_abi.py"),
            ("unexpected", False),
        ):
            roles = copy.deepcopy(self.roles)
            roles["modules"][-1][field] = value
            with self.subTest(field=field):
                self.reject(self.lock, roles)

    def test_complete_static_source_is_read_and_bound(self):
        source = (ROOT / "hia/neuron_phase_belief.hepta").read_bytes()
        API.exact(API.PHASE_IDENTITY, source)
        for changed in (source + b"\n", source[:-1], bytes([source[0] ^ 1]) + source[1:]):
            with tempfile.TemporaryDirectory() as temporary:
                root = Path(temporary)
                path = root / "hia/neuron_phase_belief.hepta"
                path.parent.mkdir()
                path.write_bytes(changed)
                with self.assertRaises(AssertionError):
                    API.project_phase_registration(root, self.lock, self.roles)

    def test_other_module_and_root_metadata_are_not_normalized(self):
        for field, value in (("source_sha256", "0" * 64), ("role", "retained_oracle_only")):
            roles = copy.deepcopy(self.roles)
            roles["modules"][0][field] = value
            with self.subTest(field=field):
                self.reject(self.lock, roles)
        roles = copy.deepcopy(self.roles)
        roles["unexpected"] = False
        self.reject(self.lock, roles)
        lock = copy.deepcopy(self.lock)
        lock["borrowed_buffer_capacity"] += 1
        self.reject(lock, self.roles)
        lock = copy.deepcopy(self.lock)
        lock["unexpected"] = False
        self.reject(lock, self.roles)

    def test_phase_removal_preserves_every_other_registration_item(self):
        lock, roles = API.project_phase_registration(ROOT, self.lock, self.roles)
        expected_lock, expected_roles = copy.deepcopy(self.lock), copy.deepcopy(self.roles)
        self.assertEqual(expected_lock["modules"].pop(), API.PHASE_MODULE)
        self.assertEqual(expected_roles["modules"].pop(), API.PHASE_ROLE)
        self.assertEqual(expected_lock["entry_profiles"].pop(API.PHASE_MODULE), API.PHASE_PROFILE)
        self.assertEqual(API.encoded(lock), API.encoded(expected_lock))
        self.assertEqual(API.encoded(roles), API.encoded(expected_roles))

    def test_original_memory_implementation_and_controls_have_complete_inverses(self):
        raw = SOURCE.read_text()
        begin = "\n# BEGIN EXACT PHASE REGISTRATION LAYER\n"
        end = "# END EXACT PHASE REGISTRATION LAYER\n\n"
        self.assertEqual(raw.count(begin), 1)
        self.assertEqual(raw.count(end), 1)
        start, stop = raw.index(begin), raw.index(end) + len(end)
        block = raw[start:stop]
        self.assertEqual(hashlib.sha256(block.encode()).hexdigest(), LAYER_SHA256)
        restored = raw[:start] + raw[stop:]
        self.assertEqual(restored.count(CALL), 1)
        restored = restored.replace(CALL, "", 1).encode()
        self.assertEqual(pin(restored), ORIGINAL_SOURCES["hia/memory_projection_digest_composition.py"])
        path = "hia/tests/test_memory_projection_digest_composition.py"
        raw = (ROOT / path).read_text()
        self.assertEqual(raw.count(SETUP), 1)
        self.assertEqual(pin(raw.replace(SETUP, "", 1).encode()), ORIGINAL_SOURCES[path])
        path = "hia/tests/test_memory_projection_digest_source.py"
        raw = (ROOT / path).read_text()
        for line in ADDED_INPUT_LINES:
            self.assertEqual(raw.count(line), 1)
            raw = raw.replace(line, "", 1)
        self.assertEqual(pin(raw.encode()), ORIGINAL_SOURCES[path])

    def test_current_input_declarations_are_explicit_and_complete(self):
        contract = json.loads((ROOT / "hia/memory_projection_digest.buffer_contract.json").read_bytes())
        rows = contract["qualification_inputs"]
        names = [row["path"] for row in rows]
        self.assertEqual(len(names), len(set(names)))
        self.assertEqual(names.count("hia/neuron_phase_belief.hepta"), 1)
        self.assertEqual(names.count("hia/tests/test_neuron_phase_belief_registration.py"), 1)
        for name in ("hia/neuron_phase_belief.hepta", "hia/tests/test_neuron_phase_belief_registration.py"):
            row, = [item for item in rows if item["path"] == name]
            API.exact(row, (ROOT / name).read_bytes())

    def test_retained_source_registration_transfers_no_production_qualification(self):
        role = self.roles["modules"][-1]
        self.assertEqual(role, API.PHASE_ROLE)
        self.assertEqual(role["role"], "retained_oracle_only")
        self.assertEqual(role["production_link_sites"], [])
        self.assertEqual(role["consumer_packages"], [])
        self.assertNotIn("raw_abi_gate", role)
        self.assertIs(role["historical_qualification_transferred"], False)
        self.assertIs(role["performance_qualified"], False)
        self.assertIs(role["production_owner_linked"], False)
        self.assertIs(role["static_native_qualification_required"], True)


    def test_native_admission_changes_have_complete_original_inverses(self):
        path = ROOT / "hia/tests/test_network_host_abi.py"
        raw = path.read_text()
        self.assertEqual(raw.count(NATIVE_PROFILE_BLOCK), 1)
        self.assertEqual(raw.count(NATIVE_PROFILE_NEW), 1)
        restored = raw.replace(NATIVE_PROFILE_BLOCK, "", 1).replace(
            NATIVE_PROFILE_NEW, NATIVE_PROFILE_OLD, 1).encode()
        self.assertEqual(pin(restored), (
            30729, "f329c092770692a47595dcf4cc9d961d7a04d89884d661f1e6aad33bf0888c8c"))
        path = ROOT / "hia/tests/test_memory_projection_digest_abi.py"
        raw = path.read_text()
        for line in ADDED_INPUT_LINES:
            self.assertEqual(raw.count(line), 1)
            raw = raw.replace(line, "", 1)
        self.assertEqual(pin(raw.encode()), (
            14171, "053cff2b5357a7551cda7f41b862bc0b396649b76648c36d6b27a11d37058a4b"))
        inventories = []
        for name in ("test_memory_projection_digest_source.py",
                     "test_memory_projection_digest_abi.py"):
            tree = ast.parse((ROOT / "hia/tests" / name).read_bytes())
            rows = [node.value for node in tree.body if isinstance(node, ast.Assign)
                    and any(isinstance(target, ast.Name) and target.id == "CURRENT_INPUTS"
                            for target in node.targets)]
            self.assertEqual(len(rows), 1)
            inventories.append(ast.literal_eval(rows[0]))
        self.assertEqual(inventories[0], inventories[1])
        actual = json.loads((ROOT / "hia/memory_projection_digest.buffer_contract.json").read_bytes())
        self.assertEqual(set(inventories[0]),
                         {item["path"] for item in actual["qualification_inputs"]})
        self.assertEqual(len(inventories[0]), len(actual["qualification_inputs"]))

    def test_actual_native_reader_rejects_unregistered_profiles_before_artifacts(self):
        # These intentionally incomplete fixtures can only prove early rejection.
        # The original ABI gate separately admits all real artifacts and executes them.
        saved_path = sys.path[:]
        try:
            sys.path.insert(0, str(ROOT / "hia/tests"))
            spec = importlib.util.spec_from_file_location(
                "phase_native_admission_rejections", ROOT / "hia/tests/test_network_host_abi.py")
            module = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(module)
        finally:
            sys.path[:] = saved_path
        variants = []
        for key in ("neuron_phase_belief", "token_budget", "prefix_admission"):
            lock = copy.deepcopy(self.lock)
            del lock["entry_profiles"][key]
            variants.append(("missing-" + key, lock))
            for value in (None, False, 0, "unknown-profile", "u64-pair-to-u32-v1"):
                lock = copy.deepcopy(self.lock)
                lock["entry_profiles"][key] = value
                variants.append(("invalid-" + key + "-" + repr(value), lock))
        lock = copy.deepcopy(self.lock)
        lock["entry_profiles"]["unregistered_module"] = "borrowed-buffers-u32-v1"
        variants.append(("additional-profile", lock))
        lock = copy.deepcopy(self.lock)
        lock["modules"].remove("neuron_phase_belief")
        variants.append(("phase-profile-without-module", lock))
        with tempfile.TemporaryDirectory(prefix="phase-profile-rejection-") as directory:
            root = Path(directory)
            source_root, library_root = root / "hia", root / "library"
            source_root.mkdir()
            library_root.mkdir()
            source = source_root / "network_host.hepta"
            source.write_bytes(b"intentional negative fixture; never executed\n")
            library = library_root / "network_host.so"
            library.write_bytes(b"intentional non-ELF; never loaded\n")
            for name, lock in variants:
                with self.subTest(case=name):
                    _revision, compiler_sha = module.compiler_identity(lock)
                    build = {
                        "schema": "codex.hia.native-build.v1", "status": "built",
                        "build_mode": "native-selfhost", "compiler_fixed_point": True,
                        "compiler_sha256": compiler_sha, "toolchain": lock,
                        "modules": {item: {} for item in lock["modules"]},
                    }
                    (source_root / "toolchain.json").write_bytes(API.encoded(lock))
                    (library_root / "build.json").write_bytes(API.encoded(build))
                    before = {p.relative_to(root).as_posix(): p.read_bytes()
                              for p in root.rglob("*") if p.is_file()}
                    report = {"inputs": {}}
                    with self.assertRaisesRegex(
                            RuntimeError, "^current-locked lock/compiler/module contract is invalid$"):
                        module.native_inputs(library, source, "current-locked", report)
                    self.assertEqual(set(report["inputs"]), {
                        str(library_root / "build.json"), str(source),
                        str(ROOT / "hia/tests/test_network_host_abi.py")})
                    self.assertEqual(before, {p.relative_to(root).as_posix(): p.read_bytes()
                                              for p in root.rglob("*") if p.is_file()})


if __name__ == "__main__":
    unittest.main()
