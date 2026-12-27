"""Real u32 three-buffer application ABI with immutable per-call artifacts."""
import ctypes
import hashlib
import json
import os
from pathlib import Path
import stat
import time
from wire import FRAME_BYTES, SUCCESS, reject_overlap, verify_binding


def save(path, data):
    with Path(path).open("xb") as stream:
        stream.write(data)
        stream.flush()
        os.fsync(stream.fileno())


def save_json(path, value):
    save(path, (json.dumps(value, ensure_ascii=False, indent=2) + "\n").encode("utf-8"))


def file_identity(path):
    path = Path(path)
    before = path.lstat()
    if not stat.S_ISREG(before.st_mode) or before.st_size > 1048576:
        raise ValueError("library must be a small regular, non-symlink file")
    raw = path.read_bytes()
    after = path.lstat()
    if (before.st_dev, before.st_ino, before.st_size, before.st_mtime_ns) != (
        after.st_dev, after.st_ino, after.st_size, after.st_mtime_ns
    ):
        raise ValueError("library changed while reading")
    return {"path": str(path), "bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest(),
            "dev": after.st_dev, "ino": after.st_ino, "mtime_ns": after.st_mtime_ns}


class Native:
    def __init__(self, library, expected_sha256, calls_root):
        self.library = Path(library)
        self.identity = file_identity(self.library)
        if self.identity["sha256"] != expected_sha256:
            raise ValueError("library SHA differs from frozen build result")
        self.calls_root = Path(calls_root)
        self.calls_root.mkdir()
        self.loaded = ctypes.CDLL(str(self.library))
        self.function = self.loaded.f0
        self.function.argtypes = [ctypes.c_void_p, ctypes.c_size_t] * 3
        self.function.restype = ctypes.c_uint32
        self.attempted, self.returned = 0, 0

    def invoke(self, case_id, raw_input, *, output_capacity=FRAME_BYTES, workspace_length=0):
        verify_binding(raw_input)
        if file_identity(self.library) != self.identity:
            raise ValueError("library identity changed before dispatch")
        if not (0 <= output_capacity <= 864 and 0 <= workspace_length <= 1):
            raise ValueError("qualification buffer envelope changed")
        if not case_id or any(c not in "abcdefghijklmnopqrstuvwxyz0123456789-_" for c in case_id):
            raise ValueError("unsafe case identifier")
        case = self.calls_root / case_id
        case.mkdir()
        make = lambda size, fill: (ctypes.c_ubyte * (size + 32))(*([fill] * (size + 32)))
        source = make(len(raw_input), 0xD3)
        output = make(output_capacity, 0xA5)
        workspace = make(workspace_length, 0xC7)
        ctypes.memmove(ctypes.addressof(source) + 16, raw_input, len(raw_input))
        addresses = [ctypes.addressof(buf) + 16 for buf in (source, output, workspace)]
        reject_overlap(addresses[0], len(raw_input), addresses[1], output_capacity)
        before = [bytes(buf) for buf in (source, output, workspace)]
        for name, raw in zip(("input", "output", "workspace"), before, strict=True):
            save(case / (name + ".before.bin"), raw)
        save(case / "input.frame.bin", raw_input)
        intent = {"case_id": case_id, "library": self.identity,
                  "input_bytes": len(raw_input), "input_sha256": hashlib.sha256(raw_input).hexdigest(),
                  "output_capacity": output_capacity, "workspace_length": workspace_length,
                  "abi": "three borrowed buffers -> uint32_t",
                  "dispatch_interval_if_no_return_record": [0, 1], "call_index": self.attempted + 1,
                  "intent_monotonic_ns": time.perf_counter_ns()}
        save_json(case / "INTENT.json", intent)
        self.attempted += 1
        cpu0, wall0 = time.process_time_ns(), time.perf_counter_ns()
        returned = int(self.function(addresses[0], len(raw_input), addresses[1], output_capacity,
                                     addresses[2], workspace_length))
        wall1, cpu1 = time.perf_counter_ns(), time.process_time_ns()
        self.returned += 1
        after = [bytes(buf) for buf in (source, output, workspace)]
        for name, raw in zip(("input", "output", "workspace"), after, strict=True):
            save(case / (name + ".after.bin"), raw)
        guards = {
            "input_full_unchanged": before[0] == after[0],
            "workspace_full_unchanged": before[2] == after[2],
            "output_leading_guard_unchanged": before[1][:16] == after[1][:16],
            "output_trailing_guard_unchanged": before[1][-16:] == after[1][-16:],
            "output_tail_unchanged": (before[1][16 + FRAME_BYTES:] == after[1][16 + FRAME_BYTES:]
                                      if returned == SUCCESS else before[1] == after[1]),
        }
        try:
            identity_after = file_identity(self.library)
            identity_error = None
        except Exception as exc:
            identity_after, identity_error = None, repr(exc)
        record = {**intent, "return_confirmed": True, "return_u32": returned,
                  "native_calls": 1, "started_monotonic_ns": wall0, "returned_monotonic_ns": wall1,
                  "process_cpu_ns_around_f0": cpu1 - cpu0,
                  "wall_ns_around_f0": wall1 - wall0, "guards": guards,
                  "library_after": identity_after, "identity_error": identity_error,
                  "after_sha256": [hashlib.sha256(raw).hexdigest() for raw in after]}
        save_json(case / "RETURN.json", record)
        if not all(guards.values()) or identity_after != self.identity:
            raise RuntimeError("native guard or immutable library check failed")
        return returned, after[1][16:16 + min(output_capacity, FRAME_BYTES)], record
