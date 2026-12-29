"""Owned-buffer runner for the explicitly selected HIA byte ABI.

The host only encodes requests and records results. Forward dynamics, credit,
loss and parameter updates execute in the selected native artifact.
"""
from __future__ import annotations

import ctypes
import fcntl
import hashlib
import os
import struct
import time
from pathlib import Path


class NativeLearner:
    def __init__(self, artifact: Path, expected_sha256: str | None = None):
        binary = artifact.read_bytes()
        self.sha256 = hashlib.sha256(binary).hexdigest()
        if expected_sha256 is not None and self.sha256 != expected_sha256:
            raise ValueError("native artifact digest mismatch")
        if not binary.startswith(b"\x7fELF"):
            raise ValueError("expected the selected ELF artifact")
        self.fd = os.memfd_create("cell-temporal-credit", os.MFD_ALLOW_SEALING)
        try:
            view = memoryview(binary)
            while view:
                written = os.write(self.fd, view)
                if written <= 0:
                    raise OSError("short native artifact write")
                view = view[written:]
            # Linux UAPI values, also for Python builds that omit the names.
            seals = 0x0008 | 0x0004 | 0x0002 | 0x0001
            fcntl.fcntl(self.fd, getattr(fcntl, "F_ADD_SEALS", 1033), seals)
            if fcntl.fcntl(self.fd, getattr(fcntl, "F_GET_SEALS", 1034)) != seals:
                raise RuntimeError("native artifact sealing failed")
            self.library = ctypes.CDLL(f"/proc/self/fd/{self.fd}")
            self.function = self.library.learn_episode
            self.function.argtypes = [ctypes.c_void_p, ctypes.c_uint64, ctypes.c_void_p, ctypes.c_uint64]
            self.function.restype = ctypes.c_uint64
        except BaseException:
            os.close(self.fd)
            raise

    def call_bytes(self, request: bytes) -> tuple[bytes, dict]:
        source = (ctypes.c_ubyte * len(request)).from_buffer_copy(request)
        destination = (ctypes.c_ubyte * 112)(*([0xA5] * 112))
        cpu_start = time.process_time_ns()
        wall_start = time.perf_counter_ns()
        status = self.function(source, len(request), destination, 112)
        wall_ns = time.perf_counter_ns() - wall_start
        cpu_ns = time.process_time_ns() - cpu_start
        if status != 0:
            raise RuntimeError(f"HIA call refused with packed status {status}")
        if bytes(source) != request:
            raise RuntimeError("native call modified a read-only input")
        return bytes(destination), {"cpu_ns": cpu_ns, "wall_ns": wall_ns}

    def call(self, mode: int, eta: int, weights: list[int], rows: list) -> tuple[tuple[int, ...], dict]:
        words = [1, len(rows), mode, eta, *weights]
        words.extend(value for row in rows for value in row)
        request = struct.pack("<" + "q" * len(words), *words)
        result, costs = self.call_bytes(request)
        return struct.unpack("<14q", result), costs

    def close(self) -> None:
        if self.fd >= 0:
            os.close(self.fd)
            self.fd = -1

