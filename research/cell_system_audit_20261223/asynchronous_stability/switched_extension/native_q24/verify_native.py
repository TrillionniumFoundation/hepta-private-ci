"""Actual compiled HIA calls checked against independent whole-frame semantics."""

import argparse
import ctypes
from fractions import Fraction as F
import hashlib
import itertools
import json
from pathlib import Path
import random
import struct
import time
import traceback

from build import COMPILER_SHA, SOURCES, require, sha, write
from generate_source import MODULE, render
from reference import Q, REJECT, transition


class Native:
    def __init__(self, build, trace):
        receipt = json.loads((build / "BUILD_RESULT.json").read_bytes())
        source = Path(__file__).resolve().parent
        require(receipt["status"] == "PASS" and receipt["compiler_sha256"] == COMPILER_SHA, "real B3 build")
        require(receipt["source_files"] == {name: sha(source / name) for name in SOURCES}, "frozen inputs")
        require((source / (MODULE + ".hepta")).read_bytes() == render().encode(), "source identity")
        library = build / receipt["library"]
        require(sha(library) == receipt["library_sha256"], "library identity")
        self.library = ctypes.CDLL(str(library.resolve()))
        self.function = self.library.f0
        self.function.argtypes = [ctypes.c_void_p, ctypes.c_size_t] * 3
        self.function.restype = ctypes.c_uint32
        self.calls = self.rejections = self.native_ns = 0
        self.trace, self.library_sha256 = trace, receipt["library_sha256"]

    def invoke(self, label, source, output, workspace):
        expected, expected_output = transition(source, output, workspace)
        originals, guard = (source, output, workspace), b"\xa7" * 16
        buffers = [ctypes.create_string_buffer(guard + raw + guard) for raw in originals]
        args = [value for buffer, raw in zip(buffers, originals, strict=True)
                for value in (ctypes.addressof(buffer) + 16, len(raw))]
        self.calls += 1
        self.trace.write(json.dumps({"phase": "before", "call": self.calls, "label": label,
                                    "source": source.hex(), "output": output.hex(),
                                    "workspace": workspace.hex()}) + "\n")
        self.trace.flush()
        started = time.perf_counter_ns()
        status = self.function(*args)
        elapsed = time.perf_counter_ns() - started
        self.native_ns += elapsed
        after = [bytes(buffer)[16:16 + len(raw)] for buffer, raw in zip(buffers, originals, strict=True)]
        guards = all(bytes(buffer)[:16] == guard and bytes(buffer)[16 + len(raw):32 + len(raw)] == guard
                     for buffer, raw in zip(buffers, originals, strict=True))
        self.trace.write(json.dumps({"phase": "after", "call": self.calls, "status": status,
                                    "expected_status": expected, "output": after[1].hex(),
                                    "guards_unchanged": guards,
                                    "inputs_unchanged": after[0] == source and after[2] == workspace,
                                    "native_ns": elapsed}) + "\n")
        self.trace.flush()
        require(guards and after[0] == source and after[2] == workspace, "input or guard changed")
        require((status, after[1]) == (expected, expected_output), "full-frame integer parity")
        self.rejections += status == REJECT
        return status, after[1]

    def step(self, label, operation, state):
        status, raw = self.invoke(label, struct.pack("<QQQ", operation, *state), b"\x6d" * 16, b"")
        require(status == 16, "valid step rejected")
        return struct.unpack("<QQ", raw)


def weighted(state, weights):
    return max(F(value, Q * w) for value, w in zip(state, weights))


