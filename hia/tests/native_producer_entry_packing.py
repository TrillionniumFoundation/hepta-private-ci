"""Pure custody and error-priority tests; this file never invokes native code."""
import copy
import importlib.util
import json
from pathlib import Path
import struct
import sys
import tempfile
import time
from types import SimpleNamespace
import unittest
from unittest import mock

HIA = Path(__file__).resolve().parents[1]


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


packing = load("packing_custody_test_driver",
               HIA / "experimental/native_producer_entry_packing/execute.py")
budget = load("packing_new_budget", HIA / "native_producer_budget.py")
original = load("packing_original_budget",
                HIA / "tests/baselines/native_producer_budget_818.py")
preparation = load("packing_preparation", HIA / "native_source_preparation.py")


def producer(length):
    header = struct.pack("<16sHHIQQQIHHHHHH",
        b"\x7fELF\x02\x01\x01\0" + b"\0" * 8, 2, 62, 1, 0x4000b0, 64, 0, 0, 64, 56, 2, 0, 0, 0)
    header += struct.pack("<IIQQQQQQ", 1, 5, 0, 0x400000, 0x400000, length, length, 4096)
    header += struct.pack("<IIQQQQQQ", 0x6474e551, 6, 0, 0, 0, 0, 0, 16)
    return header + bytes((i * 73 + 19) & 255 for i in range(length - 176))


def custody_fixture():
    source, stub = producer(2097275), bytes(1024)
    total = packing.layout(source, stub)
    # These are transport bytes only, not a claim of ELF algorithm equivalence.
    data = bytes((i * 17 + 3) & 255 for i in range(total))
    invocation = {"pid": 1234, "process_start_ticks": 5678,
                  "output_bytes": total, "output_sha256": packing.sha(data), "final_offset": total}
    chunks = []
    for offset in range(0, total, packing.WINDOW):
        count = min(packing.WINDOW, total - offset)
        first = min(len(source), max(offset, 176))
        last = max(first, min(len(source), offset + count))
        raw = struct.pack("<8Q", 1, len(source), len(stub), offset, count, 0, 0, 0)
        raw += source[:176] + stub + source[first:last]
        chunks.append({"offset": offset, "written": count, "total": total, "pid": 1234,
            "process_start_ticks": 5678, "input_unchanged": True, "request_tail_guards_unchanged": True,
            "output_guards_unchanged": True, "workspace_guards_unchanged": True,
            "input_bytes": len(raw), "input_sha256": packing.sha(raw), "output_capacity": packing.CAPACITY,
            "output_buffer_sha256": packing.sha(data[offset:offset+count] + b"\xA5" * (packing.CAPACITY-count)),
            "abi_status": 0, "workspace_bytes": 0, "sha256": packing.sha(data[offset:offset+count]),
            "native_elapsed_ns": 1})
    invocation["chunks"] = chunks
    return invocation, data, source, stub


