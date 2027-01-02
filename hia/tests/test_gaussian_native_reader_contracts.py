"""Two explicit owned reader contracts; fixture objects are never executed."""

import copy
import hashlib
import json
from pathlib import Path
import struct
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "hia"))
sys.path.insert(0, str(ROOT / "hia/tests"))
import owned_allocator_backend as owned
import test_network_host_abi as reader

NAMES = ("gaussian_pairwise_frame", "gaussian_pairwise_forecast")
PROFILE = "libc-calloc-free-v1"
HELPERS = (
    ("owned_allocator_backend.py", "owned_build_helper_sha256"),
    ("cargo_owned_build.rs", "owned_cargo_helper_sha256"),
    ("cargo_owned_object.rs", "owned_object_helper_sha256"),
)
FIELDS = (
    "module", "target", "mode", "revision", "symbol", "object", "archive",
    "archive_member", "source_sha256", "toolchain_lock_sha256",
    "build_driver_sha256", "cargo_helper_sha256", "object_sha256",
    "text_sha256", "archive_sha256", "compiler_sha256", "build_report_sha256",
)
SCOPE = "source bound; allocator bookkeeping and call time measured separately"
DOMAINS = (
    {"maximum_live_payload_bytes": 62984, "maximum_seed_allocations": 3,
     "maximum_step_allocations": 4, "scope": SCOPE},
    {"maximum_live_payload_bytes": 36720, "maximum_forecast_allocations": 3,
     "scope": SCOPE},
)


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def named_object(name):
    """Construct a complete minimal parser fixture, with no compiler or loader."""
    symbol = "codex_hia_" + name
    code = b"\x90" * 4 + b"\xe8" + bytes(4) + b"\xe8" + bytes(4) + b"\xc3"
    strings = b"\0" + symbol.encode() + b"\0calloc\0free\0"
    offsets = [strings.index(value) for value in (symbol.encode(), b"calloc", b"free")]
    names = b"\0.text\0.rela.text\0.symtab\0.strtab\0.shstrtab\0.note.GNU-stack\0"
    image = bytearray(64)

    def append(data, alignment=1):
        image.extend(bytes((-len(image)) % alignment))
        start = len(image)
        image.extend(data)
        return start

    code_at = append(code, 16)
    relocations = (struct.pack("<QQq", 5, (3 << 32) | 4, -4)
                   + struct.pack("<QQq", 10, (4 << 32) | 4, -4))
    rela_at = append(relocations, 8)
    symbols = (bytes(24) + struct.pack("<IBBHQQ", 0, 3, 0, 1, 0, 0)
               + struct.pack("<IBBHQQ", offsets[0], 18, 0, 1, 0, len(code))
               + struct.pack("<IBBHQQ", offsets[1], 18, 0, 0, 0, 0)
               + struct.pack("<IBBHQQ", offsets[2], 18, 0, 0, 0, 0))
    sym_at, str_at, names_at = append(symbols, 8), append(strings), append(names)
    sections = [
        (0,) * 10,
        (names.index(b".text"), 1, 6, 0, code_at, len(code), 0, 0, 16, 0),
        (names.index(b".rela.text"), 4, 0, 0, rela_at, len(relocations), 3, 1, 8, 24),
        (names.index(b".symtab"), 2, 0, 0, sym_at, len(symbols), 4, 2, 8, 24),
        (names.index(b".strtab"), 3, 0, 0, str_at, len(strings), 0, 0, 1, 0),
        (names.index(b".shstrtab"), 3, 0, 0, names_at, len(names), 0, 0, 1, 0),
        (names.index(b".note.GNU-stack"), 1, 0, 0, len(image), 0, 0, 0, 1, 0),
    ]
    image.extend(bytes((-len(image)) % 8))
    shoff = len(image)
    for row in sections:
        image.extend(struct.pack("<IIQQQQIIQQ", *row))
    image[:64] = struct.pack(
        "<16sHHIQQQIHHHHHH", b"\x7fELF\x02\x01\x01\0" + bytes(8),
        1, 62, 1, 0, 0, shoff, 0, 64, 0, 0, 64, 7, 5)
    return bytes(image)


