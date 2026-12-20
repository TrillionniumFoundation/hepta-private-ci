"""Transport only; retain every attempted native frame including its canaries."""

import ctypes
import json
import os
import struct
import time


class NativeTrace:
    def __init__(self, library, trace):
        self.library = ctypes.CDLL(str(library))
        self.function = self.library.f0
        self.function.argtypes = [ctypes.c_void_p, ctypes.c_size_t] * 3
        self.function.restype = ctypes.c_uint64
        self.trace = trace
        self.attempts = self.returns = self.native_ns = 0
        self.accepted_status = self.validated_frames = 0

    def step(self, states, ticks, damping, rotation, case, step):
        source = b"".join(struct.pack("<ii", *row) for row in states)
        workspace = struct.pack("<QQ", ticks, len(states)) + b"".join(
            struct.pack("<Hhhh", damping, rotation, 0, 0) for _ in states
        )
        payloads = [source, b"\x6d" * len(source), workspace]
        guard = b"\xa7" * 16
        originals = [guard + raw + guard for raw in payloads]
        buffers = [ctypes.create_string_buffer(raw, len(raw)) for raw in originals]
        args = [
            item
            for buffer, raw in zip(buffers, payloads, strict=True)
            for item in (ctypes.addressof(buffer) + 16, len(raw))
        ]
        record = {
            "case": case,
            "step": step,
            "call_index": self.attempts,
            "payload_lengths": [len(raw) for raw in payloads],
            "before_hex": [raw.hex() for raw in originals],
        }
        self.trace.write(
            json.dumps({**record, "phase": "dispatch_intent"}, sort_keys=True) + "\n"
        )
        self.trace.flush()
        os.fsync(self.trace.fileno())
        self.attempts += 1
        started = time.perf_counter_ns()
        try:
            record["status"] = self.function(*args)
            self.returns += 1
            self.accepted_status += int(record["status"] == len(source))
        except BaseException as error:
            record["error"] = f"{type(error).__name__}: {error}"
            raise
        finally:
            record["native_ns"] = time.perf_counter_ns() - started
            self.native_ns += record["native_ns"]
            after = [bytes(buffer) for buffer in buffers]
            record["after_hex"] = [raw.hex() for raw in after]
            record["phase"] = "completion"
            record["abi_checks_passed"] = (
                record.get("status") == len(source)
                and after[0] == originals[0]
                and after[2] == originals[2]
                and all(raw[:16] == guard and raw[-16:] == guard for raw in after)
            )
            self.validated_frames += int(record["abi_checks_passed"])
            self.trace.write(json.dumps(record, sort_keys=True) + "\n")
            self.trace.flush()
            os.fsync(self.trace.fileno())
        if not record["abi_checks_passed"]:
            raise ValueError("native output, immutable inputs or canary differs")
        return [list(row) for row in struct.iter_unpack("<ii", after[1][16:-16])]
