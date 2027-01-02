"""Non-executing custody fixtures and refusal cases; no compiler/native qualification."""
import copy
import json
from pathlib import Path
import struct
import subprocess
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import ndu_native_custody as custody


def archive(parts):
    result = b"!<arch>\n"
    for name, raw in parts.items():
        header = f"{name:<16}{0:<12}{0:<6}{0:<6}{'644':<8}{len(raw):<10}".encode()
        result += header + b"\x60\n" + raw + (b"\n" if len(raw) % 2 else b"")
    return result


def owned_object(name):
    """The existing seven-section allocator fixture shape, never executed."""
    symbol = ("codex_hia_" + name).encode()
    text = b"\x90" * 4 + b"\xe8" + bytes(4) + b"\xe8" + bytes(4) + b"\xc3"
    strings = b"\0" + symbol + b"\0calloc\0free\0"
    names = b"\0.text\0.rela.text\0.symtab\0.strtab\0.shstrtab\0.note.GNU-stack\0"
    image = bytearray(64)
    def append(raw, alignment=1):
        image.extend(bytes(-len(image) % alignment))
        at = len(image)
        image.extend(raw)
        return at
    text_at = append(text, 16)
    rel = struct.pack("<QQq", 5, (3 << 32) | 4, -4) + struct.pack("<QQq", 10, (4 << 32) | 4, -4)
    rel_at = append(rel, 8)
    symbols = bytes(24) + struct.pack("<IBBHQQ", 0, 3, 0, 1, 0, 0)
    symbols += struct.pack("<IBBHQQ", strings.index(symbol), 18, 0, 1, 0, len(text))
    for entry in (b"calloc", b"free"):
        symbols += struct.pack("<IBBHQQ", strings.index(entry), 18, 0, 0, 0, 0)
    sym_at, str_at, names_at = append(symbols, 8), append(strings), append(names)
    sections = [(0,) * 10,
        (names.index(b".text"), 1, 6, 0, text_at, len(text), 0, 0, 16, 0),
        (names.index(b".rela.text"), 4, 0, 0, rel_at, len(rel), 3, 1, 8, 24),
        (names.index(b".symtab"), 2, 0, 0, sym_at, len(symbols), 4, 2, 8, 24),
        (names.index(b".strtab"), 3, 0, 0, str_at, len(strings), 0, 0, 1, 0),
        (names.index(b".shstrtab"), 3, 0, 0, names_at, len(names), 0, 0, 1, 0),
        (names.index(b".note.GNU-stack"), 1, 0, 0, len(image), 0, 0, 0, 1, 0)]
    image.extend(bytes(-len(image) % 8))
    table = len(image)
    image.extend(b"".join(struct.pack("<IIQQQQIIQQ", *row) for row in sections))
    image[:64] = struct.pack("<16sHHIQQQIHHHHHH", b"\x7fELF\x02\x01\x01\0" + bytes(8),
                            1, 62, 1, 0, 0, table, 0, 64, 0, 0, 64, 7, 5)
    return bytes(image)


def fixture_elf(parts, names_index):
    """Assemble labelled test sections for the original pure-byte FD parser."""
    names = b"\0" + b"".join(name.encode() + b"\0" for name, *_ in parts)
    image, sections = bytearray(64), [(0,) * 10]
    for name, kind, flags, raw, link, info, alignment, entry_size in parts:
        if name == ".shstrtab":
            raw = names
        image.extend(bytes(-len(image) % alignment))
        sections.append((names.index(name.encode()), kind, flags, 0, len(image), len(raw),
                         link, info, alignment, entry_size))
        image.extend(raw)
    image.extend(bytes(-len(image) % 8))
    table = len(image)
    image.extend(b"".join(struct.pack("<IIQQQQIIQQ", *row) for row in sections))
    image[:64] = struct.pack("<16sHHIQQQIHHHHHH", b"\x7fELF\x02\x01\x01\0" + bytes(8),
                            1, 62, 1, 0, 0, table, 0, 64, 0, 0, 64, len(sections), names_index)
    return bytes(image)


