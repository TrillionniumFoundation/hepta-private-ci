"""Pinned Linux x86_64 temporal ABI caller; host packs bytes, HIA computes the step."""

import ctypes
import json
from pathlib import Path
import struct
import time

from build import COMPILER_SHA, REVISION, SOURCES, require, sha
from generate_source import MODULE, render


def packed_state(states):
    return b"".join(struct.pack("<ii", *state) for state in states)


def packed_workspace(ticks, parameters):
    return struct.pack("<QQ", ticks, len(parameters)) + b"".join(
        struct.pack("<Hhhh", *row) for row in parameters)


class NativeTemporal:
    """Synchronous disjoint buffers, optional original before/after call journal."""

    def __init__(self, build, trace_path=None):
        build = Path(build).resolve()
        receipt = json.loads((build / "BUILD_RESULT.json").read_bytes())
        require(receipt["status"] == "PASS" and receipt["compiler_revision"] == REVISION
                and receipt["compiler_sha256"] == COMPILER_SHA, "pinned build")
        source = Path(__file__).resolve().parent
        require(receipt["source_files"] == {name: sha(source / name) for name in SOURCES}, "frozen source")
        require((build / (MODULE + ".hepta")).read_bytes() == render().encode(), "generated HIA identity")
        library = build / receipt["library"]
        require(sha(library) == receipt["library_sha256"], "library identity")
        self.library_sha256 = receipt["library_sha256"]
        self.handle = ctypes.CDLL(str(library))
        self.function = self.handle.f0
        self.function.argtypes = [ctypes.c_void_p, ctypes.c_size_t] * 3
        self.function.restype = ctypes.c_uint64
        self.trace = Path(trace_path).open("x") if trace_path is not None else None
        self.calls = self.coordinates = self.rejections = self.native_ns = 0

    def close(self):
        if self.trace is not None:
            self.trace.close()

    def _record(self, item):
        if self.trace is not None:
            self.trace.write(json.dumps(item, sort_keys=True) + "\n")
            self.trace.flush()

    def raw_call(self, source, output, workspace, *, expect_rejection=False, label=""):
        before, guard = (source, output, workspace), b"\xa7" * 16
        buffers = [ctypes.create_string_buffer(guard + raw + guard) for raw in before]
        arguments = [value for buf, raw in zip(buffers, before, strict=True)
                     for value in (ctypes.addressof(buf) + 16, len(raw))]
        self.calls += 1
        self._record(dict(event="before", call=self.calls, label=label, rejection=expect_rejection,
                          buffers_hex=[raw.hex() for raw in before]))
        started = time.perf_counter_ns()
        status = self.function(*arguments)
        elapsed = time.perf_counter_ns() - started
        self.native_ns += elapsed
        after = tuple(bytes(buf)[16:16 + len(raw)] for buf, raw in zip(buffers, before, strict=True))
        intact = all(bytes(buf)[:16] == guard and bytes(buf)[16+len(raw):32+len(raw)] == guard
                     for buf, raw in zip(buffers, before, strict=True))
        self._record(dict(event="after", call=self.calls, status=status, guards_intact=intact,
                          buffers_hex=[raw.hex() for raw in after], elapsed_ns=elapsed))
        require(intact and after[0] == source and after[2] == workspace, "guard/input preservation")
        if expect_rejection:
            require(status == 0xFFFFFFFF and after == before, "zero-write rejection")
            self.rejections += 1
        else:
            require(status == len(output), "native step status")
            self.coordinates += len(output) // 4
        return status, after[1]

    def step(self, states, ticks, parameters, *, label=""):
        require(len(states) == len(parameters), "host packing dimensions")
        _, output = self.raw_call(packed_state(states), b"\x6d" * (8*len(states)),
                                  packed_workspace(ticks, parameters), label=label)
        return [list(pair) for pair in struct.iter_unpack("<ii", output)]
