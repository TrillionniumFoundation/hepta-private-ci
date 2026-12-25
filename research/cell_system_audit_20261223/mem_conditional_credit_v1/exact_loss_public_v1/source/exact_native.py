"""Bounded real exact-loss transport. No library is opened at import."""
import hashlib
import json
import os
from pathlib import Path
import stat
import time
from exact_wire import reject_overlap

def save(path, data):
    path = Path(path)
    with path.open("xb") as stream:
        stream.write(data)
        stream.flush()
        os.fsync(stream.fileno())
    fd = os.open(path.parent, os.O_RDONLY | os.O_DIRECTORY)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)


def save_json(path, value):
    save(path, (json.dumps(value, ensure_ascii=False, indent=2) + "\n").encode())


def library_identity(path):
    path = Path(path)
    before = path.lstat()
    if not stat.S_ISREG(before.st_mode) or before.st_nlink != 1 or before.st_size > 1048576:
        raise ValueError("bounded single-link regular library required")
    data = path.read_bytes()
    after = path.lstat()
    fields = lambda s: (s.st_dev, s.st_ino, s.st_size, s.st_mtime_ns, s.st_ctime_ns)
    if fields(before) != fields(after):
        raise ValueError("library changed during identity read")
    return {"path": str(path), "bytes": len(data), "sha256": hashlib.sha256(data).hexdigest(),
            "dev": after.st_dev, "ino": after.st_ino, "mtime_ns": after.st_mtime_ns,
            "ctime_ns": after.st_ctime_ns}


class ExactLossNativeV1:
    def __init__(self, library, expected_sha256, calls_root):
        import ctypes
        self.ctypes = ctypes
        self.library = Path(library)
        self.identity = library_identity(self.library)
        if self.identity["sha256"] != expected_sha256:
            raise ValueError("frozen library identity differs")
        self.calls_root = Path(calls_root)
        self.calls_root.mkdir()
        self.loaded = ctypes.CDLL(str(self.library))
        self.function = self.loaded.f0
        self.function.argtypes = [ctypes.c_void_p, ctypes.c_size_t] * 3
        self.function.restype = ctypes.c_uint32
        self.begun = 0
        self.returned = 0

    def invoke(self, row, original_deadline_ns):
        c = self.ctypes
        raw = row["raw"]
        capacity, work_length = row["output_capacity"], row["workspace_length"]
        case_id = row["case_id"]
        if (type(original_deadline_ns) is not int or original_deadline_ns <= 0
            or type(raw) is not bytes or len(raw) != 192
            or type(capacity) is not int or capacity != 192
            or type(work_length) is not int or work_length != 0
            or not case_id or any(x not in "abcdefghijklmnopqrstuvwxyz0123456789-" for x in case_id)):
            raise ValueError("outside fixed raw-Core qualification envelope")
        if self.begun >= 14:
            raise ValueError("fixed fourteen-call ceiling")
        if library_identity(self.library) != self.identity:
            raise ValueError("library changed before dispatch")
        case = self.calls_root / case_id
        case.mkdir()
        make = lambda n, fill: (c.c_ubyte * (n + 32))(*([fill] * (n + 32)))
        buffers = [make(len(raw), 0xd3), make(capacity, 0xa5), make(work_length, 0xc7)]
        c.memmove(c.addressof(buffers[0]) + 16, raw, len(raw))
        addresses = [c.addressof(buf) + 16 for buf in buffers]
        lengths = [len(raw), capacity, work_length]
        for i, j in ((0, 1), (0, 2), (1, 2)):
            reject_overlap(addresses[i], lengths[i], addresses[j], lengths[j])
        before = [bytes(buf) for buf in buffers]
        for name, data in zip(("input", "output", "workspace"), before, strict=True):
            save(case / (name + ".before.bin"), data)
        save(case / "input.frame.bin", raw)
        begin = {"case_id": case_id, "index": self.begun + 1, "library": self.identity,
                 "input_bytes": len(raw), "input_sha256": hashlib.sha256(raw).hexdigest(),
                 "output_capacity": capacity, "workspace_length": work_length,
                 "abi": "(readbuf,mutbuf,mutbuf)->uint32_t",
                 "monotonic_ns_before_dispatch": time.monotonic_ns(),
                 "original_child_deadline_monotonic_ns": original_deadline_ns,
                 "dispatch_interval_if_no_return": [0, 1]}
        save_json(case / "BEGIN.json", begin)
        self.begun += 1
        cpu0, wall0 = time.process_time_ns(), time.monotonic_ns()
        if wall0 >= original_deadline_ns:
            raise TimeoutError("original deadline after durable BEGIN; no f0 and no replay")
        status = int(self.function(addresses[0], lengths[0], addresses[1], lengths[1],
                                   addresses[2], lengths[2]))
        wall1, cpu1 = time.monotonic_ns(), time.process_time_ns()
        self.returned += 1
        after = [bytes(buf) for buf in buffers]
        for name, data in zip(("input", "output", "workspace"), after, strict=True):
            save(case / (name + ".after.bin"), data)
        try:
            identity_after, identity_error = library_identity(self.library), None
        except Exception as error:
            identity_after, identity_error = None, repr(error)
        guards = {
            "input": before[0] == after[0], "workspace": before[2] == after[2],
            "output_prefix_guard": before[1][:16] == after[1][:16],
            "output_suffix_guard": before[1][-16:] == after[1][-16:],
            "output_tail_or_rejection": (
                before[1][208:] == after[1][208:] if status == 192 else before[1] == after[1]),
        }
        returned = {**begin, "return_confirmed": True, "status_u32": status,
                    "native_calls": 1, "call_started_monotonic_ns": wall0,
                    "call_returned_monotonic_ns": wall1,
                    "wall_ns_around_f0": wall1 - wall0, "process_cpu_ns_around_f0": cpu1 - cpu0,
                    "guards": guards, "library_after": identity_after,
                    "identity_error": identity_error,
                    "after_sha256": [hashlib.sha256(x).hexdigest() for x in after]}
        save_json(case / "RETURN.json", returned)
        if not all(guards.values()) or identity_after != self.identity:
            raise RuntimeError("actual guard/library check failed; original return retained")
        return status, before, after, returned
