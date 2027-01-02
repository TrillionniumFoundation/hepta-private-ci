#!/usr/bin/env python3
"""Exact Gaussian source/route/object controls; no native code is executed."""

import ast
import copy
import hashlib
import importlib.util
import json
from pathlib import Path
import struct
import sys
import tempfile
import tomllib
import unittest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "hia"))
sys.path.insert(0, str(ROOT / "hia/tests"))
import consumer_manifest as CONSUMERS
import platform_manifest as PLATFORM
import validate as VALIDATE


def load(name, relative):
    spec = importlib.util.spec_from_file_location(name, ROOT / relative)
    assert spec is not None and spec.loader is not None
    api = importlib.util.module_from_spec(spec)
    sys.modules[name] = api
    spec.loader.exec_module(api)
    return api


API = load(
    "gaussian_composition_controls", "hia/memory_projection_digest_composition.py"
)
PHASE = load(
    "gaussian_original_phase_controls",
    "hia/tests/test_neuron_phase_belief_registration.py",
)
NATIVE = load("gaussian_original_native_reader", "hia/tests/test_network_host_abi.py")
OWNED = load("gaussian_original_owned_backend", "hia/owned_allocator_backend.py")
EXPECTED_FILES = json.loads(
    '[{"path": "hia/consumer_manifest.py", "before": {"bytes": 12708, "sha256": "eea04aefa9c4fef21e2617fd5e810c3caec8e0d9989b1821491cc96162898b45", "git_blob": "db4ac91bcc8713740564cf47432277c709468448"}, "after": {"bytes": 21312, "sha256": "8ffe1569c33ec71fc415c3bca0bc1e15790e0651d90654c7b40c1d3c2d22e3bf", "git_blob": "b38acc45bef60007ece6c369edbe6e51658ad702"}}, {"path": "hia/joint_module_roles.json", "before": {"bytes": 313833, "sha256": "2be37edd2723332d2d2719a0384488696e437c8117e09085b997ede4e4e1746e", "git_blob": "b68ce703da647dad0f4a0004beed645dc39927f5"}, "after": {"bytes": 317481, "sha256": "acf355dd3fc644dd2224410b36b97a6060ebeea1eeb253d8eb0c0ac8693b5613", "git_blob": "368f285a04a9bda689fd5a7fce8613c4a1462c65"}}, {"path": "hia/memory_projection_digest_composition.py", "before": {"bytes": 30084, "sha256": "8e94e0f28aa260146292e399f70b45b4931e54cd4e21af2e2feeb97376bcba54", "git_blob": "ce8ed733a3c147f5d1d3a55039ff8e6bce001bbe"}, "after": {"bytes": 407341, "sha256": "b83c17cbd937634bd4bc534c5286a38619dbab8c93d601f8c9d60129cede4bcc", "git_blob": "069fb0c78684c447d8dc69049b3685f352db798b"}}, {"path": "hia/platform_manifest.py", "before": {"bytes": 2158, "sha256": "4299dbd320e8a9660d3e11db94c1a9f89a73a271eb09439a92ea39901c962548", "git_blob": "0a194b7793a1d412c90c69d62516c4959a700124"}, "after": {"bytes": 2661, "sha256": "52446bcbaa5f8e55b959eb70e5e8b1c8d01f1de806e58fd83a0a30f253ed236e", "git_blob": "35100ad3bc1ed4baf5473a3ac4498f838a7dc893"}}, {"path": "hia/tests/test_memory_projection_digest_composition.py", "before": {"bytes": 7449, "sha256": "d4a35dc23e3b697546e35e195b4127a3afa626f2fdcf7d1463c569b3180e32ce", "git_blob": "f8fb90a7a61d4475496991492598c13b8310b79a"}, "after": {"bytes": 7565, "sha256": "6714879d973ff821915800dfd6d0837730ef78f3fd35de02fe06b451fae09898", "git_blob": "8ad1fc2f5a5ddc7e294c83a6df3c7bdf6bbd96e0"}}, {"path": "hia/tests/test_network_host_abi.py", "before": {"bytes": 30924, "sha256": "780acce5444816413a3cb1350d32f73661050d51a9c316d43a91b1fcd3e5b86f", "git_blob": "ec6dd387b14db878c0c464c9d81d83731cd39285"}, "after": {"bytes": 40864, "sha256": "4e61f324b39ca2f0a5ddc41d5e0fffa3b7a6880d64e71a3b325333656bdc2910", "git_blob": "5c76f8988cfbbc37fc448631393b0f6200e7894a"}}, {"path": "hia/tests/test_neuron_phase_belief_registration.py", "before": {"bytes": 64208, "sha256": "ba567437bc5f224ff7dc73704cee4a033dac7ae89ca03026ba00a5d848723c06", "git_blob": "b2aa915cc9c89af5cc8ec9e0bf9d50cf4cc5da87"}, "after": {"bytes": 184007, "sha256": "1abc9ea451b526a9f29b346da81a0413a9336e0df0e0c52e3a886cd4b2db659d", "git_blob": "51fab791ecac8e84f977996af3e6f04b977efcee"}}, {"path": "hia/validate.py", "before": {"bytes": 162176, "sha256": "5e9727fc3f56d8b33a02c3613b37b2426c8bb28301edf10d5bc209d9618707dc", "git_blob": "6325b9738b5b5f2010ed6244207e3c18a21a53cd"}, "after": {"bytes": 162572, "sha256": "ecd3b454dcf871ab3dd75fc492475584bf96df40163dade7125bb8df51871050", "git_blob": "b4b4b211826e8ac7e86d63b4c5470d90265f7b48"}}]'
)
LAYER_SHA256 = "ee1e2762aadbe30df7dbf8f1efec64a5fa74335aa53811e4a6997dbbba8307bf"
CURRENT_GAUSSIAN_FAILURE_SOURCE_PATHS = (
    "codex-rs/hepta-infer-worker-host/src/gaussian_pairwise_cell_failure_tests.rs",
    "codex-rs/hepta-neuron/src/cell_gaussian_failure_codec.rs",
    "codex-rs/hepta-neuron/src/cell_gaussian_failure_tests.rs",
    "codex-rs/hepta-neuron/src/cell_gaussian_failure_types.rs",
    "codex-rs/hepta-neuron/src/cell_journal_gaussian_failure.rs",
    "codex-rs/hepta-neuron/src/cell_owner_gaussian_failure.rs",
)
ERRORS = (AssertionError, KeyError, TypeError, ValueError, RuntimeError, OSError)
MODULE = "gaussian_pairwise_frame"


