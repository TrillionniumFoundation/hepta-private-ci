"""Metadata-only custody regressions; fixture bytes are never executable code."""
import copy
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import ndu_bridge_selfhost_custody as C


class CustodyTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory(prefix="ndu-custody-metadata-")
        self.base = Path(self.temporary.name)
        self.source = self.base / "source" / "hia"
        self.native = self.base / "native"
        self.hepta = self.base / "compiler"
        for root in (self.source, self.native, self.hepta):
            root.mkdir(parents=True)
        self.compiler = b"synthetic compiler bytes: never executed"
        self.seed = b"synthetic B0 bytes: never executed"
        self.lock = {
            "target": "x86_64-unknown-linux-gnu", "revision": "1" * 40,
            "bootstrap_sha256": C.digest(self.compiler),
            "modules": ["fixture_scalar", *C.OWNED_MODULES], "platform_components": [],
            "entry_profiles": {name: "borrowed-buffers-u32-v1" for name in C.OWNED_MODULES},
            "gaussian_pairwise_allocator_profile": C.PROFILE,
        }
        self.write(self.source / "toolchain.json", self.wire(self.lock))
        for name in (*C.SOURCES.values(), "ndu_bridge_selfhost_custody.py", "qualification_custody.py"):
            self.write(self.source / name, ("bound fixture source " + name).encode())
        self.write(self.native / "bootstrap/B0.so", self.seed)
        self.build = {
            "schema": "codex.hia.native-build.v1", "status": "built",
            "compiler_fixed_point": True, **C.MODES, "toolchain": self.lock,
            "toolchain_lock_sha256": C.digest(self.wire(self.lock)),
            "compiler_sha256": C.digest(self.compiler),
            "gaussian_pairwise_allocator_profile": C.PROFILE,
            "bootstrap_generations": [], "modules": {}, "platform_components": {},
        }
        for field, name in C.SOURCES.items():
            self.build[field] = C.digest((self.source / name).read_bytes())
        previous = C.digest(self.seed)
        for number in (1, 2, 3):
            name = "B" + str(number)
            receipt = {"case": name, "status": "returned", "abi_status": 0,
                       "core_u32": len(self.compiler), "produced_bytes": len(self.compiler),
                       "source_unchanged": True, "forbidden_compiler_modules_loaded": [],
                       "format": "seed-shared" if number == 1 else "flat-x86-64",
                       "artifact_sha256": previous, "produced_sha256": C.digest(self.compiler)}
            self.write(self.native / ("bootstrap/" + name + ".image.bin"), self.compiler)
            self.write(self.native / ("bootstrap/" + name + ".receipt.json"), self.wire(receipt))
            self.build["bootstrap_generations"].append(receipt)
            previous = C.digest(self.compiler)
        for name in self.lock["modules"]:
            source = ("hia-asm.v1 hepta.hia.program.v9 " + name + "\nfixture only\n").encode()
            compiled_input = b"hia-asm.v1 hepta.hia.program.v9 selfhost_elf\nfixture only\n"
            self.write(self.source / (name + ".hepta"), source)
            obj = ("synthetic object " + name).encode()
            self.write(self.native / (name + ".o"), obj)
            self.write(self.native / (name + ".input.bin"), compiled_input)
            receipt = {"status": "returned", "abi_status": 0, "source_unchanged": True,
                       "forbidden_compiler_modules_loaded": [], "format": "flat-x86-64",
                       "artifact_sha256": C.digest(self.compiler), "core_u32": len(obj),
                       "produced_bytes": len(obj), "produced_sha256": C.digest(obj),
                       "input_bytes": len(compiled_input), "input_sha256": C.digest(compiled_input)}
            self.write(self.native / (name + ".receipt.json"), self.wire(receipt))
            abi = {"symbol": "codex_hia_" + name, "object": name + ".namespaced.o",
                   "archive": "libcodex_hia_" + name + ".a", "archive_member": "hia.o",
                   "library": "libcodex_hia_" + name + ".so", "text_sha256": "2" * 64}
            for field in ("object", "archive", "library"):
                raw = ("synthetic " + field + " " + name).encode()
                self.write(self.native / abi[field], raw)
                abi[field + "_sha256"] = C.digest(raw)
            lib = ("synthetic raw shared " + name).encode()
            self.write(self.native / (name + ".so"), lib)
            row = {"source_sha256": C.digest(source), "compilation": receipt,
                   "library_sha256": C.digest(lib), "library_bytes": len(lib),
                   "build_status": "built_not_yet_behaviorally_verified", "codex_link_abi": abi}
            if name in C.OWNED_MODULES:
                row["allocator_profile"] = C.PROFILE
                row["entry_profile"] = "borrowed-buffers-u32-v1"
            self.build["modules"][name] = row
        self.commit_report_and_links()

    def tearDown(self):
        self.temporary.cleanup()

    @staticmethod
    def wire(value):
        return (json.dumps(value, indent=2) + "\n").encode()

    @staticmethod
    def write(path, raw):
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(raw)

    def commit_report_and_links(self):
        raw = self.wire(self.build)
        self.write(self.native / "build.json", raw)
        for name, row in self.build["modules"].items():
            abi = row["codex_link_abi"]
            fields = {
                "module": name, "target": self.lock["target"], "mode": self.build["build_mode"],
                "revision": self.lock["revision"], "symbol": abi["symbol"],
                "object": abi["object"], "archive": abi["archive"], "archive_member": "hia.o",
                "source_sha256": row["source_sha256"], "toolchain_lock_sha256": self.build["toolchain_lock_sha256"],
                "build_driver_sha256": self.build["build_driver_sha256"], "cargo_helper_sha256": self.build["cargo_helper_sha256"],
                "object_sha256": abi["object_sha256"], "text_sha256": abi["text_sha256"],
                "archive_sha256": abi["archive_sha256"], "compiler_sha256": self.build["compiler_sha256"],
                "build_report_sha256": C.digest(raw),
            }
            version, suffix = "codex.hia.static-link.v1", ".link"
            if name in C.OWNED_MODULES:
                version, suffix = "codex.hia.owned-static-link.v1", ".owned.link"
                fields.update(allocator_profile=C.PROFILE,
                              owned_build_helper_sha256=self.build["owned_build_helper_sha256"],
                              owned_cargo_helper_sha256=self.build["owned_cargo_helper_sha256"],
                              owned_object_helper_sha256=self.build["owned_object_helper_sha256"])
            self.write(self.native / (name + suffix),
                       (version + "\n" + "".join(k + "=" + v + "\n" for k, v in fields.items())).encode())

    def validate(self):
        return C.validate(self.native, self.source, C.native_inventory(self.native))[-1]

    def test_valid_metadata_keeps_qualification_false(self):
        result = self.validate()
        self.assertEqual(result["compiler_generations"], ["B1", "B2", "B3"])
        self.assertEqual(result["module_count"], 3)
        self.assertFalse(result["whole_native_delivery_qualified"])
        self.assertFalse(result["behavioral_qualification_transferred"])
        self.assertFalse(result["selected_source_cli_used"])

    def test_seed_or_selected_source_route_is_rejected_even_with_rehashed_report(self):
        original = copy.deepcopy(self.build)
        for change in ({"build_mode": "seed-only"},
                       {"build_mode": "native-source-selfhost"},
                       {"native_producer_receipt_sha256": "3" * 64},
                       {"archive_backend": "native-hia-ar-v1"}):
            with self.subTest(change=change):
                self.build = {**copy.deepcopy(original), **change}
                self.commit_report_and_links()
                with self.assertRaisesRegex(ValueError, "declared native-selfhost/GNU route"):
                    self.validate()

    def test_rehashed_different_B2_bytes_do_not_pass_locked_fixed_point(self):
        self.write(self.native / "bootstrap/B2.image.bin", b"different compiler bytes")
        with self.assertRaisesRegex(ValueError, "generation receipt"):
            self.validate()

    def test_missing_B3_is_rejected(self):
        (self.native / "bootstrap/B3.image.bin").unlink()
        with self.assertRaisesRegex(ValueError, "missing native artifact"):
            self.validate()

    def test_changed_owned_receipt_is_rejected(self):
        p = self.native / (C.MODULE + ".owned.link")
        p.write_bytes(p.read_bytes().replace(b"mode=native-selfhost", b"mode=seed-only"))
        with self.assertRaisesRegex(ValueError, "canonical static receipt"):
            self.validate()

    def test_rehashed_other_compiler_input_cannot_replace_bound_source(self):
        name = "fixture_scalar"
        raw = b"hia-asm.v1 hepta.hia.program.v9 selfhost_elf\nchanged body\n"
        self.write(self.native / (name + ".input.bin"), raw)
        row = self.build["modules"][name]["compilation"]
        row.update(input_bytes=len(raw), input_sha256=C.digest(raw))
        self.write(self.native / (name + ".receipt.json"), self.wire(row))
        self.commit_report_and_links()
        with self.assertRaisesRegex(ValueError, "unchanged source"):
            self.validate()

    def test_omitted_locked_module_is_rejected(self):
        self.build["modules"].pop("fixture_scalar")
        self.commit_report_and_links()
        with self.assertRaisesRegex(ValueError, "component inventory"):
            self.validate()

    def test_changed_profile_helper_is_rejected(self):
        self.write(self.source / "owned_allocator_backend.py", b"changed admission helper")
        with self.assertRaisesRegex(ValueError, "build helper source changed"):
            self.validate()

    def test_snapshot_detects_after_inventory_artifact_change(self):
        before = C.native_inventory(self.native)
        self.write(self.native / "fixture_scalar.o", b"changed after first inventory")
        with self.assertRaisesRegex(ValueError, "changed native artifact"):
            C.validate(self.native, self.source, before)

    def test_symlink_inventory_is_rejected_without_reading_target(self):
        p = self.native / "fixture_scalar.o"
        p.unlink()
        p.symlink_to(self.base / "nonexistent-outside")
        with self.assertRaisesRegex(ValueError, "symlink"):
            C.native_inventory(self.native)

    def test_capture_is_create_only_and_only_reads_git_metadata(self):
        destination = self.base / "custody"
        before = C.native_inventory(self.native)
        with patch.object(C, "ROOT", self.source), patch.object(
                C.subprocess, "check_output",
                side_effect=[self.lock["revision"] + "\n", b""]) as read_git:
            report = C.capture(self.native, self.hepta, destination)
        self.assertTrue(report["originals_postchecked"])
        self.assertEqual(C.native_inventory(self.native), before)
        self.assertEqual(sorted(p.name for p in destination.iterdir()),
                         ["build.original.json", "custody.json", "toolchain.original.json"])
        self.assertEqual([call.args[0] for call in read_git.call_args_list], [
            ["git", "-C", str(self.hepta), "rev-parse", "HEAD"],
            ["git", "-C", str(self.hepta), "status", "--porcelain", "--untracked-files=normal"]])
        with patch.object(C, "ROOT", self.source), patch.object(
                C.subprocess, "check_output", side_effect=AssertionError("must not spawn")):
            with self.assertRaisesRegex(ValueError, "must be new"):
                C.capture(self.native, self.hepta, destination)

    def test_original_frame_only_lock_remains_supported(self):
        name = "gaussian_pairwise_forecast"
        self.lock["modules"].remove(name)
        del self.lock["entry_profiles"][name]
        del self.build["modules"][name]
        self.write(self.source / "toolchain.json", self.wire(self.lock))
        self.build["toolchain_lock_sha256"] = C.digest(self.wire(self.lock))
        (self.source / (name + ".hepta")).unlink()
        for suffix in (".o", ".input.bin", ".receipt.json", ".namespaced.o",
                       ".so", ".owned.link"):
            (self.native / (name + suffix)).unlink()
        for suffix in (".a", ".so"):
            (self.native / ("libcodex_hia_" + name + suffix)).unlink()
        self.commit_report_and_links()
        result = self.validate()
        self.assertEqual(result["module_count"], 2)
        self.assertFalse(result["whole_native_delivery_qualified"])

    def test_forecast_locked_abi_is_checked(self):
        self.lock["entry_profiles"]["gaussian_pairwise_forecast"] = "u64-pair-to-u64-v1"
        self.write(self.source / "toolchain.json", self.wire(self.lock))
        self.build["toolchain_lock_sha256"] = C.digest(self.wire(self.lock))
        self.commit_report_and_links()
        with self.assertRaisesRegex(ValueError, "allocator profile is not explicitly admitted"):
            self.validate()

    def test_forecast_saved_row_abi_is_checked(self):
        self.build["modules"]["gaussian_pairwise_forecast"]["entry_profile"] = "u64-pair-to-u64-v1"
        self.commit_report_and_links()
        with self.assertRaisesRegex(ValueError, "allocator module scope changed"):
            self.validate()

    def test_forecast_missing_or_changed_profile_is_rejected(self):
        row = self.build["modules"]["gaussian_pairwise_forecast"]
        for value in (None, "unreviewed-allocator"):
            with self.subTest(value=value):
                if value is None:
                    row.pop("allocator_profile", None)
                else:
                    row["allocator_profile"] = value
                self.commit_report_and_links()
                with self.assertRaisesRegex(ValueError, "allocator module scope changed"):
                    self.validate()

    def test_changed_forecast_owned_receipt_is_rejected(self):
        p = self.native / "gaussian_pairwise_forecast.owned.link"
        p.write_bytes(p.read_bytes().replace(b"mode=native-selfhost", b"mode=seed-only"))
        with self.assertRaisesRegex(ValueError, "canonical static receipt"):
            self.validate()

    def test_nonowned_module_cannot_claim_allocator_profile(self):
        self.build["modules"]["fixture_scalar"]["allocator_profile"] = C.PROFILE
        self.commit_report_and_links()
        with self.assertRaisesRegex(ValueError, "allocator module scope changed"):
            self.validate()

    def test_duplicate_json_key_is_not_silently_overwritten(self):
        with self.assertRaisesRegex(ValueError, "duplicate JSON key"):
            C.decode(b'{"status":"failed","status":"built"}')


if __name__ == "__main__":
    unittest.main()
