"""Explicitly load a frozen direct-HIA ELF; never substitute the reference."""

import base64
import ctypes
import hashlib
import json
import os
from pathlib import Path
import platform
import sys
import tempfile
import time

from .journal import DurableJournal, require
from . import reference


RESEARCH = "research/hcsn_joint_execution_20261230/hia_numeric/"
TOOLS = "tools/hcsn/hia_joint_numeric_20261230/"
BINDING = RESEARCH + "NATIVE_BINDING.json"
FREEZE = RESEARCH + "RUN_FREEZE.json"
EXPORTS = ("joint9_dot", "joint9_step")
SOURCE_PATHS = tuple(TOOLS + name for name in
    ("core_source.py", "reference.py", "journal.py", "native.py", "qualify.py", "freeze.py", "joint9.core.json")) + tuple(RESEARCH + name for name in
    ("PROTOCOL.json", "CORE_CONTRACT.json", "SEMANTICS.zh.md"))
BUILD_PATHS = tuple(RESEARCH + name for name in
    ("ADMITTED_CORE.json", "BUILD_EVIDENCE.json", "joint9.so.base64"))


def digest(data):
    return hashlib.sha256(data).hexdigest()


def retained(root, item):
    path = Path(item["path"])
    require(not path.is_absolute() and ".." not in path.parts, "unsafe retained path")
    require(str(path).startswith((TOOLS, RESEARCH)), "unexpected retained namespace")
    raw = (root / path).read_bytes()
    require(len(raw) == item["bytes"] and digest(raw) == item["sha256"],
            "retained artifact identity differs: " + str(path))
    return raw