class PackingCustody(unittest.TestCase):
    def test_original_short_header_priority_and_no_dispatch(self):
        poison = SimpleNamespace(pack=lambda *args: self.fail("packing called before header admission"))
        prohibited = SimpleNamespace(run=lambda *args, **kwargs: self.fail("assembler called before admission"))
        with tempfile.TemporaryDirectory() as folder:
            for length in (0, 16, 63, 64, 119, 120, 175, 176):
                raw = bytes(length)
                observed = []
                for module in (original, budget):
                    with mock.patch.object(module, "subprocess", prohibited):
                        try:
                            kwargs = {"entry_packer": poison} if module is budget else {}
                            module.wrap(raw, Path(folder), **kwargs)
                        except (struct.error, ValueError) as error:
                            observed.append(type(error))
                self.assertEqual(observed, [struct.error, struct.error] if length < 176
                                 else [ValueError, ValueError])

    def test_frame_header_body_and_padding_boundaries(self):
        image, stub = producer(257), bytes(8)
        raw = packing.frame(image, stub, 170, 32)
        self.assertEqual(raw[:64], struct.pack("<8Q", 1, 257, 8, 170, 32, 0, 0, 0))
        self.assertEqual(raw[64:240], image[:176])
        self.assertEqual(raw[240:248], stub)
        self.assertEqual(raw[248:], image[176:202])
        self.assertEqual(packing.frame(image, stub, 257, 15)[248:], b"")
        self.assertEqual(packing.layout(image, stub), 280)

    def test_complete_three_window_custody(self):
        invocation, data, source, stub = custody_fixture()
        self.assertEqual(len(packing.validate_invocation(invocation, {}, data, source, stub)), 3)
        self.assertGreater(len(data), 2 * packing.CAPACITY)

    def test_semantic_tampering_is_rejected(self):
        invocation, data, source, stub = custody_fixture()
        mutations = [
            ("missing-window", lambda x: x["chunks"].pop()),
            ("duplicate-window", lambda x: x["chunks"].__setitem__(1, copy.deepcopy(x["chunks"][0]))),
            ("wrong-pid", lambda x: x["chunks"][1].__setitem__("pid", 4321)),
            ("wrong-frame", lambda x: x["chunks"][0].__setitem__("input_sha256", "0" * 64)),
            ("wrong-buffer-tail", lambda x: x["chunks"][0].__setitem__("output_buffer_sha256", "0" * 64)),
            ("guard", lambda x: x["chunks"][0].__setitem__("output_guards_unchanged", False)),
            ("workspace", lambda x: x["chunks"][0].__setitem__("workspace_bytes", 1)),
            ("wrong-offset", lambda x: x["chunks"][1].__setitem__("offset", 0)),
            ("wrong-total", lambda x: x.__setitem__("final_offset", len(data) - 1)),
        ]
        for label, mutate in mutations:
            altered = copy.deepcopy(invocation)
            mutate(altered)
            with self.subTest(label=label), self.assertRaises(ValueError):
                packing.validate_invocation(altered, {}, data, source, stub)
        with self.assertRaises(ValueError):
            packing.validate_invocation(invocation, {}, data[:-1], source, stub)

    def test_expired_or_expanded_deadline_never_launches(self):
        source, stub = producer(176), bytes(8)
        with mock.patch.object(packing.subprocess, "Popen", side_effect=AssertionError("child launched")):
            for deadline in (time.monotonic() - 1, time.monotonic() + 21):
                with self.assertRaises(ValueError):
                    packing.invoke(Path("/unused"), "0" * 64, source, stub, Path("/unused-output"),
                                   deadline=deadline)


