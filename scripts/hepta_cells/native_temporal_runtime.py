"""Pinned synchronous transport for the HIA backward-Euler Q24 ABI.

The host packs bytes and checks the returned frame. HIA performs the time
products, driven rotation solve and rounding. This Linux x86_64 profile loads
a trusted build by its complete file identity.
"""

import ctypes
import hashlib
import struct
import time
from pathlib import Path

from .component_types import CellError, _hex

STATE_SCALE = 1 << 24
ABI = "hepta.hia.temporal-be-q24.v1"


class NativeTemporalRuntime:
    def __init__(self, library, expected_sha256):
        _hex(expected_sha256)
        path = Path(library).resolve(strict=True)
        if not path.is_file() or not 1 <= path.stat().st_size <= 8 * 1024 * 1024:
            raise CellError("native temporal artifact exceeds its file bound")
        if hashlib.sha256(path.read_bytes()).hexdigest() != expected_sha256:
            raise CellError("native temporal library differs from its pinned build")
        self.library_sha256 = expected_sha256
        self.library = ctypes.CDLL(str(path))
        self.function = self.library.f0
        self.function.argtypes = [ctypes.c_void_p, ctypes.c_size_t] * 3
        self.function.restype = ctypes.c_uint64
        self.calls = 0
        self.native_ns = 0

    def step(self, states, ticks, parameters):
        if (
            type(states) is not list
            or type(parameters) is not list
            or not 1 <= len(states) <= 512
            or len(states) != len(parameters)
            or type(ticks) is not int
            or not 0 <= ticks <= 512
        ):
            raise CellError("native temporal frame dimensions or time are invalid")
        for state, row in zip(states, parameters, strict=True):
            if (
                type(state) is not list
                or len(state) != 2
                or any(type(x) is not int or abs(x) > 8 * STATE_SCALE for x in state)
                or sum(x * x for x in state) > (8 * STATE_SCALE) ** 2
                or type(row) is not tuple
                or len(row) != 4
                or any(type(x) is not int for x in row)
                or not 64 <= row[0] <= 512
                or not -768 <= row[1] <= 768
                or any(not -4096 <= x <= 4096 for x in row[2:])
            ):
                raise CellError("native temporal state or coefficient is out of range")
        source = b"".join(struct.pack("<ii", *state) for state in states)
        workspace = struct.pack("<QQ", ticks, len(states)) + b"".join(
            struct.pack("<Hhhh", *row) for row in parameters
        )
        originals = (source, b"\x6d" * len(source), workspace)
        guard = b"\xa7" * 16
        buffers = [
            ctypes.create_string_buffer(guard + raw + guard) for raw in originals
        ]
        arguments = [
            value
            for buffer, raw in zip(buffers, originals, strict=True)
            for value in (ctypes.addressof(buffer) + 16, len(raw))
        ]
        self.calls += 1
        started = time.perf_counter_ns()
        status = self.function(*arguments)
        self.native_ns += time.perf_counter_ns() - started
        after = [
            bytes(buffer)[16 : 16 + len(raw)]
            for buffer, raw in zip(buffers, originals, strict=True)
        ]
        if (
            any(
                bytes(buffer)[:16] != guard
                or bytes(buffer)[16 + len(raw) : 32 + len(raw)] != guard
                for buffer, raw in zip(buffers, originals, strict=True)
            )
            or after[0] != source
            or after[2] != workspace
        ):
            raise CellError("native temporal call changed an input or buffer boundary")
        if status != len(source):
            raise CellError("native temporal call rejected its admitted frame")
        result = [list(row) for row in struct.iter_unpack("<ii", after[1])]
        if any(sum(x * x for x in row) > (8 * STATE_SCALE) ** 2 for row in result):
            raise CellError("native temporal output exceeds the state profile")
        if ticks == 0 and after[1] != source:
            raise CellError("zero elapsed time changed the native state")
        return result
