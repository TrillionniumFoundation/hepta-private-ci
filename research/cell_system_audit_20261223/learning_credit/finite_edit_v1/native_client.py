"""Read-only use of the previously frozen, real B3 eligibility library."""

from collections import Counter
import ctypes
import hashlib
import json
from pathlib import Path
import shutil
import struct
import time

Q = 16777216
B = 67108864


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def require(condition, message):
    if not condition:
        raise ValueError(message)


class Kernel:
    def __init__(self, source, build, reference, trace, call_budget):
        self.source, self.build, self.reference, self.trace = source, build, reference, trace
        require(type(call_budget) is int and 0 < call_budget <= 1024, "finite native call budget")
        self.call_budget = call_budget
        self.library_path = build / reference["library"]
        self.calls = Counter()
        self.call_wall_ns = Counter()
        self.identity_checks = self.identity_wall_ns = 0
        self.guard_identity()
        receipt = json.loads((build / "BUILD_RESULT.json").read_bytes())
        require(receipt["status"] == "PASS" and receipt["source_files"] == reference["source_files"], "kernel source receipt")
        require(receipt["compiler_sha256"] == reference["compiler_sha256"]
                and receipt["compiler_revision"] == reference["compiler_revision"], "original B3 identity")
        self.library = ctypes.CDLL(str(self.library_path.resolve()))
        self.function = self.library.f0
        self.function.argtypes = [ctypes.c_void_p, ctypes.c_size_t] * 3
        self.function.restype = ctypes.c_uint32

    def guard_identity(self):
        start = time.perf_counter_ns()
        require(sha(self.build / "BUILD_RESULT.json") == self.reference["build_result_sha256"], "kernel build changed; stop")
        require(sha(self.library_path) == self.reference["library_sha256"], "native bytes changed; stop")
        for name, expected in self.reference["source_files"].items():
            require(sha(self.source / name) == expected, f"frozen kernel source changed: {name}; stop")
        self.identity_checks += 1
        self.identity_wall_ns += time.perf_counter_ns() - start

    def snapshot(self, destination):
        self.guard_identity()
        destination.mkdir(exist_ok=False)
        (destination / "source").mkdir()
        for name, expected in self.reference["source_files"].items():
            target = destination / "source" / name
            shutil.copyfile(self.source / name, target)
            require(sha(target) == expected, "kernel snapshot mismatch")
        for origin in (self.library_path, self.build / "BUILD_RESULT.json"):
            shutil.copyfile(origin, destination / origin.name)
            require(sha(origin) == sha(destination / origin.name), "native artifact snapshot mismatch")
        self.guard_identity()

    def step(self, phase, label, values):
        require(phase in ("baseline", "candidate", "witness"), "native call phase")
        require(sum(self.calls.values()) < self.call_budget, "native call budget exhausted")
        source = struct.pack("<16Q", 1, *(value + B for value in values))
        originals, guard = (source, b"\x6d" * 64, b""), b"\xa7" * 16
        buffers = [ctypes.create_string_buffer(guard + value + guard) for value in originals]
        arguments = [x for buffer, value in zip(buffers, originals, strict=True)
                     for x in (ctypes.addressof(buffer) + 16, len(value))]
        call = sum(self.calls.values()) + 1
        self.trace.write(json.dumps(dict(phase="before", group=phase, label=label, call=call,
                                        source=source.hex(), output=originals[1].hex(), workspace="")) + "\n")
        self.trace.flush()
        self.calls[phase] += 1
        start = time.perf_counter_ns()
        status = self.function(*arguments)
        elapsed = time.perf_counter_ns() - start
        self.call_wall_ns[phase] += elapsed
        after = [bytes(buffer)[16:16 + len(value)] for buffer, value in zip(buffers, originals, strict=True)]
        guards = all(bytes(buffer)[:16] == guard and bytes(buffer)[16 + len(value):32 + len(value)] == guard
                     for buffer, value in zip(buffers, originals, strict=True))
        unchanged = after[0] == source and after[2] == b""
        self.trace.write(json.dumps(dict(phase="after", group=phase, label=label, call=call, status=status,
                                        output=after[1].hex(), inputs_unchanged=unchanged,
                                        guards_unchanged=guards, ctypes_call_wall_ns=elapsed)) + "\n")
        self.trace.flush()
        require(status == 64 and guards and unchanged, "native return or frame guard failure")
        result = tuple(value - B for value in struct.unpack("<8Q", after[1]))
        require(all(abs(value) <= B for value in result), "native output domain")
        return result
