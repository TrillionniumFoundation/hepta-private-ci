"""Owned-child finite HIA execution only; never a reference evaluator.
Do not invoke before Root admits the complete producer/runtime and built ELF.
"""
from __future__ import annotations
import ctypes
import hashlib
import json
import os
from pathlib import Path
import stat
import sys
import time

ENTRY = "ndu_actor_q24_row_v1"
ROW_BYTES, PARAM_BYTES, OUT_BYTES, COUNT = 6432, 25632, 40, 240
WORK_SECONDS = 50.0
STDOUT_CAP = 1048576


def need(ok, message):
    if not ok:
        raise ValueError(message)


def pin(data):
    return {"bytes": len(data), "sha256": hashlib.sha256(data).hexdigest()}


def metadata(s):
    return [s.st_dev, s.st_ino, s.st_mode, s.st_uid, s.st_gid, s.st_nlink,
            s.st_size, str(s.st_mtime_ns), str(s.st_ctime_ns)]


def read_pinned(spec, cap, keep_fd=False):
    need(type(spec) is dict and set(spec) == {"path", "bytes", "sha256"},
         "whole input file specification")
    path = Path(spec["path"])
    need(path.is_absolute(), "absolute admitted input path")
    before = path.lstat()
    need(stat.S_ISREG(before.st_mode) and 0 < before.st_size <= cap,
         "bounded ordinary input")
    fd = os.open(path, os.O_RDONLY | os.O_CLOEXEC | os.O_NOFOLLOW | os.O_NONBLOCK)
    retained = False
    try:
        need(metadata(os.fstat(fd)) == metadata(before), "open input identity")
        parts, remaining = [], before.st_size
        while remaining:
            block = os.read(fd, min(65536, remaining))
            need(bool(block), "whole original input read")
            parts.append(block)
            remaining -= len(block)
        need(os.read(fd, 1) == b"", "exact input end")
        need(metadata(os.fstat(fd)) == metadata(before) == metadata(path.lstat()),
             "unchanged input identity")
        data = b"".join(parts)
        need(pin(data) == {"bytes": spec["bytes"], "sha256": spec["sha256"]},
             "whole original input pin")
        retained = keep_fd
        return data, metadata(before), fd if keep_fd else None
    finally:
        if not retained:
            os.close(fd)


def guarded(data):
    initial = b"\xa5" * 16 + data + b"\xa5" * 16
    allocation = (ctypes.c_ubyte * len(initial)).from_buffer_copy(initial)
    return allocation, initial, ctypes.cast(ctypes.byref(allocation, 16), ctypes.c_void_p)