def fd_policy(symbol):
    strings, text = b"\0" + symbol.encode() + b"\0", b"\xc3"
    symbols = bytes(24) + struct.pack("<IBBHQQ", 0, 3, 0, 1, 0, 0)
    symbols += struct.pack("<IBBHQQ", 1, 18, 0, 1, 0, len(text))
    return fixture_elf([
        (".text", 1, 6, text, 0, 0, 16, 0),
        (".symtab", 2, 0, symbols, 3, 2, 8, 24),
        (".strtab", 3, 0, strings, 0, 0, 1, 0),
        (".shstrtab", 3, 0, b"", 0, 0, 1, 0),
        (".note.GNU-stack", 1, 0, b"", 0, 0, 1, 0)], 4)


def fd_adapter(name):
    _, entry, policy, size, call = custody.fd.PROFILES[name]
    text = bytearray(b"\x90" * size)
    text[call - 1:call + 4] = b"\xe8\0\0\0\0"
    strings = b"\0" + entry.encode() + b"\0" + policy.encode() + b"\0"
    symbols = bytes(24) + struct.pack("<IBBHQQ", 1, 18, 0, 1, 0, size)
    symbols += struct.pack("<IBBHQQ", len(entry) + 2, 16, 2, 0, 0, 0)
    return fixture_elf([
        (".text", 1, 6, bytes(text), 0, 0, 16, 0),
        (".rela.text", 4, 64, struct.pack("<QQq", call, (2 << 32) | 4, -4), 6, 1, 8, 24),
        (".data", 1, 3, b"", 0, 0, 1, 0), (".bss", 8, 3, b"", 0, 0, 1, 0),
        (".note.GNU-stack", 1, 0, b"", 0, 0, 1, 0),
        (".symtab", 2, 0, symbols, 7, 1, 8, 24),
        (".strtab", 3, 0, strings, 0, 0, 1, 0),
        (".shstrtab", 3, 0, b"", 0, 0, 1, 0)], 8)


class CustodyTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix="ndu-custody-fixture-")
        self.addCleanup(self.temp.cleanup)
        root = Path(self.temp.name)
        self.hia, self.artifacts = root / "hia", root / "artifacts"
        self.hia.mkdir()
        self.artifacts.mkdir()
        compiler = b"labelled non-executing compiler fixture"
        self.digest = custody.sha(compiler)
        lock = {"modules": ["network_host", *custody.owned.MODULES], "platform_components": ["fd_transfer", "fd_sync"],
                "target": "x86_64-unknown-linux-gnu", "revision": "1" * 40,
                "bootstrap_sha256": self.digest, "gaussian_pairwise_allocator_profile": custody.owned.PROFILE,
                "entry_profiles": {name: "borrowed-buffers-u32-v1" for name in custody.owned.MODULES}}
        lock.update({name + "_profile": custody.fd.PROFILES[name][0] for name in lock["platform_components"]})
        (self.hia / "toolchain.json").write_text(json.dumps(lock))
        self.build = {"schema": "codex.hia.native-build.v1", "status": "built", "build_mode": "native-selfhost",
            "compiler_fixed_point": True, "toolchain": lock, "compiler_sha256": self.digest,
            "toolchain_lock_sha256": custody.sha((self.hia / "toolchain.json").read_bytes()),
            "archive_backend": "gnu-ar-crsD", "object_naming": "gnu-objcopy-f0", "shared_linking": "gnu-ld-shared",
            "gaussian_pairwise_allocator_profile": custody.owned.PROFILE, "bootstrap_generations": [],
            "modules": {}, "platform_components": {}}
        for field, name in custody.HELPERS.items():
            raw = (Path(custody.owned.__file__).read_bytes() if name == "owned_allocator_backend.py"
                   else ("labelled source fixture " + name).encode())
            (self.hia / name).write_bytes(raw)
            self.build[field] = custody.sha(raw)
        for module in lock["platform_components"]:
            for key, name in custody.FD_INPUTS.items():
                name = name.replace("fd_transfer", module)
                field = key.replace("fd_", "fd_sync_", 1) if module == "fd_sync" and key in tuple(custody.FD_INPUTS)[4:] else key
                raw = (Path(custody.fd.__file__).read_bytes() if name == "fd_archive.py"
                       else ("labelled source fixture " + name).encode())
                (self.hia / name).write_bytes(raw)
                self.build[field] = custody.sha(raw)
        (self.artifacts / "bootstrap").mkdir()
        for index, name in enumerate(("B1", "B2", "B3")):
            (self.artifacts / "bootstrap" / (name + ".image.bin")).write_bytes(compiler)
            self.build["bootstrap_generations"].append({"case": name, "status": "returned", "abi_status": 0,
                "source_unchanged": True, "produced_sha256": self.digest, "produced_bytes": len(compiler),
                "format": "seed-shared" if index == 0 else "flat-x86-64",
                "forbidden_compiler_modules_loaded": [], "artifact_sha256": self.digest})
        for group in ("modules", "platform_components"):
            for name in lock[group]:
                source, raw = ("fixture source " + name).encode(), ("fixture object " + name).encode()
                if group == "platform_components":
                    raw = fd_policy("f0")
                (self.hia / (name + ".hepta")).write_bytes(source)
                for suffix, data in ((".input.bin", source), (".o", raw), (".so", b"fixture library")):
                    (self.artifacts / (name + suffix)).write_bytes(data)
                row = {"source_sha256": custody.sha(source), "build_status": "built_not_yet_behaviorally_verified",
                    "compilation": {"case": name, "format": "flat-x86-64", "status": "returned", "abi_status": 0, "source_unchanged": True,
                        "image_sha256": self.digest, "artifact_sha256": self.digest,
                        "forbidden_compiler_modules_loaded": [], "source_sha256": custody.sha(source),
                        "input_sha256": custody.sha(source), "input_bytes": len(source),
                        "produced_sha256": custody.sha(raw), "produced_bytes": len(raw)},
                    "object_inventory": {"object_sha256": custody.sha(raw)},
                    "library_sha256": custody.sha(b"fixture library"), "library_bytes": len(b"fixture library")}
                symbol = "codex_hia_" + name
                abi = {"archive": "lib" + symbol + ".a", "library": "lib" + symbol + ".so"}
                if group == "modules":
                    named = owned_object(name) if name in custody.owned.MODULES else b"fixture pure named object"
                    abi.update(symbol=symbol, object=name + ".namespaced.o", archive_member="hia.o",
                               defined_symbols=[symbol], undefined_symbols=["calloc", "free"] if name in custody.owned.MODULES else [],
                               text_sha256=custody.sha(b"fixture text"))
                    parts = {"hia.o/": named}
                    (self.artifacts / abi["object"]).write_bytes(named)
                    if name in custody.owned.MODULES:
                        parsed = custody.owned.inspect_named_object(named, symbol)
                        row.update(allocator_profile=custody.owned.PROFILE, named_owned_inventory=parsed)
                        row["object_inventory"].update(text_sha256=parsed["text_sha256"], external_relocations=parsed["relocations"])
                        abi["text_sha256"] = parsed["text_sha256"]
                        row["allocation_domain"] = ({"maximum_live_payload_bytes": 62984, "maximum_seed_allocations": 3,
                            "maximum_step_allocations": 4} if name == custody.owned.MODULE else
                            {"maximum_live_payload_bytes": 36720, "maximum_forecast_allocations": 3})
                        row["allocation_domain"]["scope"] = "source bound; allocator bookkeeping and call time measured separately"
                else:
                    profile, symbol, policy_symbol, _, _ = custody.fd.PROFILES[name]
                    policy, adapter = fd_policy(policy_symbol), fd_adapter(name)
                    row["entry_profile"] = profile
                    row["object_inventory"].update(exports=["f0"], undefined_symbols=[], external_relocations=[])
                    abi.update(symbol=symbol, policy_symbol=policy_symbol, policy_member="policy.o", adapter_member="adapter.o",
                               policy_object=name + ".namespaced.o", adapter_object=name + ".adapter.o",
                               policy_text_sha256=custody.sha(custody.elf_text(policy)),
                               adapter_text_sha256=custody.sha(custody.fd.adapter_text(adapter, name)))
                    parts = {"adapter.o/": adapter, "policy.o/": policy}
                    for key, member in (("adapter_object", "adapter.o/"), ("policy_object", "policy.o/")):
                        (self.artifacts / abi[key]).write_bytes(parts[member])
                (self.artifacts / abi["archive"]).write_bytes(archive(parts))
                (self.artifacts / abi["library"]).write_bytes(b"fixture named library")
                for key in ("archive", "library", "object") if group == "modules" else ("archive", "library", "policy_object", "adapter_object"):
                    data = (self.artifacts / abi[key]).read_bytes()
                    abi[key + "_sha256"] = custody.sha(data)
                    if key == "archive":
                        abi["archive_bytes"] = len(data)
                row["codex_link_abi" if group == "modules" else "fd_link_abi"] = abi
                self.build[group][name] = row
        self.save()

    def save(self):
        raw = json.dumps(self.build).encode()
        (self.artifacts / "build.json").write_bytes(raw)
        for row in self.build["bootstrap_generations"]:
            (self.artifacts / "bootstrap" / (row["case"] + ".receipt.json")).write_text(json.dumps(row))
        for group in ("modules", "platform_components"):
            for name, row in self.build[group].items():
                (self.artifacts / (name + ".receipt.json")).write_text(json.dumps(row["compilation"]))
                abi = row["codex_link_abi" if group == "modules" else "fd_link_abi"]
                fields = {"module": name, "target": self.build["toolchain"]["target"], "mode": self.build["build_mode"],
                    "revision": self.build["toolchain"]["revision"], "source_sha256": row["source_sha256"],
                    "build_report_sha256": custody.sha(raw),
                    **{key: self.build[key] for key in ("toolchain_lock_sha256", "build_driver_sha256", "cargo_helper_sha256", "compiler_sha256")},
                    **{key: value for key, value in abi.items() if isinstance(value, str) and key != "library" and key != "library_sha256"}}
                owned = name in custody.owned.MODULES
                if owned:
                    fields.update(allocator_profile=custody.owned.PROFILE, **{key: self.build[key] for key in custody.owned.PROFILE_FIELDS[1:]})
                if group == "platform_components":
                    fields["profile"] = custody.fd.PROFILES[name][0]
                    for key in custody.FD_INPUTS:
                        field = key.replace("fd_", "fd_sync_", 1) if name == "fd_sync" and key in tuple(custody.FD_INPUTS)[4:] else key
                        fields[key] = self.build[field]
                keys = (custody.LINK_FIELDS + (custody.owned.PROFILE_FIELDS if owned else ())
                        if group == "modules" else custody.FD_FIELDS)
                kind = "owned-static-link" if owned else "static-link" if group == "modules" else "fd-static-link"
                receipt = "codex.hia." + kind + ".v1\n" + "".join(key + "=" + fields[key] + "\n" for key in keys)
                (self.artifacts / (name + (".owned.link" if owned else ".link"))).write_text(receipt)

    def test_complete_fixture_and_conservative_scope(self):
        report = custody.capture(self.hia, self.artifacts)
        self.assertEqual((report["module_count"], report["platform_count"]), (3, 2))
        self.assertEqual(report["native_artifacts"], custody.inventory(self.artifacts))
        for key in ("source_producer_selected", "native_postprocessing_selected", "behavioral_qualification",
                    "native_execution_performed_by_capture", "whole_native_delivery_qualified", "whole_product_qualified"):
            self.assertIs(report[key], False)

    def test_wrong_modes_omission_and_generation_order(self):
        original = copy.deepcopy(self.build)
        for mutate in (lambda b: b.update(build_mode="native-selfhost-source-bundle-v1"),
                       lambda b: b.update(archive_backend="native-hia-ar-v1"),
                       lambda b: b.update(native_producer_receipt_sha256="0" * 64),
                       lambda b: b["modules"].pop("network_host"),
                       lambda b: b["bootstrap_generations"].reverse()):
            with self.subTest(mutate=mutate):
                self.build = copy.deepcopy(original)
                mutate(self.build)
                self.save()
                with self.assertRaises(ValueError):
                    custody.capture(self.hia, self.artifacts)

    def test_changed_compiler_source_and_receipt(self):
        for path in (self.artifacts / "bootstrap/B3.image.bin", self.hia / "network_host.hepta",
                     self.artifacts / "network_host.receipt.json",
                     self.artifacts / "gaussian_pairwise_forecast.owned.link",
                     self.hia / "fd_sync.contract.json", self.hia / "fd_transfer_syscalls.S"):
            with self.subTest(path=path.name):
                original = path.read_bytes()
                path.write_bytes(original + b"changed")
                with self.assertRaises(ValueError):
                    custody.capture(self.hia, self.artifacts)
                path.write_bytes(original)

    def test_cli_creates_one_real_custody_file_and_refuses_replacement(self):
        with tempfile.TemporaryDirectory(prefix="ndu-custody-result-") as directory:
            output = Path(directory) / "custody.json"
            command = [sys.executable, "-B", custody.__file__, "--repo", str(self.hia.parent),
                       "--artifacts", str(self.artifacts), "--output", str(output)]
            first = subprocess.run(command, capture_output=True, timeout=30)
            self.assertEqual(first.returncode, 0, first.stderr.decode())
            original = output.read_bytes()
            second = subprocess.run(command, capture_output=True, timeout=30)
            self.assertNotEqual(second.returncode, 0)
            self.assertEqual(output.read_bytes(), original)

    def test_coherently_rehashed_archive_cannot_change_member(self):
        abi = self.build["modules"]["gaussian_pairwise_frame"]["codex_link_abi"]
        raw = archive({"hia.o/": b"changed member"})
        (self.artifacts / abi["archive"]).write_bytes(raw)
        abi.update(archive_sha256=custody.sha(raw), archive_bytes=len(raw))
        self.save()
        with self.assertRaisesRegex(ValueError, "archive/object bytes differ"):
            custody.capture(self.hia, self.artifacts)

    def test_same_size_wrong_allocator_import_is_refused(self):
        row = self.build["modules"]["gaussian_pairwise_forecast"]
        abi = row["codex_link_abi"]
        named = (self.artifacts / abi["object"]).read_bytes().replace(b"calloc", b"malloc")
        (self.artifacts / abi["object"]).write_bytes(named)
        raw = archive({"hia.o/": named})
        (self.artifacts / abi["archive"]).write_bytes(raw)
        abi.update(object_sha256=custody.sha(named), archive_sha256=custody.sha(raw), archive_bytes=len(raw))
        self.save()
        with self.assertRaisesRegex(ValueError, "allocator strings"):
            custody.capture(self.hia, self.artifacts)

    def test_symlink_and_duplicate_json_are_refused(self):
        (self.artifacts / "redirect").symlink_to(self.artifacts / "build.json")
        with self.assertRaises(ValueError):
            custody.capture(self.hia, self.artifacts)
        (self.artifacts / "redirect").unlink()
        (self.artifacts / "build.json").write_bytes(b'{"status":"built","status":"failed"}')
        with self.assertRaisesRegex(ValueError, "duplicate JSON"):
            custody.capture(self.hia, self.artifacts)

    def test_same_length_wrong_fd_field_is_refused(self):
        for name in ("fd_transfer", "fd_sync"):
            path = self.artifacts / (name + ".link")
            original = path.read_bytes()
            correct = ("symbol=codex_hia_" + name + "\n").encode()
            changed = original.replace(correct, correct[:-2] + b"x\n", 1)
            self.assertEqual(len(original), len(changed))
            self.assertNotEqual(original, changed)
            path.write_bytes(changed)
            with self.assertRaisesRegex(ValueError, "platform receipt grammar differs"):
                custody.capture(self.hia, self.artifacts)
            path.write_bytes(original)

    def test_coherent_fd_text_and_archive_order_changes_are_refused(self):
        row = self.build["platform_components"]["fd_sync"]
        abi = row["fd_link_abi"]
        original = abi["policy_text_sha256"]
        abi["policy_text_sha256"] = "0" * 64
        self.save()
        with self.assertRaisesRegex(ValueError, "platform policy/adapter text identity differs"):
            custody.capture(self.hia, self.artifacts)
        abi["policy_text_sha256"] = original
        parts = {"policy.o/": (self.artifacts / abi["policy_object"]).read_bytes(),
                 "adapter.o/": (self.artifacts / abi["adapter_object"]).read_bytes()}
        raw = archive(parts)
        (self.artifacts / abi["archive"]).write_bytes(raw)
        abi.update(archive_sha256=custody.sha(raw), archive_bytes=len(raw))
        self.save()
        with self.assertRaisesRegex(ValueError, "ordered adapter and policy"):
            custody.capture(self.hia, self.artifacts)


if __name__ == "__main__":
    unittest.main()
