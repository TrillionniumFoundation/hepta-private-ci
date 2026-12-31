"""Bounded synthetic Q32 writes through the previously published HIA ELF.

No library is loaded until NativePair is explicitly constructed. This module
never opens a real checkpoint and never evaluates the numerical oracle.
"""

import base64
import ctypes
import hashlib
import os
import platform
import sys
import tempfile
import time
from pathlib import Path


ELF_SHA256 = "88336b8b505219feb498f0f7d08d9eefd6e9f7a19a922a0957571bc4ca0055cd"
ELF_BYTES = 13720
ENCODED_SHA256 = "97007cbb2c20abeae5a815646d19ea37add10311ec85e863031dc80c68fac887"
ENCODED_PATH = "research/hcsn_free_boundary_flow_20261230/hia_pair_edit_v1/pair_edit.so.base64"
BUILD_PATH = "research/hcsn_free_boundary_flow_20261230/hia_pair_edit_v1/BUILD_EVIDENCE.json"
BUILD_SHA256 = "f41b6af48a1317897ec80cf9395ac0cd7bc64ae61dfa5d4bdab16e75af26dadd"


class NativePair:
    """Own one library and synchronous, exclusively owned byte buffers.

    The wrapper returns uint64: upper 32 bits report ABI failures; the low
    32 bits contain the Core u32 result only when the upper bits are zero.
    """

    def __init__(self, root):
        self.counts = {"load_attempts": 1, "load_completed": 0,
                       "call_attempts": 0, "call_completed": 0}
        self.call_records = []
        if not (platform.system() == "Linux" and platform.machine() == "x86_64"
                and sys.byteorder == "little" and ctypes.sizeof(ctypes.c_void_p) == 8
                and ctypes.sizeof(ctypes.c_size_t) == 8):
            raise RuntimeError("Retained HIA ELF requires Linux x86-64 LP64 little endian")
        root = Path(root)
        encoded = (root / ENCODED_PATH).read_bytes()
        build = (root / BUILD_PATH).read_bytes()
        if hashlib.sha256(encoded).hexdigest() != ENCODED_SHA256:
            raise ValueError("Encoded ELF identity differs")
        if hashlib.sha256(build).hexdigest() != BUILD_SHA256:
            raise ValueError("Build evidence identity differs")
        raw = base64.b64decode(encoded.decode("ascii").strip(), validate=True)
        if len(raw) != ELF_BYTES or hashlib.sha256(raw).hexdigest() != ELF_SHA256:
            raise ValueError("ELF identity differs")
        self._temporary = tempfile.TemporaryDirectory(prefix="hcsn-drift-pair-")
        library_path = Path(self._temporary.name) / "pair_edit.so"
        library_path.write_bytes(raw)
        self._library = ctypes.CDLL(str(library_path), mode=os.RTLD_LOCAL | os.RTLD_NOW)
        self._function = self._library.replace_pair
        self._function.argtypes = [ctypes.c_void_p, ctypes.c_size_t,
                                   ctypes.c_uint64, ctypes.c_uint64,
                                   ctypes.c_uint64, ctypes.c_uint64]
        self._function.restype = ctypes.c_uint64
        self.counts["load_completed"] += 1

    def close(self):
        self._temporary.cleanup()

    def call(self, buffer, claimed_length, expected, replacement, label):
        """Retain complete allocated bytes before and after one native call."""
        self.counts["call_attempts"] += 1
        if not isinstance(buffer, bytearray) or not 1 <= len(buffer) <= 64:
            raise ValueError("A live owned bytearray of 1..64 bytes is required")
        if type(claimed_length) is not int or not 0 <= claimed_length <= len(buffer):
            raise ValueError("Claimed span must fit the allocation")
        if not isinstance(label, str) or not label:
            raise ValueError("A nonempty label is required")
        for pair in (expected, replacement):
            if not isinstance(pair, (tuple, list)) or len(pair) != 2:
                raise ValueError("Two scalar words are required")
            if any(type(v) is not int or not 0 <= v < 2**64 for v in pair):
                raise ValueError("Scalar words must be u64 integers")
        before = bytes(buffer)
        allocation = (ctypes.c_ubyte * len(buffer)).from_buffer(buffer)
        started = time.perf_counter_ns()
        returned = int(self._function(ctypes.cast(allocation, ctypes.c_void_p),
                                     claimed_length, expected[0], expected[1],
                                     replacement[0], replacement[1]))
        elapsed = time.perf_counter_ns() - started
        after = bytes(buffer)
        self.counts["call_completed"] += 1
        record = {
            "label": label, "allocated_bytes": len(buffer),
            "claimed_length": claimed_length,
            "expected_u64": [str(v) for v in expected],
            "replacement_u64": [str(v) for v in replacement],
            "raw_return_word": str(returned), "abi_error": returned >> 32,
            "program_return": returned & (2**32 - 1) if returned >> 32 == 0 else None,
            "before_hex": before.hex(), "after_hex": after.hex(),
            "before_sha256": hashlib.sha256(before).hexdigest(),
            "after_sha256": hashlib.sha256(after).hexdigest(),
            "native_call_with_ctypes_ns": elapsed,
        }
        self.call_records.append(record)
        return record
