"""Actual retained ELF calls from a sealed copy of the verified bytes.

This is a normal Linux/SysV/ctypes caller, not an extension of the HIA proof
to Python, NumPy, the operating system, or physical floating-point dynamics.
"""
import ctypes
import fcntl
import hashlib
import os
from pathlib import Path
import platform
import struct
import time
from linux_uapi import checked_seal_constants

ELF_SHA = "d9b37062138dd78386e7f3983b18e1a0b6f4a8992ceea401a18d38dc6512ea68"
ELF_BYTES = 13720


class FrozenNativeActor:
    def __init__(self, path):
        if platform.system() != "Linux" or platform.machine() != "x86_64":
            raise ValueError("The retained ELF requires Linux x86_64")
        if (ctypes.sizeof(ctypes.c_void_p), ctypes.sizeof(ctypes.c_uint8),
                ctypes.sizeof(ctypes.c_uint32)) != (8, 1, 4):
            raise ValueError("The scalar ABI differs")
        if os.environ.get("LD_PRELOAD") or os.environ.get("LD_AUDIT"):
            raise ValueError("Loader interposition is outside this execution profile")
        raw = Path(path).read_bytes()
        if len(raw) != ELF_BYTES or hashlib.sha256(raw).hexdigest() != ELF_SHA:
            raise ValueError("The previously qualified native artifact differs")
        if raw[:6] != b"\x7fELF\x02\x01" or struct.unpack_from("<H", raw, 18)[0] != 62:
            raise ValueError("Unexpected ELF class, byte order, or architecture")
        uapi = checked_seal_constants()
        self._fd = os.memfd_create("hepta-floor-cap40-v2", os.MFD_CLOEXEC | os.MFD_ALLOW_SEALING)
        try:
            with os.fdopen(os.dup(self._fd), "wb") as stream:
                stream.write(raw)
                stream.flush()
            seals = (uapi["F_SEAL_WRITE"] | uapi["F_SEAL_GROW"] |
                     uapi["F_SEAL_SHRINK"] | uapi["F_SEAL_SEAL"])
            fcntl.fcntl(self._fd, uapi["F_ADD_SEALS"], seals)
            if fcntl.fcntl(self._fd, uapi["F_GET_SEALS"]) != seals:
                raise ValueError("The immutable ELF copy was not sealed")
            self._library = ctypes.CDLL(f"/proc/self/fd/{self._fd}",
                                       mode=os.RTLD_NOW | os.RTLD_LOCAL)
            self._function = self._library.floor_actor
            self._function.argtypes = [ctypes.c_uint8]
            self._function.restype = ctypes.c_uint32
        except BaseException:
            os.close(self._fd)
            self._fd = None
            raise
        self.calls = []
        self.started = 0
        self.closed = False
        self.receipt = {"sha256": ELF_SHA, "bytes": ELF_BYTES, "symbol": "floor_actor",
            "signature": "ctypes.c_uint8 -> ctypes.c_uint32", "sealed_memfd": True,
            "seals": seals, "fallback_used": False, "native_calls_started": 0,
            "native_calls_completed": 0, "linux_uapi_seal_constants": uapi}

    def call(self, code):
        if self.closed or type(code) is not int or not 0 <= code <= 255:
            raise ValueError("An open native actor and an exact u8 integer are required")
        self.started += 1
        self.receipt["native_calls_started"] = self.started
        started = time.perf_counter_ns()
        word = int(self._function(code))
        elapsed = time.perf_counter_ns() - started
        row = {"call_index": len(self.calls), "input_code": code, "returned_word": word,
               "ffi_wall_ns": elapsed, "actual_function_returned": True}
        self.calls.append(row)
        self.receipt["native_calls_completed"] = len(self.calls)
        return dict(row)

    def close(self):
        if not self.closed:
            os.close(self._fd)
            self._fd = None
            self.closed = True

    def __enter__(self):
        return self

    def __exit__(self, *_):
        self.close()