class PreparationReceiptSchema(unittest.TestCase):
    """Producing-build schema fixtures only; no cold or native execution."""

    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.root = Path(self.temporary.name)
        self.hia = self.root / "source/hia"
        self.evidence = self.root / "evidence"
        self.hia.mkdir(parents=True)
        self.evidence.mkdir()
        self.mode = "native-selfhost-source-bundle-v1"
        self.naming = "native-hia-elf-name-v2"
        self.sources = {
            "producer_driver_sha256": "native_source_producer.py",
            "producer_batches_driver_sha256": "native_source_batches.py",
            "producer_budget_driver_sha256": "native_producer_budget.py",
            "producer_budget_source_sha256": "native_producer_budget.S",
            "producer_cargo_helper_sha256": "cargo_native_producer.rs",
        }
        for name in ("build.py", "tests/native_producer_admission.py", *self.sources.values()):
            (self.hia / name).parent.mkdir(parents=True, exist_ok=True)
            (self.hia / name).write_bytes((HIA / name).read_bytes() if (HIA / name).exists()
                                          else b"labelled producing-build driver fixture\n")
        self.lock = {"revision": "a" * 40, "bootstrap_sha256": "b" * 64}
        (self.hia / "toolchain.json").write_bytes(preparation.canonical(self.lock))
        self.prepared = {"identity": {"compiler_sha256": "b" * 64},
                         "selection_sha256": "c" * 64, "preparation_sha256": "d" * 64}
        self.receipt = {"status": "built", "build_mode": self.mode, "inputs_unchanged": True,
                        "compiler_sha256": "b" * 64}
        for role, key in (("selection", "config_sha256"), ("producer", "producer_sha256"),
                          ("manifest", "producer_manifest_sha256"), ("cold_report", "cold_report_sha256")):
            raw = ("labelled preparation role fixture: " + role).encode()
            path = self.evidence / preparation.ROLES[role]
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(raw)
            self.receipt[key] = preparation.sha(raw)
        for key, name in self.sources.items():
            self.receipt[key] = preparation.sha((self.hia / name).read_bytes())
        self.build = {"status": "built", "build_mode": self.mode, "compiler_fixed_point": True,
                      "toolchain": self.lock, "compiler_sha256": "b" * 64,
                      "toolchain_lock_sha256": preparation.sha((self.hia / "toolchain.json").read_bytes()),
                      "build_driver_sha256": preparation.sha((self.hia / "build.py").read_bytes())}
        imports = {"native_source_producer": SimpleNamespace(MODE=self.mode, SOURCES=self.sources),
                   "native_elf_naming_backend": SimpleNamespace(MODE=self.naming)}
        self.enterContext(mock.patch.dict(sys.modules, imports))
        self.enterContext(mock.patch.object(preparation, "HIA", self.hia))

    def admit(self, naming, schema):
        receipt = {**self.receipt, "schema": schema}
        raw = preparation.canonical(receipt)
        (self.evidence / "producing-receipt.json").write_bytes(raw)
        build = {**self.build, "object_naming": naming,
                 "native_producer_receipt_sha256": preparation.sha(raw)}
        (self.evidence / "producing-build.json").write_bytes(preparation.canonical(build))
        return preparation.producing_build(self.evidence, self.prepared)

    def test_selected_naming_v4_accepts_bound_preparation(self):
        report = self.admit(self.naming, "codex.hia.native-source-producer.v4")
        self.assertEqual(report["status"], "passed")
        self.assertEqual(report["checks"], 13)
        self.assertFalse(report["whole_native_delivery_qualified"])

    def test_selected_naming_rehashed_v3_is_rejected(self):
        with self.assertRaisesRegex(ValueError, "component producer mode, compiler or custody"):
            self.admit(self.naming, "codex.hia.native-source-producer.v3")

    def test_legacy_v2_contract_is_unchanged(self):
        self.assertEqual(self.admit("gnu-objcopy-f0", "codex.hia.native-source-producer.v2")["status"],
                         "passed")
        with self.assertRaisesRegex(ValueError, "component producer mode, compiler or custody"):
            self.admit("gnu-objcopy-f0", "codex.hia.native-source-producer.v4")

    def test_v5_routing_requires_complete_native_input_admission(self):
        def replay(directory, build):
            self.assertEqual(directory, self.evidence / "producing-native")
            self.assertEqual(build["object_naming"], self.naming)
            source = self.hia / "tests/native_producer_admission.py"
            return {source: preparation.sha(source.read_bytes())}, preparation.decode(
                (self.evidence / "producing-receipt.json").read_bytes())
        with mock.patch.object(preparation, "producer_inputs", side_effect=replay) as admission:
            report = self.admit(self.naming, "codex.hia.native-source-producer.v5")
        admission.assert_called_once()
        self.assertEqual(report["checks"], 14)
        self.assertEqual(report["checks_detail"][-1], "complete-bounded-native-source-batches")
        self.assertFalse(report["whole_native_delivery_qualified"])

    def test_v5_missing_leaf_evidence_is_not_replaced_by_top_receipt(self):
        with mock.patch.object(preparation, "producer_inputs", side_effect=FileNotFoundError("missing leaf")), \
             self.assertRaisesRegex(FileNotFoundError, "missing leaf"):
            self.admit(self.naming, "codex.hia.native-source-producer.v5")

    def test_v5_transported_receipt_must_equal_actual_producing_receipt(self):
        with mock.patch.object(preparation, "producer_inputs", return_value=({}, {"different": True})), \
             self.assertRaisesRegex(ValueError, "transported native batches differ"):
            self.admit(self.naming, "codex.hia.native-source-producer.v5")

    def test_changed_batch_driver_is_rejected_before_native_evidence_replay(self):
        (self.hia / "native_source_batches.py").write_bytes(b"changed current helper fixture")
        with mock.patch.object(preparation, "producer_inputs") as admission, \
             self.assertRaisesRegex(ValueError, "helper source differs"):
            self.admit(self.naming, "codex.hia.native-source-producer.v5")
        admission.assert_not_called()


if __name__ == "__main__":
    unittest.main()
