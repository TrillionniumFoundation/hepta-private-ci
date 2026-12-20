"""Actual native boundary and independent signed/Fraction arithmetic helpers."""

import ctypes
from fractions import Fraction as F
import json
import struct
import time

from build import COMPILER_SHA, DEPENDENCIES, REVISION, require, sha

Q = 4096
S = Q * Q
INVALID = 0xFFFFFFFF
MODULE = "temporal_diag_q24_state_step"


def packed(values, code="i"):
    values = list(values)
    return struct.pack("<" + code * len(values), *values)


def clamp(value, bound):
    return max(-bound, min(bound, value))


def integer_oracle(a, b, state, inputs, scale=S, mode=0):
    if mode == 1:
        return [0] * len(a)
    return [
        clamp((x * h + y * u + Q // 2) // Q, scale)
        for x, y, h, u in zip(a, b, state, inputs, strict=True)
    ]


def half_up(value):
    shifted = value + F(1, 2)
    return shifted.numerator // shifted.denominator


class Native:
    def __init__(self, library, expected_sha, output, scale=S, label="Q24"):
        require(scale in (Q, S), "one of two fixed numeric profiles")
        require(sha(library) == expected_sha, "library identity before loading")
        self.scale, self.code = scale, "i" if scale == S else "h"
        self.item_bytes = struct.calcsize(self.code)
        self.handle = ctypes.CDLL(str(library.resolve()))
        self.function = self.handle.f0
        self.function.argtypes = [ctypes.c_void_p, ctypes.c_size_t] * 3
        self.function.restype = ctypes.c_uint64
        self.trace = (output / ("NATIVE_" + label + "_CALLS.jsonl")).open("x")
        self.calls, self.successes, self.coordinates = 0, 0, 0
        self.modes = {"step": 0, "reset": 0}
        self.rejections, self.groups = [], {}

    def event(self, value):
        self.trace.write(json.dumps(value, sort_keys=True, allow_nan=False) + "\n")
        self.trace.flush()

    def call(self, name, source, output, workspace, reject=False):
        before, guard = (source, output, workspace), b"\xa7" * 16
        buffers = [ctypes.create_string_buffer(guard + raw + guard) for raw in before]
        arguments = [
            value
            for buf, raw in zip(buffers, before, strict=True)
            for value in (ctypes.addressof(buf) + 16, len(raw))
        ]
        self.calls += 1
        self.event(
            {
                "event": "before",
                "ordinal": self.calls,
                "case": name,
                "expect_rejection": reject,
                "payloads_hex": [x.hex() for x in before],
                "guard_hex": guard.hex(),
            }
        )
        started = time.perf_counter_ns()
        status = self.function(*arguments)
        elapsed = time.perf_counter_ns() - started
        after, guards = [], []
        for buf, raw in zip(buffers, before, strict=True):
            actual = bytes(buf)
            after.append(actual[16 : 16 + len(raw)])
            guards.append(
                [actual[:16].hex(), actual[16 + len(raw) : 32 + len(raw)].hex()]
            )
        self.event(
            {
                "event": "after",
                "ordinal": self.calls,
                "case": name,
                "status": status,
                "payloads_hex": [x.hex() for x in after],
                "guards_hex": guards,
                "elapsed_nanoseconds": elapsed,
            }
        )
        require(all(x == [guard.hex(), guard.hex()] for x in guards), "guards: " + name)
        require(after[0] == source and after[2] == workspace, "input mutation: " + name)
        group = name.split("/")[0]
        self.groups[group] = self.groups.get(group, 0) + 1
        if reject:
            require(status == INVALID and tuple(after) == before, "rejection: " + name)
            self.rejections.append(name)
        else:
            require(status == len(output), "success status: " + name)
            self.successes += 1
            self.coordinates += len(output) // self.item_bytes
            mode = struct.unpack_from("<Q", workspace)[0]
            self.modes["reset" if mode == 1 else "step"] += 1
        return after[1]

    def step(self, name, a, b, state, inputs, mode=0):
        width = len(a)
        require(1 <= width <= 1024 and mode in (0, 1), "fixture header")
        require(len(b) == len(state) == len(inputs) == width, "fixture shape")
        require(all(abs(x) < Q for x in a), "fixture a domain")
        require(all(abs(x) <= Q for x in b), "fixture b domain")
        require(
            all(abs(x) <= self.scale for x in [*state, *inputs]), "fixture state domain"
        )
        raw = self.call(
            name,
            packed([*a, *b], "h"),
            b"\x6d" * (self.item_bytes * width),
            struct.pack("<QQ", mode, width) + packed([*state, *inputs], self.code),
        )
        actual = list(struct.unpack("<" + self.code * width, raw))
        require(
            actual == integer_oracle(a, b, state, inputs, self.scale, mode),
            "direct signed integer oracle: " + name,
        )
        require(all(abs(x) <= self.scale for x in actual), "state invariance: " + name)
        return actual

    def summary(self):
        return {
            "native_calls_attempted": self.calls,
            "success_calls": self.successes,
            "rejection_calls": len(self.rejections),
            "successful_coordinates": self.coordinates,
            "modes": self.modes,
            "groups": self.groups,
            "rejections": self.rejections,
            "state_scale": self.scale,
            "state_item_bytes": self.item_bytes,
        }


def reference_step(a, b, state, inputs, real_inputs, previous, bounds, scale=S):
    reference, next_bounds, errors = [], [], []
    for x, y, actual, q, u, old, bound in zip(
        a, b, state, inputs, real_inputs, previous, bounds, strict=True
    ):
        expected = clamp(F(x, Q) * old + F(y, Q) * u, F(1))
        next_bound = (
            F(abs(x), Q) * bound + F(abs(y), Q) * abs(F(q, scale) - u) + F(1, 2 * scale)
        )
        error = abs(F(actual, scale) - expected)
        require(error <= next_bound, "finite-time exact reference error")
        reference.append(expected)
        next_bounds.append(next_bound)
        errors.append(error)
    return reference, next_bounds, errors


def snapshot(step, state, reference, errors, bounds):
    return {
        "step": step,
        "actual_q24_state": state,
        "reference": list(map(str, reference)),
        "errors": list(map(str, errors)),
        "bounds": list(map(str, bounds)),
    }


def verify_build(args, frozen):
    result_path = args.build / "BUILD_RESULT.json"
    record = json.loads(result_path.read_bytes())
    require(record["schema"] == "hepta.hia-diagonal-q24-build.v1", "build schema")
    require(record["status"] == "PASS", "successful original build")
    require(record["compiler_revision"] == REVISION, "compiler revision")
    require(record["compiler_sha256"] == COMPILER_SHA, "compiler image")
    require(record["freeze_sha256"] == sha(args.freeze), "build freeze")
    require(record["source_files"] == frozen["files"], "built source inventory")
    require(record["dependencies"] == DEPENDENCIES, "built dependency inventory")
    require(len(record["modules"]) == 1, "one new module")
    module = record["modules"][0]
    require(module["name"] == MODULE, "built module")
    require(
        module["source_sha256"] == frozen["files"][MODULE + ".hepta"], "module source"
    )
    require(module["library"] == "lib" + MODULE + ".so", "canonical library name")
    library = args.build / module["library"]
    require(library.stat().st_size == module["library_bytes"], "library size")
    require(sha(library) == module["library_sha256"], "built library")
    return library, module["library_sha256"], sha(result_path)


def verify_g(args):
    paths = {
        "g_generator_sha256": args.g_generator,
        "g_library_sha256": args.g_build / "libtemporal_diag_q12_step.so",
        "g_build_result_sha256": args.g_build / "BUILD_RESULT.json",
        "g_freeze_sha256": args.g_freeze,
    }
    for name, path in paths.items():
        require(sha(path) == DEPENDENCIES[name], "original G identity: " + name)
    original = json.loads(paths["g_build_result_sha256"].read_bytes())
    frozen = json.loads(args.g_freeze.read_bytes())
    require(original["status"] == "PASS", "original G build status")
    require(
        original["freeze_sha256"] == DEPENDENCIES["g_freeze_sha256"], "G source link"
    )
    require(original["source_files"] == frozen["files"], "G source inventory")
    (module,) = original["modules"]
    require(
        module["library_sha256"] == DEPENDENCIES["g_library_sha256"], "G library link"
    )
    require(original["compiler_sha256"] == COMPILER_SHA, "G compiler image link")
    return paths["g_library_sha256"]