class GaussianNativeReaderContracts(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory(prefix="gaussian-reader-contract-")
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        self.hia, self.artifacts = self.root / "hia", self.root / "artifacts"
        self.hia.mkdir()
        self.artifacts.mkdir()
        self.lock = json.loads((ROOT / "hia/toolchain.json").read_bytes())
        self.source = self.hia / "network_host.hepta"
        self.source.write_bytes(b"contract fixture; never compiled\n")
        self.library = self.artifacts / "network_host.so"
        self.library.write_bytes(b"contract fixture; never loaded\n")
        self.build = {"schema": "codex.hia.native-build.v1",
                      "build_mode": "native-selfhost",
                      "gaussian_pairwise_allocator_profile": PROFILE}
        for path, key in HELPERS:
            raw = (ROOT / "hia" / path).read_bytes()
            (self.hia / path).write_bytes(raw)
            self.build[key] = digest(raw)
        self.seen = []

    def bind(self, path, expected):
        self.assertEqual(digest(path.read_bytes()), expected)
        self.seen.append(path.name)

    def lock_for(self, names):
        lock = copy.deepcopy(self.lock)
        for name in set(NAMES) - set(names):
            lock["modules"].remove(name)
            del lock["entry_profiles"][name]
        return lock

    def early_reader(self, lock, message):
        _, compiler = reader.compiler_identity(lock)
        build = {"schema": "codex.hia.native-build.v1", "status": "built",
                 "build_mode": "native-selfhost", "compiler_fixed_point": True,
                 "compiler_sha256": compiler, "toolchain": lock,
                 "modules": {name: {} for name in lock["modules"]},
                 "toolchain_lock_sha256": "0" * 64}
        (self.hia / "toolchain.json").write_text(json.dumps(lock))
        (self.artifacts / "build.json").write_text(json.dumps(build))
        before = {p: p.read_bytes() for p in self.root.rglob("*") if p.is_file()}
        report = {}
        with self.assertRaisesRegex(RuntimeError, message):
            reader.native_inputs(self.library, self.source, "current-locked", report)
        self.assertNotIn("native_build", report)
        self.assertEqual(before, {p: p.read_bytes() for p in before})
        return report

    def test_current_entry_profiles_accept_only_the_exact_declared_roster(self):
        for names in (NAMES, NAMES[:1], NAMES[1:]):
            with self.subTest(names=names):
                report = self.early_reader(
                    self.lock_for(names), "native input identity mismatch: .*toolchain.json")
                self.assertIn(str(self.hia / "toolchain.json"), report["inputs"])
        variants = []
        for name in NAMES:
            missing = copy.deepcopy(self.lock)
            del missing["entry_profiles"][name]
            variants.append(missing)
            for wrong in ("u64-pair-to-u64-v1", "unknown", False, None, 0):
                changed = copy.deepcopy(self.lock)
                changed["entry_profiles"][name] = wrong
                variants.append(changed)
        extra = copy.deepcopy(self.lock)
        extra["entry_profiles"]["unknown_owned"] = "borrowed-buffers-u32-v1"
        variants.append(extra)
        for lock in variants:
            self.early_reader(lock, "^current-locked lock/compiler/module contract is invalid$")
        duplicate = copy.deepcopy(self.lock)
        duplicate["modules"].append(NAMES[1])
        self.early_reader(duplicate, "invalid module inventory")

    def test_bound_helpers_require_two_known_modules_and_all_three_hashes(self):
        for names in (NAMES, NAMES[:1], NAMES[1:]):
            self.seen.clear()
            api = reader.gaussian_owned_inputs(
                self.source, self.lock_for(names), self.build, self.bind)
            self.assertEqual(api.MODULES, NAMES)
            self.assertEqual(self.seen, [name for name, _ in HELPERS])
        variants = []
        for key, value in (("schema", "codex.hia.native-build.v2"),
                           ("build_mode", "native-selfhost-source-bundle-v1"),
                           ("gaussian_pairwise_allocator_profile", "unknown")):
            changed = copy.deepcopy(self.build)
            changed[key] = value
            variants.append(changed)
        for _, key in HELPERS:
            changed = copy.deepcopy(self.build)
            changed[key] = "0" * 64
            variants.append(changed)
        for build in variants:
            with self.assertRaises((RuntimeError, AssertionError)):
                reader.gaussian_owned_inputs(self.source, self.lock, build, self.bind)
        empty = self.lock_for(())
        with self.assertRaisesRegex(RuntimeError, "orphan"):
            reader.gaussian_owned_inputs(self.source, empty, self.build, self.bind)
        del empty["gaussian_pairwise_allocator_profile"]
        self.assertIsNone(reader.gaussian_owned_inputs(self.source, empty, {}, self.bind))
        with self.assertRaisesRegex(RuntimeError, "orphan"):
            reader.gaussian_owned_inputs(self.source, empty, self.build, self.bind)
        path = self.hia / HELPERS[0][0]
        path.write_bytes(path.read_bytes() + b'\nMODULES = (*MODULES, "unknown_owned")\n')
        changed = dict(self.build, owned_build_helper_sha256=digest(path.read_bytes()))
        with self.assertRaisesRegex(RuntimeError, "helper contract differs"):
            reader.gaussian_owned_inputs(self.source, self.lock, changed, self.bind)

    def fixture(self, index):
        name = NAMES[index]
        raw = named_object(name)
        inventory = owned.inspect_named_object(raw, "codex_hia_" + name)
        fields = dict.fromkeys(FIELDS, "fixture")
        fields.update(module=name, symbol="codex_hia_" + name, mode="native-selfhost",
                      target=self.lock["target"], revision=self.lock["revision"],
                      object=name + ".namespaced.o", archive="libcodex_hia_" + name + ".a",
                      archive_member="hia.o", object_sha256=digest(raw),
                      text_sha256=inventory["text_sha256"])
        row = {"allocator_profile": PROFILE, "allocation_domain": copy.deepcopy(DOMAINS[index]),
               "source_sha256": fields["source_sha256"],
               "codex_link_abi": {key: fields[key] for key in
                   ("symbol", "object", "archive", "object_sha256", "text_sha256", "archive_sha256")},
               "named_owned_inventory": inventory,
               "object_inventory": {"external_relocations": inventory["relocations"],
                                    "text_sha256": inventory["text_sha256"]}}
        (self.artifacts / fields["object"]).write_bytes(raw)
        return name, row, fields

    def test_both_owned_receipts_match_the_existing_builder_exactly(self):
        for index in range(2):
            name, row, fields = self.fixture(index)
            expected, path = reader.gaussian_owned_link(
                owned, self.artifacts, name, row, self.build, fields, self.bind)
            record = dict(self.build, toolchain=self.lock)
            for key in ("toolchain_lock_sha256", "build_driver_sha256",
                        "cargo_helper_sha256", "compiler_sha256"):
                record[key] = fields[key]
            owned.write_receipt(self.artifacts, name, row, record,
                                fields["build_report_sha256"], FIELDS)
            self.assertEqual(path.name, name + ".owned.link")
            self.assertEqual(path.read_bytes(), expected.encode("ascii"))
            self.assertEqual(expected.splitlines()[0], "codex.hia.owned-static-link.v1")
            self.assertEqual([line.split("=", 1)[0] for line in expected.splitlines()[1:]],
                             [*FIELDS, *owned.PROFILE_FIELDS])

    def test_domains_unknown_modules_and_crossed_symbols_remain_closed(self):
        for index in range(2):
            name, row, fields = self.fixture(index)
            variants = []
            for key, value in DOMAINS[index].items():
                missing = copy.deepcopy(row)
                del missing["allocation_domain"][key]
                variants.append(missing)
                if isinstance(value, int):
                    for wrong in (float(value), True, value - 1, value + 1):
                        changed = copy.deepcopy(row)
                        changed["allocation_domain"][key] = wrong
                        variants.append(changed)
            crossed = copy.deepcopy(row)
            crossed["allocation_domain"] = copy.deepcopy(DOMAINS[1 - index])
            variants.append(crossed)
            extra = copy.deepcopy(row)
            extra["allocation_domain"]["extra"] = 0
            variants.append(extra)
            for wrong in variants:
                with self.assertRaisesRegex(RuntimeError, "allocation domain differs"):
                    reader.gaussian_owned_link(
                        owned, self.artifacts, name, wrong, self.build, fields, self.bind)
            with self.assertRaisesRegex(RuntimeError, "explicit module"):
                reader.gaussian_owned_link(
                    owned, self.artifacts, "unknown_owned", row, self.build, fields, self.bind)
            swapped = dict(fields, symbol="codex_hia_" + NAMES[1 - index])
            with self.assertRaises(ValueError):
                reader.gaussian_owned_link(
                    owned, self.artifacts, name, row, self.build, swapped, self.bind)

    def test_receipt_order_object_hash_and_complete_inventory_are_required(self):
        for index in range(2):
            name, row, fields = self.fixture(index)
            for changed in (
                dict(row, allocator_profile="unknown"),
                dict(row, named_owned_inventory={}),
                dict(row, object_inventory={"external_relocations": [],
                                            "text_sha256": fields["text_sha256"]}),
            ):
                with self.assertRaises((RuntimeError, ValueError)):
                    reader.gaussian_owned_link(
                        owned, self.artifacts, name, changed, self.build, fields, self.bind)
            with self.assertRaisesRegex(RuntimeError, "field order"):
                reader.gaussian_owned_link(
                    owned, self.artifacts, name, row, self.build,
                    dict(reversed(list(fields.items()))), self.bind)
            changed = copy.deepcopy(row)
            changed["codex_link_abi"]["object_sha256"] = "0" * 64
            with self.assertRaises(AssertionError):
                reader.gaussian_owned_link(
                    owned, self.artifacts, name, changed, self.build, fields, self.bind)


if __name__ == "__main__":
    unittest.main()