def qualify(native):
    points = (0, 1, 2, 3, Q // 4 - 1, Q // 4, Q // 2 - 1, Q // 2, Q - 1, Q)
    for operation, x, y in itertools.product((1, 2), points, points):
        native.step("boundary-grid", operation, (x, y))
    rng = random.Random(20261223)
    for index in range(256):
        native.step(f"random-{index}", 1 + index % 2, (rng.randrange(Q + 1), rng.randrange(Q + 1)))
    valid = struct.pack("<QQQ", 1, Q // 2, Q)
    invalid = [(valid[:n], b"\x6d" * 16, b"") for n in (0, 8, 16, 23)]
    invalid += [(valid + b"x", b"\x6d" * 16, b"")]
    invalid += [(valid, b"\x6d" * n, b"") for n in (0, 15, 17)]
    invalid += [(valid, b"\x6d" * 16, b"x")]
    invalid += [(struct.pack("<QQQ", op, Q // 2, Q), b"\x6d" * 16, b"") for op in (0, 3, 2**64 - 1)]
    invalid += [(struct.pack("<QQQ", 1, x, y), b"\x6d" * 16, b"")
                for x, y in ((Q + 1, 0), (0, Q + 1), (2**64 - 1, 2**64 - 1))]
    for index, arguments in enumerate(invalid):
        status, _ = native.invoke(f"invalid-{index}", *arguments)
        require(status == REJECT, "invalid case not rejected")
    state = (Q // 2, Q)
    for k in range(64):
        state = native.step(f"two-cycle-{k}", 1 + k % 2, state)
        require(state == ((Q, Q // 2) if k % 2 == 0 else (Q // 2, Q)), "exact two-cycle")
    weights, q = ((8, 1), (1, 8)), F(3, 4)
    state = (Q // 2, Q)
    dwell = []
    for segment in range(8):
        index = segment % 2
        start = weighted(state, weights[index])
        for step in range(8):
            state = native.step(f"dwell-{segment}-{step}", index + 1, state)
            require(weighted(state, weights[index]) <= q**(step + 1) * start, "nonnegative dwell bound")
        converted = weighted(state, weights[1 - index])
        require(converted <= 8 * q**8 * start, "dwell metric transfer")
        dwell.append({"segment": segment, "state": state, "old_start": str(start), "new_end": str(converted)})
    history = {k: (Q // 2, Q) for k in range(-2, 1)}
    k, delayed = 0, []
    for segment in range(4):
        index = segment % 2
        start = max(weighted(history[s], weights[index]) for s in range(k - 2, k + 1))
        for step in range(24):
            history[k + 1] = native.step(f"delayed-dwell-{segment}-{step}", index + 1, history[k - 2])
            k += 1
            error = max(weighted(history[s], weights[index]) for s in range(k - 2, k + 1))
            require(error <= q**((step + 1) // 3) * start, "shared history-window bound")
        converted = max(weighted(history[s], weights[1 - index]) for s in range(k - 2, k + 1))
        require(converted <= 8 * q**8 * start, "shared-window metric transfer")
        delayed.append({"segment": segment, "step": k, "state": history[k],
                        "old_start": str(start), "new_end": str(converted)})
    return {"grid_cases": 200, "random_cases": 256, "rejection_cases": len(invalid),
            "cycle_calls": 64, "dwell_calls": 64, "delayed_dwell_calls": 96,
            "dwell": dwell, "shared_window_dwell": delayed}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--build", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=False)
    started = time.perf_counter_ns()
    report = {"schema": "hepta.switched-cell-q24.qualification.v1", "status": "FAIL"}
    try:
        with (args.output / "NATIVE_TRACE.jsonl").open("x") as trace:
            native = Native(args.build, trace)
            result = qualify(native)
            report.update(status="PASS", **result, native_calls=native.calls,
                          zero_write_rejections=native.rejections, native_ns=native.native_ns,
                          library_sha256=native.library_sha256,
                          scope="Finite actual HIA/Q24 parity and switching example; no owner integration, task gain, or RSI")
    except BaseException:
        report["error"] = traceback.format_exc()
        raise
    finally:
        report["wall_ns"] = time.perf_counter_ns() - started
        write(args.output / "QUALIFICATION.json", report)
        print(json.dumps({key: report[key] for key in ("status", "native_calls", "zero_write_rejections", "native_ns", "wall_ns", "error") if key in report}))


if __name__ == "__main__":
    main()