def run(config):
    begin, written = time.monotonic(), 0
    fd = None
    counts = {"native_attempts": 0, "native_returns": 0, "target_load_attempts": 0,
              "target_load_returns": 0}
    phase = "input_admission"

    def tick():
        need(time.monotonic() - begin < WORK_SECONDS, "fixed child work deadline")

    def emit(value):
        nonlocal written
        raw = (json.dumps(value, sort_keys=True, separators=(",", ":"),
                          ensure_ascii=True, allow_nan=False) + "\n").encode("ascii")
        need(len(raw) <= 16384 and written + len(raw) <= STDOUT_CAP,
             "bounded complete child stdout")
        sys.stdout.buffer.write(raw)
        sys.stdout.buffer.flush()
        written += len(raw)

    try:
        need(type(config) is dict and set(config) == {"schema", "elf", "parameters", "rows"}
             and config["schema"] == "hepta.hia.actor-native-inputs.v1", "fixed child config")
        need(sys.platform == "linux" and os.uname().machine in {"x86_64", "amd64"}
             and sys.byteorder == "little"
             and ctypes.sizeof(ctypes.c_void_p) == ctypes.sizeof(ctypes.c_uint64) == 8,
             "actual Linux x86-64 pointer/word ABI")
        params, pm, _ = read_pinned(config["parameters"], PARAM_BYTES)
        rows, rm, _ = read_pinned(config["rows"], ROW_BYTES * COUNT)
        elf, em, fd = read_pinned(config["elf"], 64 * 1024 * 1024, True)
        need(len(params) == PARAM_BYTES and len(rows) == ROW_BYTES * COUNT,
             "exact frozen 240-row and four-column inputs")
        from hepta.elf_shared_abi import inspect_owned_shared_elf
        inventory = inspect_owned_shared_elf(elf, (ENTRY,))
        tick()
        counts["target_load_attempts"] = 1
        phase = "target_load"
        emit({"kind": "start", "schema": "hepta.hia.actor-native-stream.v1",
              "parameters": pin(params), "rows": pin(rows), "elf": pin(elf),
              "input_metadata": {"parameters": pm, "rows": rm, "elf": em},
              "entry": ENTRY, "fixed_count": COUNT, "work_seconds": WORK_SECONDS,
              "inventory": inventory, "target_load_attempts": 1})
        # The kept, fully hashed descriptor binds the actual loader input.
        library = ctypes.CDLL("/proc/self/fd/" + str(fd), mode=os.RTLD_LOCAL | os.RTLD_NOW)
        counts["target_load_returns"] = 1
        function = getattr(library, ENTRY)
        function.argtypes = [ctypes.c_void_p, ctypes.c_uint64] * 3
        function.restype = ctypes.c_uint64
        emit({"kind": "loaded", "target_load_returns": 1, "entry": ENTRY})
        parameter_memory, parameter_initial, parameter_pointer = guarded(params)
        phase = "fixed_native_rows"
        for index in range(COUNT):
            tick()
            row = rows[index * ROW_BYTES:(index + 1) * ROW_BYTES]
            row_memory, row_initial, row_pointer = guarded(row)
            output_memory, output_initial, output_pointer = guarded(b"\xa5" * OUT_BYTES)
            counts["native_attempts"] += 1
            emit({"kind": "attempt", "index": index, "input": pin(row),
                  "parameters": pin(params)})
            status = int(function(row_pointer, ROW_BYTES, parameter_pointer, PARAM_BYTES,
                                  output_pointer, OUT_BYTES))
            counts["native_returns"] += 1
            raw = bytes(output_memory)[16:16 + OUT_BYTES]
            input_same = bytes(row_memory) == row_initial
            parameter_same = bytes(parameter_memory) == parameter_initial
            output_guard_same = (bytes(output_memory)[:16] == output_initial[:16]
                                 and bytes(output_memory)[-16:] == output_initial[-16:])
            emit({"kind": "return", "index": index, "input": pin(row),
                  "parameters": pin(params), "status_word": str(status),
                  "output_hex": raw.hex(), "input_unchanged": input_same,
                  "parameters_unchanged": parameter_same,
                  "output_guards_unchanged": output_guard_same})
            need(status == 0 and input_same and parameter_same and output_guard_same,
                 "native status or observed caller allocation preservation")
        phase = "inputs_after"
        for name, old_data, old_meta in (
                ("parameters", params, pm), ("rows", rows, rm), ("elf", elf, em)):
            tick()
            data, after, _ = read_pinned(config[name], max(len(old_data), 1))
            need(data == old_data and after == old_meta, "whole immutable input after")
        need(metadata(os.fstat(fd)) == em, "original kept ELF descriptor unchanged")
        phase = "complete"
        tick()
        emit({"kind": "summary", "schema": "hepta.hia.actor-native-summary.v1",
              "complete": True, **counts, "fixed_count": COUNT,
              "caller_buffers_held_alive": True, "all_input_files_unchanged": True,
              "wall_seconds": time.monotonic() - begin,
              "reference_evaluator_calls": 0, "fits": 0, "encoder_forwards": 0,
              "teacher_calls": 0, "flow_calls": 0,
              "old_181_proof_applies": False,
              "backend_refinement_proved": False})
        return 0
    except BaseException as error:
        emit({"kind": "failure", "complete": False, "phase": phase, **counts,
              "first_error": {"type": type(error).__name__, "message": str(error)[:2000]},
              "wall_seconds": time.monotonic() - begin})
        return 1
    finally:
        if fd is not None:
            os.close(fd)


def main():
    # The approved outer passes the exact pinned small config bytes on stdin.
    # It must also bind every configured input path to its actual manifest.
    raw = sys.stdin.buffer.read(16385)
    need(len(raw) <= 16384, "fixed configuration stdin cap")
    config = json.loads(raw)
    return run(config)


if __name__ == "__main__":
    raise SystemExit(main())
