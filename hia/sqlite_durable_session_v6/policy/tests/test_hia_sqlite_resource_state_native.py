"""Real pinned-toolchain qualification of the pure policy, for the root runner.

Builds and invokes only the new HIA policy through the existing direct borrowed
byte ABI. No database, SQLite provider, product writer or remote job is used.
"""
from __future__ import annotations

import ctypes
from hashlib import sha256
import json
import os
from pathlib import Path
import platform
import tempfile
import unittest

from sqlite_resource_state_reference import oracle
from sqlite_resource_state_cases import vectors
from sqlite_resource_state_evidence import EvidenceCapture

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "examples/hia_program/sqlite_resource_state.core.hepta"
EXTENT = 4096

class ResourceStateNativeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        if platform.system() != "Linux" or platform.machine() not in ("x86_64", "AMD64"):
            raise RuntimeError("this qualification requires the existing Linux x86-64 direct native profile")
        destination = os.environ.get("HEPTA_RESOURCE_STATE_EVIDENCE")
        if not destination:
            raise RuntimeError("v3 requires a fresh HEPTA_RESOURCE_STATE_EVIDENCE directory before building")
        cls.capture = EvidenceCapture(destination)
        from hepta.hia_program import verify_program
        from hepta.hia_program_native import build_program_machine
        cls.directory = tempfile.TemporaryDirectory(prefix="hia-sqlite-resource-state-")
        cls.path = Path(cls.directory.name) / "sqlite-resource-state.so"
        cls.command_rows = []
        cls.receipt = None
        cls.addClassCleanup(cls._finish_capture_and_cleanup)
        policy_files = (
            "examples/hia_program/sqlite_resource_state.core.hepta",
            "examples/hia_program/sqlite_resource_state.contract.json",
            "tools/generate_hia_sqlite_resource_state.py",
            "docs/HIA_SQLITE_RESOURCE_STATE.md",
            "tests/sqlite_resource_state_reference.py",
            "tests/sqlite_resource_state_cases.py",
            "tests/sqlite_resource_state_core_support.py",
            "tests/test_hia_sqlite_resource_state_contract.py",
            "tests/test_hia_sqlite_resource_state_native.py",
            "tests/sqlite_resource_state_evidence.py",
        )
        for relative in policy_files:
            cls.capture.copy_file(ROOT / relative, "source/policy/" + relative)
        source_bytes = SOURCE.read_bytes()
        document = json.loads(source_bytes)
        cls.verified = verify_program(document)
        cls.capture.write("source/verified-core.canonical.json", cls.verified.canonical_bytes,
                          origin="actual verify_program result")
        cls.receipt = build_program_machine(document, cls.path, linker="ld",
            foreign_buffer_exports=(("sqlite_resource_state", EXTENT),),
            command_log=cls.command_rows)
        if SOURCE.read_bytes() != source_bytes:
            raise RuntimeError("policy source changed during the native build")
        library_bytes = cls.path.read_bytes()
        if (sha256(library_bytes).hexdigest() != cls.receipt["artifact_sha256"]
                or len(library_bytes) != cls.receipt["artifact_bytes"]):
            raise RuntimeError("actual published library differs from the raw build receipt")
        if sha256(cls.verified.canonical_bytes).hexdigest() != cls.receipt["core_sha256"]:
            raise RuntimeError("verified Core and native build receipt differ")
        cls.identity = {
            "qualification": "DIRECT_NATIVE_PURE_POLICY_ONLY_NO_SQLITE_OR_PRODUCT_WRITER",
            "source": str(SOURCE),
            "source_sha256": sha256(SOURCE.read_bytes()).hexdigest(),
            "native_image_sha256": sha256(cls.path.read_bytes()).hexdigest(),
            "byte_abi_extent": EXTENT,
            "build_receipt": cls.receipt,
        }
        cls.capture.write_json("resource-state-native-build.json", cls.identity)
        cls.capture.write_json("build/raw-build-receipt.json", cls.receipt,
                               origin="unmodified build_program_machine return value")
        cls.capture.command_log(cls.command_rows, prefix="build/after-build")
        cls.capture.loaded_hepta_sources()
        cls.capture.snapshot_directory(cls.directory.name, "output/after-build")
        cls.capture.manifest("capture-after-build.json",
            phase="actual library retained before native loading or test execution",
            original_build_succeeded=True,
            private_link_object_retained=False,
            private_link_object_boundary="The unchanged upstream build removes its inner .hia-direct directory before returning. No temporary object was reconstructed or represented as captured.")
        cls.library = ctypes.CDLL(str(cls.path))
        cls.function = cls.library.sqlite_resource_state
        cls.function.argtypes = [ctypes.c_void_p, ctypes.c_uint64] * 3
        cls.function.restype = ctypes.c_uint64

    @classmethod
    def tearDownClass(cls):
        cls.function = None
        cls.library = None
        # Registered class cleanup captures outputs on both success and setup failure.

    @classmethod
    def _finish_capture_and_cleanup(cls):
        cls.capture.snapshot_directory(cls.directory.name, "output/before-cleanup")
        cls.capture.command_log(cls.command_rows, prefix="build/before-cleanup")
        if cls.receipt is not None:
            cls.capture.write_json("build/before-cleanup/raw-build-receipt.json", cls.receipt,
                                   origin="unmodified original build receipt")
            if sha256(cls.path.read_bytes()).hexdigest() != cls.receipt["artifact_sha256"]:
                raise RuntimeError("published library changed during native test execution")
        cls.capture.manifest("capture-before-cleanup.json",
            phase="all surviving test build files retained before TemporaryDirectory.cleanup",
            original_build_succeeded=cls.receipt is not None,
            test_result_authority="The original unittest runner output; capture does not fabricate a passed status.",
            private_link_object_retained=False)
        cls.directory.cleanup()
        cls.capture.write_json("temporary-directory-cleanup.json", {
            "temporary_directory": cls.directory.name,
            "removed": not Path(cls.directory.name).exists(),
            "retained_evidence_directory": str(cls.capture.root),
        })
        cls.capture.manifest("capture-manifest.json",
            phase="capture completed and original temporary directory cleanup completed",
            original_build_succeeded=cls.receipt is not None,
            test_result_authority="Original unittest runner output",
            private_link_object_retained=False)

    def invoke(self, data, capacity):
        source = ctypes.create_string_buffer(data)
        output = (ctypes.c_ubyte * (capacity + 17))(*([0xA5] * (capacity + 17)))
        work = (ctypes.c_ubyte * 31)(*([0x5A] * 31))
        before = bytes(source)
        raw = self.function(ctypes.cast(source, ctypes.c_void_p), len(data),
                            ctypes.cast(output, ctypes.c_void_p), capacity,
                            ctypes.cast(work, ctypes.c_void_p), 31)
        self.assertEqual(bytes(source), before)
        self.assertEqual(bytes(work), bytes([0x5A] * 31))
        return raw, bytes(output)

    def test_real_native_outputs_match_independent_contract(self):
        for name, data, capacity in vectors():
            with self.subTest(name=name):
                expected, reply = oracle(data, capacity)
                raw, output = self.invoke(data, capacity)
                self.assertEqual(raw >> 32, 0, "borrowed-byte ABI refusal")
                self.assertEqual(raw & 0xFFFFFFFF, expected)
                if reply is None:
                    self.assertEqual(output, bytes([0xA5] * (capacity + 17)))
                else:
                    self.assertEqual(output[:160], reply)
                    self.assertEqual(output[160:], bytes([0xA5] * (capacity + 17 - 160)))

    def test_existing_abi_refuses_alias_and_invalid_ranges_without_writing(self):
        from sqlite_resource_state_reference import Event, State, request
        data = request(State(), Event.OPEN_REQUEST)
        shared = ctypes.create_string_buffer(data + bytes([0xA5] * 32))
        before = bytes(shared)
        pointer = ctypes.cast(shared, ctypes.c_void_p)
        raw = self.function(pointer, 200, pointer, 160, None, 0)
        self.assertEqual(raw, 4 << 32)
        self.assertEqual(bytes(shared), before)
        output = (ctypes.c_ubyte * 160)(*([0xA5] * 160))
        out = ctypes.cast(output, ctypes.c_void_p)
        self.assertEqual(self.function(None, 200, out, 160, None, 0), 2 << 32)
        self.assertEqual(self.function(pointer, EXTENT + 1, out, 160, None, 0), 1 << 32)
        self.assertEqual(bytes(output), bytes([0xA5] * 160))

    def test_zero_workspace_is_supported_by_the_real_entry(self):
        from sqlite_resource_state_reference import Event, State, request
        data = request(State(), Event.OPEN_REQUEST)
        source = ctypes.create_string_buffer(data)
        output = (ctypes.c_ubyte * 160)()
        raw = self.function(ctypes.cast(source, ctypes.c_void_p), 200,
                            ctypes.cast(output, ctypes.c_void_p), 160, None, 0)
        expected, reply = oracle(data)
        self.assertEqual(raw, expected)
        self.assertEqual(bytes(output), reply)

if __name__ == "__main__":
    unittest.main()

