"""Real Linux x86_64 ABI call. Python supplies raw observations, never estimates."""

import ctypes
import hashlib
import json
import platform
import struct
import time
from pathlib import Path


def decode_candidate(raw):
    if len(raw) != 80:
        raise ValueError("candidate payload must be exactly 80 bytes")
    version, status, lam, omg, count = struct.unpack_from("<IIHhI", raw)
    denominator = int.from_bytes(raw[16:32], "little")
    statistics = {}
    for name, offset in (("N_lambda", 32), ("N_omega", 56)):
        sign = struct.unpack_from("<q", raw, offset)[0]
        magnitude = int.from_bytes(raw[offset + 8 : offset + 24], "little")
        if sign not in (-1, 0, 1) or (sign == 0) != (magnitude == 0):
            raise ValueError("noncanonical signed magnitude")
        statistics[name] = str(sign * magnitude)
    if (
        (version, status) != (1, 1)
        or not 64 <= lam <= 512
        or not -768 <= omg <= 768
        or count > 512
        or denominator == 0
    ):
        raise ValueError("candidate header or denominator")
    return dict(
        version=version,
        status=status,
        coefficients=[lam, omg],
        count=count,
        D=str(denominator),
        **statistics,
    )


class NativeWideLeastSquares:
    """Disjoint owned buffers with full raw adjacent-canary journaling."""

    def __init__(self, library, expected_sha256, trace_path=None):
        library = Path(library).resolve()
        if platform.system() != "Linux" or platform.machine() != "x86_64":
            raise ValueError("this frozen native profile is Linux x86_64")
        if hashlib.sha256(library.read_bytes()).hexdigest() != expected_sha256:
            raise ValueError("native library identity")
        self.library_sha256 = expected_sha256
        self.library = library
        self.handle = ctypes.CDLL(str(library))
        self.function = self.handle.f0
        self.function.argtypes = [ctypes.c_void_p, ctypes.c_size_t] * 3
        self.function.restype = ctypes.c_uint64
        self.trace = Path(trace_path).open("x") if trace_path is not None else None
        self.calls = self.native_ns = 0

    def close(self):
        if self.trace is not None:
            self.trace.close()

    def _record(self, item):
        if self.trace is not None:
            self.trace.write(json.dumps(item, sort_keys=True, allow_nan=False) + "\n")
            self.trace.flush()

    def call(self, source, workspace, output=b"\xa5" * 80, *, label=""):
        before = (source, output, workspace)
        if any(type(raw) is not bytes for raw in before):
            raise TypeError("raw immutable bytes required")
        guards = [(bytes([0x90 + i]) * 16, bytes([0xD0 + i]) * 16) for i in range(3)]
        buffers = [
            ctypes.create_string_buffer(left + raw + right, len(raw) + 32)
            for raw, (left, right) in zip(before, guards, strict=True)
        ]
        arguments = [
            value
            for buffer, raw in zip(buffers, before, strict=True)
            for value in (ctypes.addressof(buffer) + 16, len(raw))
        ]
        self.calls += 1
        pre = dict(
            event="before",
            call=self.calls,
            label=label,
            buffers_hex=[raw.hex() for raw in before],
            guards_hex=[[left.hex(), right.hex()] for left, right in guards],
        )
        self._record(pre)
        started = time.perf_counter_ns()
        status = int(self.function(*arguments))
        elapsed = time.perf_counter_ns() - started
        self.native_ns += elapsed
        memory = [bytes(buffer) for buffer in buffers]
        after = tuple(
            raw[16 : 16 + len(initial)]
            for raw, initial in zip(memory, before, strict=True)
        )
        after_guards = [
            (raw[:16], raw[16 + len(initial) :])
            for raw, initial in zip(memory, before, strict=True)
        ]
        post = dict(
            event="after",
            call=self.calls,
            label=label,
            status=status,
            buffers_hex=[raw.hex() for raw in after],
            guards_hex=[[left.hex(), right.hex()] for left, right in after_guards],
            native_ns=elapsed,
        )
        self._record(post)
        if after_guards != guards or after[0] != source or after[2] != workspace:
            raise ArithmeticError("native input or adjacent guard bytes changed")
        if status not in (0, 80, 0xFFFFFFFF):
            raise ArithmeticError("native status outside ABI")
        if status in (0, 0xFFFFFFFF) and after != before:
            raise ArithmeticError("HOLD/reject must preserve every byte")
        result = dict(status=status, before=pre, after=post)
        if status == 80:
            result["candidate"] = decode_candidate(after[1])
        return result
