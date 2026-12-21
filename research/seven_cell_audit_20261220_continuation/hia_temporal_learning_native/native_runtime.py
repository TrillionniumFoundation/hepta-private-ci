"""Owned native buffer calls. Python packs bytes; HIA computes forward and VJP."""

import ctypes
import json
from pathlib import Path
import platform
import struct
import time

from build import COMPILER_SHA, REVISION, SOURCES, require, sha
from generate_source import F_SHA, MODULE, forward_emitter_path, pinned, render


class NativeKernel:
    def __init__(self, build, source, module, sources, generated, trace_path):
        build, source = Path(build).resolve(), Path(source).resolve()
        receipt = json.loads((build / "BUILD_RESULT.json").read_bytes())
        require(platform.system() == "Linux" and platform.machine() == "x86_64", "native target")
        require(receipt["status"] == "PASS" and receipt["compiler_revision"] == REVISION
                and receipt["compiler_sha256"] == COMPILER_SHA, "pinned build")
        require(receipt["source_files"] == {name: sha(source / name) for name in sources}, "frozen source")
        require((build / (module + ".hepta")).read_bytes() == generated.encode(), "generated HIA identity")
        library = build / receipt["library"]
        require(sha(library) == receipt["library_sha256"], "library identity")
        self.library_sha256 = receipt["library_sha256"]
        self.handle = ctypes.CDLL(str(library))
        self.function = self.handle.f0
        self.function.argtypes = [ctypes.c_void_p, ctypes.c_size_t] * 3
        self.function.restype = ctypes.c_uint32
        self.trace = Path(trace_path).open("x")
        self.calls = self.rows = self.rejections = self.native_ns = 0

    def close(self):
        self.trace.close()

    def raw_call(self, source, output, workspace, *, expect_rejection=False, label=""):
        before = (source, output, workspace)
        guards = [(bytes([0x90+i])*16, bytes([0xd0+i])*16) for i in range(3)]
        buffers = [ctypes.create_string_buffer(left + raw + right, len(raw) + 32)
                   for raw, (left, right) in zip(before, guards, strict=True)]
        arguments = [value for buf, raw in zip(buffers, before, strict=True)
                     for value in (ctypes.addressof(buf) + 16, len(raw))]
        self.calls += 1

        def record(event, data, border, **extra):
            self.trace.write(json.dumps(dict(event=event, call=self.calls, label=label,
                buffers_hex=[raw.hex() for raw in data], guards_hex=[[a.hex(), b.hex()] for a, b in border],
                **extra), sort_keys=True, allow_nan=False) + "\n")
            self.trace.flush()

        record("before", before, guards, expect_rejection=expect_rejection)
        started = time.perf_counter_ns()
        status = self.function(*arguments)
        elapsed = time.perf_counter_ns() - started
        self.native_ns += elapsed
        memory = [bytes(buf) for buf in buffers]
        after = tuple(raw[16:16 + len(initial)] for raw, initial in zip(memory, before, strict=True))
        borders = [(raw[:16], raw[16 + len(initial):]) for raw, initial in zip(memory, before, strict=True)]
        record("after", after, borders, status=status, native_ns=elapsed)
        require(borders == guards and after[0] == source and after[2] == workspace, "input/guard preservation")
        if expect_rejection:
            require(status == 0xffffffff and after == before, "zero-write rejection")
            self.rejections += 1
        else:
            require(status == len(output), "native return status")
        return after[1]


class NativeBackward(NativeKernel):
    def __init__(self, build, trace_path):
        super().__init__(build, Path(__file__).parent, MODULE, SOURCES, render(), trace_path)

    def vjp(self, rows, ticks, parameters, *, label=""):
        require(len(rows) == len(parameters), "host packing dimensions")
        source = b"".join(struct.pack("<iiii", *row) for row in rows)
        workspace = struct.pack("<QQ", ticks, len(rows)) + b"".join(struct.pack("<Hh", *p) for p in parameters)
        output = self.raw_call(source, b"\x6d"*(24*len(rows)), workspace, label=label)
        self.rows += len(rows)
        return [list(row) for row in struct.iter_unpack("<iiiiii", output)]


class NativeForward(NativeKernel):
    def __init__(self, build, trace_path):
        source = forward_emitter_path().parent
        generated = pinned(forward_emitter_path(), F_SHA)["render"]()
        super().__init__(build, source, "temporal_be_q24",
                         ("generate_source.py", "build.py", "native_runtime.py", "CONTRACT.md"), generated, trace_path)

    def step(self, states, ticks, parameters, *, label=""):
        require(len(states) == len(parameters), "host packing dimensions")
        source = b"".join(struct.pack("<ii", *row) for row in states)
        workspace = struct.pack("<QQ", ticks, len(states)) + b"".join(struct.pack("<Hhhh", *p) for p in parameters)
        output = self.raw_call(source, b"\x6d"*(8*len(states)), workspace, label=label)
        self.rows += len(states)
        return [list(row) for row in struct.iter_unpack("<ii", output)]