class NativeJoint:
    def __init__(self, root, journal, freeze_sha256):
        self.counts = {"load_attempts": 1, "load_completed": 0,
                       "call_attempts": 0, "call_completed": 0,
                       "reference_step_attempts": 0, "reference_step_completed": 0,
                       "reference_dot_attempts": 0, "reference_dot_completed": 0}
        self.native_ns = []
        require(isinstance(journal, DurableJournal), "durable journal required")
        self.journal = journal
        require(sys.flags.optimize == 0, "qualification requires non-optimized Python")
        require(platform.system() == "Linux" and platform.machine() == "x86_64"
                and sys.byteorder == "little" and ctypes.sizeof(ctypes.c_void_p) == 8
                and ctypes.sizeof(ctypes.c_size_t) == 8 and ctypes.sizeof(ctypes.c_long) == 8,
                "native artifact requires Linux x86-64 LP64 little endian")
        root = Path(root)
        frozen = (root / FREEZE).read_bytes()
        require(digest(frozen) == freeze_sha256, "external run-freeze identity differs")
        freeze = json.loads(frozen)
        require(freeze["schema"] == "hepta.hcsn.hia-joint9-run-freeze.v1"
                and freeze["status"] == "NATIVE_RUN_FROZEN", "native run is not frozen")
        paths = [item["path"] for item in freeze["files"]]
        required = set(SOURCE_PATHS + BUILD_PATHS + (BINDING, RESEARCH + "SOURCE_FREEZE.json"))
        require(len(paths) == len(set(paths)) and set(paths) == required, "frozen file closure differs")
        for item in freeze["files"]:
            retained(root, item)
        bound = json.loads((root / BINDING).read_bytes())
        require(bound["schema"] == "hepta.hcsn.hia-joint9-native-binding.v1", "binding schema differs")
        require(bound["max_buffer_bytes"] == 1024 and tuple(bound["exports"]) == EXPORTS,
                "borrowed-buffer contract differs")
        for key, path in (("core_source", TOOLS + "joint9.core.json"),
                          ("admitted_core", BUILD_PATHS[0]), ("build_evidence", BUILD_PATHS[1]),
                          ("encoded_elf", BUILD_PATHS[2])):
            require(bound[key]["path"] == path, "binding path differs")
        raw_source = retained(root, bound["core_source"])
        admitted = retained(root, bound["admitted_core"])
        require(json.loads(raw_source)["schema"] == "hepta.hia.program.v9"
                and json.loads(admitted)["schema"] == "hepta.hia.program.v9", "Core schema differs")
        require(json.loads(raw_source) == json.loads(admitted), "admitted Core graph differs from frozen source")
        build = json.loads(retained(root, bound["build_evidence"]))
        evidence = build["native_build"]
        require(evidence["core_sha256"] == digest(admitted), "admitted Core build binding differs")
        require(evidence["ok"] is True and evidence["kind"] == "shared", "native build failed")
        require(evidence["profile"] == "hepta.hia.program.direct-linux-x86_64-borrowed-bytes.v1"
                and evidence["target"] == "x86_64-unknown-linux-gnu", "native profile differs")
        claims = evidence["claims"]
        require(claims["direct_machine_code"] is True and claims["standalone_core_reverified"] is True,
                "direct standalone HIA generation required")
        for key in ("c_codegen_used", "rust_codegen_used", "llvm_codegen_used", "llvm_ir_used",
                    "assembler_used", "fallback_used"):
            require(claims[key] is False, "alternative code generation is not HIA qualification")
        require(tuple(sorted(evidence["exports"])) == EXPORTS
                and sorted(evidence["foreign_buffer_exports"]) == [[name, 1024] for name in EXPORTS],
                "actual native export contract differs")
        inventory = evidence["binary_inventory"]
        require(inventory["format"] == "ELF64" and inventory["kind"] == "ET_DYN"
                and inventory["machine"] == 62 and tuple(sorted(inventory["dynamic_exports"])) == EXPORTS,
                "native binary ABI inventory differs")
        require(inventory["unresolved_imports"] == ["abort"], "unexpected native import")
        require(set(evidence["function_frames"]) == set(EXPORTS)
                and all(type(n) is int and 0 < n <= 65536 for n in evidence["function_frames"].values()),
                "actual native stack frame differs")
        encoded = retained(root, bound["encoded_elf"])
        elf = base64.b64decode(encoded.decode("ascii").strip(), validate=True)
        require(len(elf) == bound["native"]["bytes"] == evidence["artifact_bytes"]
                and digest(elf) == bound["native"]["sha256"] == evidence["artifact_sha256"],
                "native ELF identity differs")
        self.identity = {"backend": "direct-hia-linux-x86_64-borrowed-bytes",
                         "elf_sha256": digest(elf), "source_core_sha256": digest(raw_source),
                         "admitted_core_sha256": digest(admitted), "run_freeze_sha256": freeze_sha256}
        self._temporary = tempfile.TemporaryDirectory(prefix="hcsn-joint9-hia-")
        library_path = Path(self._temporary.name) / "joint9.so"
        library_path.write_bytes(elf)
        self._library = ctypes.CDLL(str(library_path), mode=os.RTLD_LOCAL | os.RTLD_NOW)
        self.functions = {name: getattr(self._library, name) for name in EXPORTS}
        for function in self.functions.values():
            function.argtypes = [ctypes.c_void_p, ctypes.c_size_t]
            function.restype = ctypes.c_uint64
        self.counts["load_completed"] += 1
        self._closed = False

    def call_bytes(self, name, allocation, offset, claimed_length, label):
        require(not self._closed, "native wrapper is closed")
        require(name in EXPORTS, "unknown native entrypoint")
        require(type(allocation) is bytearray and 1 <= len(allocation) <= 2048,
                "exclusive owned allocation of 1..2048 bytes required")
        require(type(offset) is int and 0 <= offset < len(allocation), "invalid pointer offset")
        require(type(claimed_length) is int and 0 <= claimed_length <= len(allocation) - offset,
                "claimed live span must fit allocation")
        require(isinstance(label, str) and 0 < len(label) <= 160, "bounded call label required")
        before = bytes(allocation)
        view = (ctypes.c_ubyte * len(allocation)).from_buffer(allocation)
        index = self.journal.begin({"label": label, "function": name,
            "allocated_bytes": len(allocation), "pointer_offset": offset,
            "claimed_length": claimed_length, "before_hex": before.hex(),
            "before_sha256": digest(before)})
        self.counts["call_attempts"] += 1
        started = time.perf_counter_ns()
        returned = int(self.functions[name](ctypes.cast(ctypes.byref(view, offset), ctypes.c_void_p),
                                            claimed_length))
        elapsed = time.perf_counter_ns() - started
        self.counts["call_completed"] += 1
        after = bytes(allocation)
        outcome = {"raw_return_word": str(returned), "abi_error": returned >> 32,
                   "program_return": returned & 0xffffffff if returned >> 32 == 0 else None,
                   "after_hex": after.hex(), "after_sha256": digest(after),
                   "native_call_with_ctypes_ns": elapsed}
        self.journal.finish(index, outcome)
        self.native_ns.append(elapsed)
        return {"index": index, "before": before, "after": after, **outcome}

    def step(self, p, kernel, label):
        require(len(kernel) == 9 and all(len(row) == 9 for row in kernel), "9 by 9 kernel required")
        matrix = tuple(value for row in kernel for value in row)
        buffer = reference.encode_step(p, matrix)
        self.counts["reference_step_attempts"] += 1
        expected = reference.expected_step_bytes(buffer, p, matrix)
        self.counts["reference_step_completed"] += 1
        record = self.call_bytes("joint9_step", buffer, 0, 872, label)
        require(record["raw_return_word"] == "0" and record["after"] == expected,
                "native matrix step differs from independent full-buffer specification")
        decoded = reference.decode_step(buffer)
        return {"numerators": decoded["numerators"], "rounded": decoded["probability"],
                "remainder": decoded["residual"]}

    def dot(self, p, payoff, label):
        buffer = reference.encode_dot(p, payoff)
        self.counts["reference_dot_attempts"] += 1
        expected = reference.expected_dot_bytes(buffer, p, payoff)
        self.counts["reference_dot_completed"] += 1
        record = self.call_bytes("joint9_dot", buffer, 0, 152, label)
        require(record["raw_return_word"] == "0" and record["after"] == expected,
                "native dot differs from independent full-buffer specification")
        return int.from_bytes(buffer[144:152], "little")

    def close(self):
        self._closed = True
        self._temporary.cleanup()