def copy_paths(root, paths):
    for relative in paths:
        target = root / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes((ROOT / relative).read_bytes())


def set_feature(path, name, value):
    """Modify one complete actual feature declaration in a disposable fixture."""
    import re

    text = path.read_text()
    section = re.search(r"(?ms)^\[features\]\n(.*?)(?=^\[|\Z)", text)
    assert section is not None
    body = section.group(1)
    pattern = re.compile(r"(?m)^" + re.escape(name) + r"\s*=\s*\[[^\]]*\]")
    replacement = name + " = " + json.dumps(value)
    changed, count = pattern.subn(replacement, body)
    assert count == 1
    path.write_text(text[: section.start(1)] + changed + text[section.end(1) :])
    assert tomllib.loads(path.read_text())["features"][name] == value


def named_object():
    """A complete minimal ET_REL fixture for the real parser, never executed."""
    symbol = "codex_hia_" + MODULE
    text = b"\x90" * 4 + b"\xe8" + bytes(4) + b"\xe8" + bytes(4) + b"\xc3"
    strings = b"\0" + symbol.encode() + b"\0calloc\0free\0"
    string_offsets = [
        strings.index(name) for name in (symbol.encode(), b"calloc", b"free")
    ]
    names = b"\0.text\0.rela.text\0.symtab\0.strtab\0.shstrtab\0.note.GNU-stack\0"
    image = bytearray(64)
    sections = [(0,) * 10]

    def append(data, alignment=1):
        image.extend(bytes((-len(image)) % alignment))
        offset = len(image)
        image.extend(data)
        return offset

    text_offset = append(text, 16)
    relocations = struct.pack("<QQq", 5, (3 << 32) | 4, -4) + struct.pack(
        "<QQq", 10, (4 << 32) | 4, -4
    )
    rela_offset = append(relocations, 8)
    symbols = (
        bytes(24)
        + struct.pack("<IBBHQQ", 0, 3, 0, 1, 0, 0)
        + struct.pack("<IBBHQQ", string_offsets[0], 18, 0, 1, 0, len(text))
        + struct.pack("<IBBHQQ", string_offsets[1], 18, 0, 0, 0, 0)
        + struct.pack("<IBBHQQ", string_offsets[2], 18, 0, 0, 0, 0)
    )
    sym_offset = append(symbols, 8)
    str_offset = append(strings)
    names_offset = append(names)
    stack_offset = len(image)
    sections.extend(
        [
            (names.index(b".text"), 1, 6, 0, text_offset, len(text), 0, 0, 16, 0),
            (
                names.index(b".rela.text"),
                4,
                0,
                0,
                rela_offset,
                len(relocations),
                3,
                1,
                8,
                24,
            ),
            (names.index(b".symtab"), 2, 0, 0, sym_offset, len(symbols), 4, 2, 8, 24),
            (names.index(b".strtab"), 3, 0, 0, str_offset, len(strings), 0, 0, 1, 0),
            (names.index(b".shstrtab"), 3, 0, 0, names_offset, len(names), 0, 0, 1, 0),
            (names.index(b".note.GNU-stack"), 1, 0, 0, stack_offset, 0, 0, 0, 1, 0),
        ]
    )
    image.extend(bytes((-len(image)) % 8))
    shoff = len(image)
    for row in sections:
        image.extend(struct.pack("<IIQQQQIIQQ", *row))
    image[:64] = struct.pack(
        "<16sHHIQQQIHHHHHH",
        b"\x7fELF\x02\x01\x01\0" + bytes(8),
        1,
        62,
        1,
        0,
        0,
        shoff,
        0,
        64,
        0,
        0,
        64,
        7,
        5,
    )
    return bytes(image), {
        "relocations": rela_offset,
        "symbols": sym_offset,
        "strings": str_offset,
        "sections": shoff,
    }


class GaussianRegistrationControls(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.lock = json.loads((ROOT / "hia/toolchain.json").read_bytes())
        cls.roles = json.loads((ROOT / "hia/joint_module_roles.json").read_bytes())

    def test_complete_current_source_identities_and_explicit_domain(self):
        self.assertEqual(API.GAUSSIAN_SOURCE_LAYER_SHA256, LAYER_SHA256)
        self.assertEqual(len(API.GAUSSIAN_SOURCE_LAYER["sources"]), 13)
        self.assertEqual(len(API.GAUSSIAN_SOURCE_LAYER["current_source_inputs"]), 66)
        self.assertEqual(
            [
                row["path"]
                for row in API.GAUSSIAN_SOURCE_LAYER["source_composition"][
                    "introduced_source_inputs"
                ][-6:]
            ],
            list(CURRENT_GAUSSIAN_FAILURE_SOURCE_PATHS),
        )
        for row in EXPECTED_FILES:
            API.exact(row["after"], (ROOT / row["path"]).read_bytes())
        self.assertEqual(len(self.lock["modules"]), 193)
        self.assertEqual(self.roles["modules"][-2:], API.GAUSSIAN_ROLES)

    def test_complete_192_to_191_to_189_without_mutation_or_transferred_qualification(
        self,
    ):
        before = copy.deepcopy((self.lock, self.roles))
        lock, roles = API.project_gaussian_registration(ROOT, self.lock, self.roles)
        self.assertEqual((self.lock, self.roles), before)
        self.assertEqual(len(lock["modules"]), 191)
        for path, value in (
            ("hia/toolchain.json", lock),
            ("hia/joint_module_roles.json", roles),
        ):
            API.exact(
                API.GAUSSIAN_SOURCE_LAYER["previous_registration_inputs"][path],
                API.encoded(value),
            )
        final_lock, final_roles, composed = API.Composition(ROOT).project_registrations(
            self.lock, self.roles
        )
        self.assertIs(composed, True)
        self.assertEqual(len(final_lock["modules"]), 189)
        self.assertEqual(len(final_roles["modules"]), 189)
        self.assertFalse(API.GAUSSIAN_ROLE["whole_product_qualified"])
        self.assertFalse(API.GAUSSIAN_ROLE["allocator_failure_recovery_qualified"])

    def test_prior_191_view_is_idempotent_and_orphan_profile_rejects(self):
        lock, roles = API.project_gaussian_registration(ROOT, self.lock, self.roles)
        self.assertEqual(
            API.project_gaussian_registration(ROOT, lock, roles), (lock, roles)
        )
        for kind in ("profile", "allocator"):
            changed = copy.deepcopy(lock)
            if kind == "profile":
                changed["entry_profiles"][MODULE] = API.GAUSSIAN_PROFILE
            else:
                changed["gaussian_pairwise_allocator_profile"] = API.GAUSSIAN_ALLOCATOR
            with self.assertRaises(ERRORS):
                API.project_gaussian_registration(ROOT, changed, roles)

    def test_all_role_metadata_and_authority_types_are_exact(self):
        for role_index in (-2, -1):
            original = self.roles["modules"][role_index]
            variants = []
            for key in original:
                value = copy.deepcopy(original)
                del value[key]
                variants.append(value)
            for key, expected in original.items():
                if type(expected) is bool:
                    for changed in (0, 0.0, 1, 1.0, None, str(expected), not expected):
                        value = copy.deepcopy(original)
                        value[key] = changed
                        variants.append(value)
            for key, value in (
                ("unexpected", False),
                ("allocator_profile", "unknown"),
                ("consumer_packages", []),
                ("production_link_sites", []),
                ("source_sha256", "0" * 64),
                ("production_source_revision", "0" * 40),
            ):
                variant = copy.deepcopy(original)
                variant[key] = value
                variants.append(variant)
            for variant in variants:
                roles = copy.deepcopy(self.roles)
                roles["modules"][role_index] = variant
                with self.subTest(role=variant):
                    with self.assertRaises(ERRORS):
                        API.project_gaussian_registration(ROOT, self.lock, roles)

    def test_complete_inventory_order_profiles_and_other_metadata_reject_changes(self):
        variants = []
        for mode in (
            "missing",
            "duplicate",
            "reorder",
            "unknown",
            "wrong-profile",
            "memory-profile",
            "root-field",
            "other-role",
            "other-module",
            "other-profile",
        ):
            lock, roles = copy.deepcopy((self.lock, self.roles))
            if mode == "missing":
                lock["modules"].pop()
            elif mode == "duplicate":
                lock["modules"].append(MODULE)
            elif mode == "reorder":
                lock["modules"][-2:] = lock["modules"][-2:][::-1]
                roles["modules"][-2:] = roles["modules"][-2:][::-1]
            elif mode == "unknown":
                lock["modules"][-1] = "unknown"
            elif mode == "wrong-profile":
                lock["entry_profiles"][MODULE] = "u64-pair-to-u64-v1"
            elif mode == "memory-profile":
                lock["memory_profiles"][MODULE] = {}
            elif mode == "root-field":
                roles["unexpected"] = False
            elif mode == "other-role":
                roles["modules"][0]["source_sha256"] = "0" * 64
            elif mode == "other-module":
                lock["modules"][0] += "_changed"
                roles["modules"][0]["module"] = lock["modules"][0]
            else:
                lock["borrowed_buffer_capacity"] += 1
            variants.append((lock, roles))
        for lock, roles in variants:
            with self.assertRaises(ERRORS):
                API.project_gaussian_registration(ROOT, lock, roles)

    def test_whole_layer_metadata_rejects_missing_extra_changed_and_untyped_authority(
        self,
    ):
        original = API.GAUSSIAN_SOURCE_LAYER
        for key in original:
            changed = copy.deepcopy(original)
            del changed[key]
            with self.assertRaises(ERRORS):
                API.validated_gaussian_source_layer(changed)
        for key in (
            "historical_qualification_transferred",
            "native_qualification_transferred",
            "performance_qualification_transferred",
        ):
            for value in (0, 0.0, None, True):
                changed = copy.deepcopy(original)
                changed[key] = value
                with self.assertRaises(ERRORS):
                    API.validated_gaussian_source_layer(changed)
        for mode in ("extra", "reverse", "duplicate", "bool-occurrence"):
            changed = copy.deepcopy(original)
            if mode == "extra":
                changed["unexpected"] = False
            elif mode == "reverse":
                changed["sources"].reverse()
            elif mode == "duplicate":
                changed["sources"].append(copy.deepcopy(changed["sources"][0]))
            else:
                changed["sources"][0]["operations"][0]["occurrences"] = True
            with self.assertRaises(ERRORS):
                API.validated_gaussian_source_layer(changed)

    def test_every_complete_current_source_is_read_and_changed_or_missing_bytes_reject(
        self,
    ):
        rows = API.GAUSSIAN_SOURCE_LAYER["current_source_inputs"]
        with tempfile.TemporaryDirectory(prefix="gaussian-source-domain-") as directory:
            root = Path(directory)
            copy_paths(root, [row["path"] for row in rows])
            API.project_gaussian_registration(root, self.lock, self.roles)
            for row in rows:
                target = root / row["path"]
                raw = target.read_bytes()
                for changed in (raw + b"\0", raw[:-1], bytes([raw[0] ^ 1]) + raw[1:]):
                    with self.subTest(path=row["path"], size=len(changed)):
                        target.write_bytes(changed)
                        with self.assertRaises(ERRORS):
                            API.project_gaussian_registration(
                                root, self.lock, self.roles
                            )
                target.unlink()
                with self.assertRaises(ERRORS):
                    API.project_gaussian_registration(root, self.lock, self.roles)
                target.write_bytes(raw)

    def test_thirteen_full_source_inverses_preserve_the_exact_predecessors(self):
        current_inputs = {
            row["path"]: row
            for row in API.GAUSSIAN_SOURCE_LAYER["current_source_inputs"]
        }
        for row in API.GAUSSIAN_SOURCE_LAYER["sources"]:
            raw = (ROOT / row["path"]).read_bytes()
            API.exact(current_inputs[row["path"]], raw)
            old = API.project_gaussian_source(row["path"], raw)
            API.exact(row["previous_identity"], old)
            self.assertNotEqual(raw, old)
            for changed in (
                raw + b"\n",
                raw[:-1],
                bytes([raw[0] ^ 1]) + raw[1:],
                bytearray(raw),
                raw.decode(),
            ):
                with self.assertRaises(ERRORS):
                    API.project_gaussian_source(row["path"], changed)
            with self.assertRaises(ERRORS):
                API.project_gaussian_source(row["path"], old)
        untouched = b"unknown exact source"
        self.assertIs(API.project_gaussian_source("unregistered", untouched), untouched)
        with self.assertRaises(ERRORS):
            API.project_gaussian_source(Path("unregistered"), untouched)

    def test_reviewed_current_sources_restore_registered_bytes_and_reject_older_admission(
        self,
    ):
        layer = API.GAUSSIAN_SOURCE_LAYER
        self.assertEqual(
            hashlib.sha256(
                json.dumps(
                    layer["sources"],
                    sort_keys=True,
                    ensure_ascii=False,
                    allow_nan=False,
                ).encode()
            ).hexdigest(),
            "874c58b141cbdb749755910ef1a1ad7252c51cc2cbd8d73c84a4d38a5066bf44",
        )
        registered = {
            row["path"]: row
            for row in layer["source_composition"]["registered_source_inputs"]
        }
        self.assertEqual(len(registered), 27)
        introduced = {
            row["path"]: row
            for row in layer["source_composition"]["introduced_source_inputs"]
        }
        self.assertEqual(len(introduced), 39)
        self.assertFalse(set(registered).intersection(introduced))
        for row in introduced.values():
            raw = (ROOT / row["path"]).read_bytes()
            API.exact(row, raw)
            self.assertIs(API.project_gaussian_current_source(row["path"], raw), raw)
        registered.update(introduced)
        self.assertEqual(
            set(registered), {row["path"] for row in layer["current_source_inputs"]}
        )
        gaussian_paths = set(registered)
        additional = {
            row["path"]: row
            for row in layer["source_composition"][
                "additional_registered_source_inputs"
            ]
        }
        self.assertFalse(gaussian_paths.intersection(additional))
        registered.update(additional)
        for row in layer["source_composition"]["additional_current_source_inputs"]:
            raw = (ROOT / row["path"]).read_bytes()
            API.exact(row, raw)
            API.exact(
                registered[row["path"]],
                API.project_gaussian_current_source(row["path"], raw),
            )
        with tempfile.TemporaryDirectory(
            prefix="gaussian-current-inputs-"
        ) as directory:
            root = Path(directory)
            copy_paths(root, registered)
            API.project_gaussian_registration(root, self.lock, self.roles)
            for row in layer["source_composition"]["sources"]:
                target = root / row["path"]
                raw = target.read_bytes()
                old = API.project_gaussian_current_source(row["path"], raw)
                API.exact(row["registered_identity"], old)
                API.exact(registered[row["path"]], old)
                self.assertNotEqual(raw, old)
                replay = old.decode()
                for operation in reversed(row["operations"]):
                    self.assertEqual(replay.count(operation["previous_text"]), 1)
                    replay = replay.replace(
                        operation["previous_text"], operation["current_text"], 1
                    )
                self.assertEqual(replay.encode(), raw)
                for changed in (
                    old,
                    raw + b"\n",
                    raw[:-1],
                    bytearray(raw),
                    raw.decode(),
                ):
                    with self.assertRaises(ERRORS):
                        API.project_gaussian_current_source(row["path"], changed)
                target.write_bytes(old)
                if row["path"] in gaussian_paths:
                    with self.assertRaises(ERRORS):
                        API.project_gaussian_registration(root, self.lock, self.roles)
                else:
                    with self.assertRaises(ERRORS):
                        API.project_gaussian_source(row["path"], target.read_bytes())
                target.write_bytes(raw)

    def test_all_original_control_and_reader_bytes_have_exact_inverses(self):
        cases = (
            (
                "hia/memory_projection_digest_composition.py",
                PHASE.inverse_gaussian_helper,
                PHASE.GAUSSIAN_HELPER_BEFORE,
            ),
            (
                "hia/tests/test_network_host_abi.py",
                PHASE.inverse_gaussian_native_reader,
                PHASE.GAUSSIAN_NATIVE_BEFORE,
            ),
            (
                "hia/tests/test_memory_projection_digest_composition.py",
                PHASE.inverse_gaussian_composition_control,
                PHASE.GAUSSIAN_COMPOSITION_CONTROL_BEFORE,
            ),
            (
                "hia/tests/test_neuron_phase_belief_registration.py",
                PHASE.inverse_gaussian_controls,
                PHASE.GAUSSIAN_REGISTRATION_CONTROL_BEFORE,
            ),
        )
        for path, inverse, expected in cases:
            raw = (ROOT / path).read_text()
            restored = inverse(raw)
            self.assertEqual(PHASE.pin(restored.encode()), expected)
            for changed in (raw + "\n", raw[:-1], "# changed\n" + raw):
                with self.assertRaises(ERRORS):
                    inverse(changed)
            if path.endswith("test_neuron_phase_belief_registration.py"):
                self.assertEqual(
                    sum(
                        isinstance(node, ast.FunctionDef)
                        and node.name.startswith("test_")
                        for node in ast.walk(ast.parse(restored))
                    ),
                    30,
                )
            if path.endswith("test_memory_projection_digest_composition.py"):
                self.assertEqual(
                    sum(
                        isinstance(node, ast.FunctionDef)
                        and node.name.startswith("test_")
                        for node in ast.walk(ast.parse(restored))
                    ),
                    8,
                )

    def test_original_pure_fd_and_explicit_owned_link_classifier(self):
        code = (
            'link_native("a"); link_native_fd("fd_transfer"); '
            'gaussian_owned::link_owned_native("gaussian_pairwise_frame");'
        )
        self.assertEqual(
            PLATFORM.native_links(code, ["fd_transfer"]), ["a", "fd_transfer", MODULE]
        )
        self.assertEqual(PLATFORM.native_links('link_native("a");', []), ["a"])
        for code in (
            'link_native("gaussian_pairwise_frame");',
            'link_native_fd("gaussian_pairwise_frame");',
            'link_owned_native("gaussian_pairwise_frame");',
            'other::link_owned_native("gaussian_pairwise_frame");',
            'foreign::gaussian_owned::link_owned_native("gaussian_pairwise_frame");',
            'crate::gaussian_owned::link_owned_native("gaussian_pairwise_frame");',
            'foreign::inner::gaussian_owned::link_owned_native("gaussian_pairwise_frame");',
            '::gaussian_owned::link_owned_native("gaussian_pairwise_frame");',
            'r#foreign::gaussian_owned::link_owned_native("gaussian_pairwise_frame");',
            'foreign :: gaussian_owned::link_owned_native("gaussian_pairwise_frame");',
            'Δ::gaussian_owned::link_owned_native("gaussian_pairwise_frame");',
            'gaussian_owned::link_owned_native("other");',
            'link_native("fd_transfer");',
            'link_native_fd("pure");',
        ):
            with self.subTest(code=code):
                with self.assertRaises(ValueError):
                    PLATFORM.native_links(code, ["fd_transfer"])
        with self.assertRaises(ValueError):
            PLATFORM.native_links(
                'gaussian_owned::link_owned_native("gaussian_pairwise_frame");',
                [MODULE],
            )

    def route(self, root, consumer=None, row=None):
        workspace = tomllib.loads((root / "codex-rs/Cargo.toml").read_text())
        return CONSUMERS.gaussian_owned_route(
            root,
            workspace,
            CONSUMERS.GAUSSIAN_CONSUMER if consumer is None else consumer,
            {"package": "codex-utils-hia-native", "path": "codex-rs/utils/hia-native"},
            API.GAUSSIAN_ROLE if row is None else row,
        )

    def test_actual_independent_optional_route_and_both_complete_commands(self):
        self.route(ROOT)
        manifest = VALIDATE.manifest(ROOT)
        self.assertEqual(manifest["module_count"], 193)
        self.assertEqual(manifest["platform_count"], 2)
        (owner,) = [
            row for row in manifest["owners"] if row["package"] == "codex-hepta-neuron"
        ]
        self.assertEqual(
            owner["additional_native_features"],
            ["gaussian-pairwise-forecast-native", "gaussian-pairwise-native"],
        )
        for module in API.GAUSSIAN_MODULES:
            self.assertIn(module, owner["modules"])
            self.assertNotIn(module, manifest["domain_abi_modules"])
        for command in (
            VALIDATE.qualification.full_inventory_command(
                owner["package"], True, "release"
            ),
            VALIDATE.owner_command(owner["package"], True, "release"),
        ):
            original = command[:]
            selected = CONSUMERS.selected_native_command(owner, True, command)
            self.assertEqual(command, original)
            index = selected.index("--features") + 1
            self.assertEqual(
                selected[index],
                "codex-hepta-neuron/hia-native,codex-hepta-neuron/gaussian-pairwise-forecast-native,codex-hepta-neuron/gaussian-pairwise-native",
            )
            selected[index] = command[index]
            self.assertEqual(selected, command)
            self.assertIs(
                CONSUMERS.selected_native_command(owner, False, command), command
            )

    def test_route_rejects_changed_declared_consumer_and_owned_profile(self):
        original = CONSUMERS.GAUSSIAN_CONSUMER
        for key in original:
            changed = copy.deepcopy(original)
            del changed[key]
            with self.assertRaises(ERRORS):
                self.route(ROOT, consumer=changed)
        for key, value in (
            ("feature", "hia-native"),
            ("link_feature", "other"),
            ("route_kind", CONSUMERS.OPTIONAL_BRIDGE_ROUTE),
            ("via", []),
        ):
            changed = copy.deepcopy(original)
            changed[key] = value
            with self.assertRaises(ERRORS):
                self.route(ROOT, consumer=changed)
        for key, value in (
            ("allocator_profile", "unknown"),
            ("production_link_sites", []),
            ("entry_profile", "u64-pair-to-u64-v1"),
            ("role", "retained_oracle_only"),
        ):
            changed = copy.deepcopy(API.GAUSSIAN_ROLE)
            changed[key] = value
            with self.assertRaises(ERRORS):
                self.route(ROOT, row=changed)

    def test_actual_feature_closure_and_exact_cfg_include_call_reject_changes(self):
        paths = [
            "codex-rs/Cargo.toml",
            "codex-rs/hepta-neuron/Cargo.toml",
            "codex-rs/utils/hia-native/Cargo.toml",
            "codex-rs/utils/hia-native/build.rs",
            "hia/cargo_owned_build.rs",
            "hia/toolchain.json",
        ]
        for mode in (
            "missing-dependency",
            "extra-feature",
            "default-enabled",
            "ordinary-enabled",
            "wrong-bridge-feature",
            "wrong-cfg",
            "wrong-include",
            "wrong-call",
            "duplicate-call",
            "bridge-default-enabled",
            "bridge-ordinary-enabled",
            "conditional-helper",
            "duplicate-helper",
            "missing-call",
            "unguarded-call",
            "inverted-guard",
            "extra-env-read",
        ):
            with (
                self.subTest(mode=mode),
                tempfile.TemporaryDirectory(prefix="gaussian-opt-in-") as directory,
            ):
                root = Path(directory)
                copy_paths(root, paths)
                self.route(root)
                neuron = root / paths[1]
                bridge = root / paths[2]
                build = root / paths[3]
                if mode == "missing-dependency":
                    set_feature(
                        neuron,
                        "gaussian-pairwise-native",
                        ["codex-utils-hia-native/gaussian-pairwise-frame"],
                    )
                elif mode == "extra-feature":
                    set_feature(
                        neuron,
                        "gaussian-pairwise-native",
                        [
                            "dep:codex-utils-hia-native",
                            "codex-utils-hia-native/gaussian-pairwise-frame",
                            "unexpected",
                        ],
                    )
                elif mode == "default-enabled":
                    set_feature(neuron, "default", ["gaussian-pairwise-native"])
                elif mode == "ordinary-enabled":
                    values = tomllib.loads(neuron.read_text())["features"]["hia-native"]
                    set_feature(
                        neuron, "hia-native", values + ["gaussian-pairwise-native"]
                    )
                elif mode == "wrong-bridge-feature":
                    set_feature(bridge, "gaussian-pairwise-frame", [])
                elif mode == "bridge-default-enabled":
                    set_feature(bridge, "default", ["gaussian-pairwise-frame"])
                elif mode == "bridge-ordinary-enabled":
                    set_feature(bridge, "hia-native", ["gaussian-pairwise-frame"])
                else:
                    original = build.read_text()
                    text = original
                    guarded_call = (
                        '    if std::env::var_os("CARGO_FEATURE_GAUSSIAN_PAIRWISE_FRAME").is_some() {\n'
                        '        gaussian_owned::link_owned_native("gaussian_pairwise_frame");\n'
                        "    }\n"
                    )
                    if mode == "wrong-cfg":
                        text = text.replace(
                            "CARGO_FEATURE_GAUSSIAN_PAIRWISE_FRAME",
                            "CARGO_FEATURE_HIA_NATIVE",
                        )
                    elif mode == "wrong-include":
                        text = text.replace(
                            'include!("../../../hia/cargo_owned_build.rs");',
                            'include!("../../../hia/cargo_build.rs");',
                        )
                    elif mode == "wrong-call":
                        text = text.replace(
                            'gaussian_owned::link_owned_native("gaussian_pairwise_frame");',
                            'link_native("gaussian_pairwise_frame");',
                        )
                    elif mode == "conditional-helper":
                        text = text.replace(
                            "mod gaussian_owned {",
                            '#[cfg(feature = "gaussian-pairwise-frame")]\nmod gaussian_owned {',
                        )
                    elif mode == "duplicate-helper":
                        text += '\nmod gaussian_owned { include!("../../../hia/cargo_owned_build.rs"); }\n'
                    elif mode == "missing-call":
                        text = text.replace(guarded_call, "")
                    elif mode == "unguarded-call":
                        text = text.replace(
                            guarded_call,
                            '    gaussian_owned::link_owned_native("gaussian_pairwise_frame");\n',
                        )
                    elif mode == "inverted-guard":
                        text = text.replace(
                            'var_os("CARGO_FEATURE_GAUSSIAN_PAIRWISE_FRAME").is_some()',
                            'var_os("CARGO_FEATURE_GAUSSIAN_PAIRWISE_FRAME").is_none()',
                        )
                    elif mode == "extra-env-read":
                        text += "\n// CARGO_FEATURE_GAUSSIAN_PAIRWISE_FRAME\n"
                    else:
                        text += guarded_call
                    self.assertNotEqual(text, original)
                    build.write_text(text)
                with self.assertRaises(ERRORS):
                    self.route(root)

    def test_selected_command_refuses_unknown_features_and_preserves_old_consumers(
        self,
    ):
        owner = {
            "package": "codex-hepta-neuron",
            "path": "codex-rs/hepta-neuron",
            "modules": [MODULE],
            "additional_native_features": ["gaussian-pairwise-native"],
        }
        command = [
            "cargo",
            "nextest",
            "run",
            "--features",
            "codex-hepta-neuron/hia-native",
            "--locked",
        ]
        old = {"package": "other", "path": "codex-rs/other", "modules": []}
        self.assertIs(CONSUMERS.selected_native_command(old, True, command), command)
        for key, value in (
            ("package", "other"),
            ("path", "codex-rs/other"),
            ("modules", []),
            ("additional_native_features", []),
            ("additional_native_features", ["gaussian-pairwise-native", "unexpected"]),
            ("additional_native_features", ("gaussian-pairwise-native",)),
        ):
            changed = copy.deepcopy(owner)
            changed[key] = value
            with self.assertRaises(ERRORS):
                CONSUMERS.selected_native_command(changed, True, command)
        for changed in (
            ["cargo"],
            command + ["--features", "other"],
            ["cargo", "--features"],
            ["cargo", "--features", "other/hia-native"],
        ):
            with self.assertRaises(ERRORS):
                CONSUMERS.selected_native_command(owner, True, changed)

    def test_owned_helper_reads_all_three_bound_helpers_and_exact_profile(self):
        build = {
            "schema": "codex.hia.native-build.v1",
            "build_mode": "native-selfhost",
            "gaussian_pairwise_allocator_profile": "libc-calloc-free-v1",
        }
        pairs = (
            ("owned_allocator_backend.py", "owned_build_helper_sha256"),
            ("cargo_owned_build.rs", "owned_cargo_helper_sha256"),
            ("cargo_owned_object.rs", "owned_object_helper_sha256"),
        )
        for path, key in pairs:
            build[key] = hashlib.sha256((ROOT / "hia" / path).read_bytes()).hexdigest()
        seen = []

        def bind(path, expected):
            self.assertEqual(hashlib.sha256(path.read_bytes()).hexdigest(), expected)
            seen.append(path.name)

        api = NATIVE.gaussian_owned_inputs(
            ROOT / "hia/network_host.hepta", self.lock, build, bind
        )
        self.assertEqual(api.MODULE, MODULE)
        self.assertEqual(seen, [path for path, _ in pairs])
        for key, value in (
            ("gaussian_pairwise_allocator_profile", "unknown"),
            ("schema", "codex.hia.native-build.v2"),
            ("build_mode", "seed-shared"),
        ):
            changed = copy.deepcopy(build)
            changed[key] = value
            with self.assertRaises(ERRORS):
                NATIVE.gaussian_owned_inputs(
                    ROOT / "hia/network_host.hepta", self.lock, changed, bind
                )
        for _, key in pairs:
            changed = copy.deepcopy(build)
            changed[key] = "0" * 64
            with self.assertRaises(ERRORS):
                NATIVE.gaussian_owned_inputs(
                    ROOT / "hia/network_host.hepta", self.lock, changed, bind
                )

    def test_original_native_reader_rejects_incomplete_gaussian_profiles_before_artifacts(
        self,
    ):
        # Deliberately incomplete files prove only the original early rejection.
        # Real native qualification must bind the complete build independently.
        variants = []
        for key in (MODULE, "neuron_phase_belief", "token_budget", "prefix_admission"):
            lock = copy.deepcopy(self.lock)
            del lock["entry_profiles"][key]
            variants.append(lock)
            for value in (None, False, 0, "unknown"):
                lock = copy.deepcopy(self.lock)
                lock["entry_profiles"][key] = value
                variants.append(lock)
        lock = copy.deepcopy(self.lock)
        lock["entry_profiles"]["unknown"] = "borrowed-buffers-u32-v1"
        variants.append(lock)
        lock = copy.deepcopy(self.lock)
        lock["modules"].remove(MODULE)
        variants.append(lock)
        with tempfile.TemporaryDirectory(
            prefix="gaussian-profile-rejection-"
        ) as directory:
            root = Path(directory)
            source_root, library_root = root / "hia", root / "library"
            source_root.mkdir()
            library_root.mkdir()
            source = source_root / "network_host.hepta"
            source.write_bytes(b"intentional negative source; never compiled\n")
            library = library_root / "network_host.so"
            library.write_bytes(b"intentional non-ELF; never loaded\n")
            for lock in variants:
                _, compiler_sha = NATIVE.compiler_identity(lock)
                build = {
                    "schema": "codex.hia.native-build.v1",
                    "status": "built",
                    "build_mode": "native-selfhost",
                    "compiler_fixed_point": True,
                    "compiler_sha256": compiler_sha,
                    "toolchain": lock,
                    "modules": {name: {} for name in lock["modules"]},
                }
                (source_root / "toolchain.json").write_bytes(API.encoded(lock))
                (library_root / "build.json").write_bytes(API.encoded(build))
                before = {
                    p.relative_to(root).as_posix(): p.read_bytes()
                    for p in root.rglob("*")
                    if p.is_file()
                }
                report = {}
                with self.assertRaisesRegex(
                    RuntimeError,
                    "^current-locked lock/compiler/module contract is invalid$",
                ):
                    NATIVE.native_inputs(library, source, "current-locked", report)
                self.assertEqual(
                    set(report["inputs"]),
                    {
                        str(library_root / "build.json"),
                        str(source),
                        str(ROOT / "hia/tests/test_network_host_abi.py"),
                    },
                )
                self.assertEqual(
                    before,
                    {
                        p.relative_to(root).as_posix(): p.read_bytes()
                        for p in root.rglob("*")
                        if p.is_file()
                    },
                )

    def test_owned_profile_cannot_be_orphaned_or_used_by_a_seed(self):
        self.assertEqual(
            OWNED.admitted_profile(self.lock, seed_only=False), "libc-calloc-free-v1"
        )
        with self.assertRaises(ValueError):
            OWNED.admitted_profile(self.lock, seed_only=True)
        lock = copy.deepcopy(self.lock)
        for module in API.GAUSSIAN_MODULES:
            lock["modules"].remove(module)
        with self.assertRaises(ERRORS):
            NATIVE.gaussian_owned_inputs(
                ROOT / "hia/network_host.hepta", lock, {}, lambda *args: None
            )
        del lock["gaussian_pairwise_allocator_profile"]
        for module in API.GAUSSIAN_MODULES:
            del lock["entry_profiles"][module]
        self.assertIsNone(
            NATIVE.gaussian_owned_inputs(
                ROOT / "hia/network_host.hepta", lock, {}, lambda *args: None
            )
        )
        with self.assertRaises(ERRORS):
            NATIVE.gaussian_owned_inputs(
                ROOT / "hia/network_host.hepta",
                lock,
                {"gaussian_pairwise_allocator_profile": "libc-calloc-free-v1"},
                lambda *args: None,
            )

    def test_real_owned_parser_accepts_complete_seven_sections_and_exact_two_imports(
        self,
    ):
        raw, _ = named_object()
        value = OWNED.inspect_named_object(raw, "codex_hia_" + MODULE)
        self.assertEqual(value["undefined_symbols"], ["calloc", "free"])
        self.assertEqual(
            [row["symbol"] for row in value["relocations"]], ["calloc", "free"]
        )
        self.assertEqual(value["object_sha256"], hashlib.sha256(raw).hexdigest())
        self.assertEqual(value["object_bytes"], len(raw))

    def test_real_owned_parser_rejects_extent_symbols_calls_and_extra_bytes(self):
        raw, offsets = named_object()
        mutations = [raw[:-1], raw + b"\0"]
        for at, format_, values in (
            (offsets["sections"] + 2 * 64 + 24, "<Q", (1,)),
            (offsets["sections"] + 2 * 64 + 8, "<Q", (6,)),
            (offsets["symbols"] + 3 * 24 + 4, "<B", (17,)),
            (offsets["symbols"] + 3 * 24 + 6, "<H", (1,)),
            (offsets["relocations"] + 8, "<Q", ((3 << 32) | 2,)),
            (offsets["relocations"] + 16, "<q", (0,)),
            (offsets["relocations"] + 24, "<Q", (9,)),
            (64 + 4, "<B", (0x90,)),
            (64 + 5, "<B", (1,)),
        ):
            changed = bytearray(raw)
            struct.pack_into(format_, changed, at, *values)
            mutations.append(bytes(changed))
        mutations.append(raw.replace(b"calloc\0", b"malloc\0", 1))
        for changed in mutations:
            with self.assertRaises((ValueError, struct.error)):
                OWNED.inspect_named_object(changed, "codex_hia_" + MODULE)

    def test_complete_owned_receipt_is_distinct_and_checks_full_typed_allocation_domain(
        self,
    ):
        raw, _ = named_object()
        inventory = OWNED.inspect_named_object(raw, "codex_hia_" + MODULE)
        fields = dict.fromkeys(
            (
                "module",
                "target",
                "mode",
                "revision",
                "symbol",
                "object",
                "archive",
                "archive_member",
                "source_sha256",
                "toolchain_lock_sha256",
                "build_driver_sha256",
                "cargo_helper_sha256",
                "object_sha256",
                "text_sha256",
                "archive_sha256",
                "compiler_sha256",
                "build_report_sha256",
            ),
            "fixed",
        )
        fields.update(module=MODULE, symbol="codex_hia_" + MODULE)
        build = {
            key: "0" * 64
            for key in (
                "owned_build_helper_sha256",
                "owned_cargo_helper_sha256",
                "owned_object_helper_sha256",
            )
        }
        module = {
            "allocator_profile": OWNED.PROFILE,
            "allocation_domain": {
                "maximum_live_payload_bytes": 62984,
                "maximum_seed_allocations": 3,
                "maximum_step_allocations": 4,
                "scope": "source bound; allocator bookkeeping and call time measured separately",
            },
            "codex_link_abi": {
                "object": MODULE + ".namespaced.o",
                "object_sha256": inventory["object_sha256"],
                "text_sha256": inventory["text_sha256"],
            },
            "named_owned_inventory": inventory,
            "object_inventory": {
                "external_relocations": inventory["relocations"],
                "text_sha256": inventory["text_sha256"],
            },
        }
        with tempfile.TemporaryDirectory(prefix="gaussian-owned-record-") as directory:
            root = Path(directory)
            (root / module["codex_link_abi"]["object"]).write_bytes(raw)

            def bind(path, expected):
                self.assertEqual(
                    hashlib.sha256(path.read_bytes()).hexdigest(), expected
                )

            expected, path = NATIVE.gaussian_owned_link(
                OWNED, root, MODULE, module, build, fields, bind
            )
            self.assertEqual(path.name, MODULE + ".owned.link")
            self.assertEqual(expected.splitlines()[0], "codex.hia.owned-static-link.v1")
            self.assertEqual(
                [line.split("=", 1)[0] for line in expected.splitlines()[1:]],
                list(fields) + list(OWNED.PROFILE_FIELDS),
            )
            variants = []
            for key in module["allocation_domain"]:
                changed = copy.deepcopy(module)
                del changed["allocation_domain"][key]
                variants.append(changed)
            for value in (62984.0, True, 62983, 62985):
                changed = copy.deepcopy(module)
                changed["allocation_domain"]["maximum_live_payload_bytes"] = value
                variants.append(changed)
            for key, value in (
                ("named_owned_inventory", {}),
                ("allocator_profile", "unknown"),
            ):
                changed = copy.deepcopy(module)
                changed[key] = value
                variants.append(changed)
            changed = copy.deepcopy(module)
            changed["object_inventory"]["external_relocations"] = []
            variants.append(changed)
            for changed in variants:
                with self.assertRaises(ERRORS):
                    NATIVE.gaussian_owned_link(
                        OWNED, root, MODULE, changed, build, fields, bind
                    )
            reordered = dict(reversed(list(fields.items())))
            with self.assertRaises(ERRORS):
                NATIVE.gaussian_owned_link(
                    OWNED, root, MODULE, module, build, reordered, bind
                )

    def test_forecast_registration_rejects_partial_and_crossed_complete_views(self):
        self.assertEqual(
            API.GAUSSIAN_MODULES,
            ("gaussian_pairwise_frame", "gaussian_pairwise_forecast"),
        )
        self.assertEqual(
            API.GAUSSIAN_SOURCE_LAYER["schema"],
            "hia.private.gaussian193.exact-source-inverse.v3",
        )
        composition = API.GAUSSIAN_SOURCE_LAYER["source_composition"]
        self.assertEqual(
            composition["schema"], "hia.private.reviewed-rust-source-composition.v2"
        )
        self.assertEqual(len(composition["additional_registered_source_inputs"]), 20)
        for key in (
            "historical_qualification_transferred",
            "native_qualification_transferred",
            "performance_qualification_transferred",
        ):
            self.assertIs(API.GAUSSIAN_SOURCE_LAYER[key], False)
            self.assertIs(composition[key], False)
        for module in API.GAUSSIAN_MODULES:
            with self.subTest(partial=module):
                lock, roles = copy.deepcopy((self.lock, self.roles))
                lock["modules"].remove(module)
                roles["modules"] = [
                    row for row in roles["modules"] if row["module"] != module
                ]
                del lock["entry_profiles"][module]
                self.assertEqual(len(lock["modules"]), 192)
                with self.assertRaises(ERRORS):
                    API.project_gaussian_registration(ROOT, lock, roles)
            for profile in ("u64-pair-to-u64-v1", None, False, 0):
                lock = copy.deepcopy(self.lock)
                lock["entry_profiles"][module] = profile
                with (
                    self.subTest(module=module, profile=profile),
                    self.assertRaises(ERRORS),
                ):
                    API.project_gaussian_registration(ROOT, lock, self.roles)
        changed = copy.deepcopy(API.GAUSSIAN_SOURCE_LAYER)
        changed["source_composition"]["introduced_source_inputs"][0]["sha256"] = (
            "0" * 64
        )
        with self.assertRaises(ERRORS):
            API.validated_gaussian_source_layer(changed)


if __name__ == "__main__":
    unittest.main()
