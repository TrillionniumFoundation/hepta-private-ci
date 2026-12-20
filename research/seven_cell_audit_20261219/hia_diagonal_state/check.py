"""Qualify actual HIA diagonal state steps against independent exact arithmetic."""

import argparse
import ctypes
from datetime import datetime, timezone
from fractions import Fraction as F
import hashlib
import itertools
import json
import os
from pathlib import Path
import platform
import random
import resource
import struct
import subprocess
import sys
import time
import traceback

from build import COMPILER_SHA, REVISION, require, sha, verify_source, write


Q = 4096
INVALID = 0xFFFFFFFF
MODULE = "temporal_diag_q12_step"


def packed(values):
    values = list(values)
    return struct.pack("<" + "h" * len(values), *values)


def clamp(value, bound):
    return max(-bound, min(bound, value))


def integer_oracle(a, b, state, inputs, mode=0):
    if mode == 1:
        return [0] * len(a)
    return [
        clamp((x * h + y * u + Q // 2) // Q, Q)
        for x, y, h, u in zip(a, b, state, inputs, strict=True)
    ]


def half_up(value):
    value += F(1, 2)
    return value.numerator // value.denominator


class Native:
    def __init__(self, library, expected_sha, output):
        require(sha(library) == expected_sha, "library identity before loading")
        self.handle = ctypes.CDLL(str(library.resolve()))
        self.function = self.handle.f0
        self.function.argtypes = [ctypes.c_void_p, ctypes.c_size_t] * 3
        self.function.restype = ctypes.c_uint64
        self.trace = (output / "NATIVE_CALLS.jsonl").open("x")
        self.calls = 0
        self.successes = 0
        self.coordinates = 0
        self.modes = {"step": 0, "reset": 0}
        self.rejections = []
        self.groups = {}

    def event(self, value):
        self.trace.write(json.dumps(value, sort_keys=True, allow_nan=False) + "\n")
        self.trace.flush()

    def call(self, name, source, output, workspace, reject=False):
        before = (source, output, workspace)
        guard = b"\xa7" * 16
        buffers = [ctypes.create_string_buffer(guard + raw + guard) for raw in before]
        arguments = [
            value
            for buf, raw in zip(buffers, before, strict=True)
            for value in (ctypes.addressof(buf) + 16, len(raw))
        ]
        self.calls += 1
        ordinal = self.calls
        self.event(
            {
                "event": "before",
                "ordinal": ordinal,
                "case": name,
                "expect_rejection": reject,
                "payloads_hex": [raw.hex() for raw in before],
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
                "ordinal": ordinal,
                "case": name,
                "status": status,
                "payloads_hex": [raw.hex() for raw in after],
                "guards_hex": guards,
                "elapsed_nanoseconds": elapsed,
            }
        )
        require(
            all(pair == [guard.hex(), guard.hex()] for pair in guards),
            "buffer guards: " + name,
        )
        require(after[0] == source, "source mutation: " + name)
        require(after[2] == workspace, "workspace mutation: " + name)
        group = name.split("/")[0]
        self.groups[group] = self.groups.get(group, 0) + 1
        if reject:
            require(status == INVALID and tuple(after) == before, "rejection: " + name)
            self.rejections.append(name)
        else:
            require(status == len(output), "success return: " + name)
            self.successes += 1
            self.coordinates += len(output) // 2
            mode = struct.unpack_from("<Q", workspace)[0]
            self.modes["reset" if mode == 1 else "step"] += 1
        return after[1]

    def step(self, name, a, b, state, inputs, mode=0):
        width = len(a)
        require(1 <= width <= 1024, "fixture width")
        require(len(b) == len(state) == len(inputs) == width, "fixture shape")
        require(all(abs(x) < Q for x in a), "fixture a domain")
        require(all(abs(x) <= Q for x in [*b, *state, *inputs]), "fixture value domain")
        raw = self.call(
            name,
            packed([*a, *b]),
            b"\x6d" * (2 * width),
            struct.pack("<QQ", mode, width) + packed([*state, *inputs]),
        )
        actual = list(struct.unpack("<" + "h" * width, raw))
        require(
            actual == integer_oracle(a, b, state, inputs, mode), "integer oracle: " + name
        )
        require(all(abs(x) <= Q for x in actual), "state invariance: " + name)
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
        }


def reference_step(a, b, state, inputs, real_inputs, previous, bounds):
    reference, next_bounds, errors = [], [], []
    for x, y, actual, q, u, old, bound in zip(
        a, b, state, inputs, real_inputs, previous, bounds, strict=True
    ):
        expected = clamp(F(x, Q) * old + F(y, Q) * u, F(1))
        next_bound = (
            F(abs(x), Q) * bound
            + F(abs(y), Q) * abs(F(q, Q) - u)
            + F(1, 2 * Q)
        )
        error = abs(F(actual, Q) - expected)
        require(error <= next_bound, "finite-time exact reference error")
        reference.append(expected)
        next_bounds.append(next_bound)
        errors.append(error)
    return reference, next_bounds, errors


def snapshot(step, state, reference, errors, bounds):
    return {
        "step": step,
        "actual_q12_state": state,
        "reference": list(map(str, reference)),
        "errors": list(map(str, errors)),
        "bounds": list(map(str, bounds)),
    }


def boundary_cases(native):
    records = []
    for sign in [1, -1]:
        for offset in range(0, Q, 1024):
            state = [sign * x for x in range(offset, offset + 1024)]
            native.step(
                f"residues/{sign}/{offset}", [1] * 1024, [0] * 1024, state, [0] * 1024
            )
    records.append({"case": "signed_residues", "coordinates": 2 * Q})
    values = list(
        itertools.product(
            [-4095, -2048, -1, 0, 1, 2048, 4095],
            [-4096, -1, 0, 1, 4096],
            [-4096, -2048, -1, 0, 1, 2048, 4096],
            [-4096, -1, 0, 1, 4096],
        )
    )
    require(len(values) == 1225, "complete Cartesian fixture")
    for offset in range(0, len(values), 1024):
        a, b, state, inputs = map(list, zip(*values[offset : offset + 1024], strict=True))
        native.step(f"cartesian/{offset}", a, b, state, inputs)
    records.append({"case": "cartesian_boundary", "coordinates": len(values)})
    rng = random.Random(2026121959)
    a = [rng.randint(-Q + 1, Q - 1) for _ in range(1024)]
    b = [rng.randint(-Q, Q) for _ in range(1024)]
    state = [rng.randint(-Q, Q) for _ in range(1024)]
    for step in range(2):
        inputs = [rng.randint(-Q, Q) for _ in range(1024)]
        state = native.step(f"seeded_width1024/{step}", a, b, state, inputs)
    records.append({"case": "seeded_width1024", "seed": 2026121959, "steps": 2})
    return records


def trajectory_parameters():
    return (
        [0, Q // 4, Q // 2, 3 * Q // 4, Q - 1, -3 * Q // 4],
        [Q, -Q // 2, Q // 2, Q, Q, Q // 2],
        [0, Q // 2, -Q, 1, Q // 2, -1],
    )


def input_at(step):
    return [
        ((37 * step + 17 * j) * (step + 3)) % (2 * Q + 1) - Q
        for j in range(6)
    ]


def main_trajectory(native):
    a, b, state = trajectory_parameters()
    reference = [F(x, Q) for x in state]
    bounds = [F(0)] * len(state)
    snapshots, states, inputs_all = [], [], []
    maximum_error = F(0)
    for step in range(1, 257):
        inputs = input_at(step)
        state = native.step(f"trajectory/{step}", a, b, state, inputs)
        reference, bounds, errors = reference_step(
            a, b, state, inputs, [F(x, Q) for x in inputs], reference, bounds
        )
        maximum_error = max(maximum_error, *errors)
        states.append(state)
        inputs_all.append(inputs)
        if step in [1, 2, 8, 64, 256]:
            snapshots.append(snapshot(step, state, reference, errors, bounds))
    return {
        "case": "six_coordinate_trajectory",
        "steps": 256,
        "snapshots": snapshots,
        "maximum_error": str(maximum_error),
    }, a, b, states, inputs_all


def counterexamples(native):
    records, snapshots = [], []
    a, b, state = [Q - 1], [0], [Q // 2]
    reference, bounds = [F(1, 2)], [F(0)]
    rho = F(Q - 1, Q)
    for step in range(1, 257):
        state = native.step(f"tight_bound/{step}", a, b, state, [0])
        reference, bounds, errors = reference_step(
            a, b, state, [0], [F(0)], reference, bounds
        )
        exact_error = F(1, 2) * (1 - rho**step)
        require(state == [Q // 2], "tight-bound native fixed state")
        require(errors == bounds == [exact_error], "tight geometric equality")
        if step in [1, 2, 8, 64, 256]:
            snapshots.append(snapshot(step, state, reference, errors, bounds))
    records.append({"case": "tight_bound", "steps": 256, "snapshots": snapshots})
    states = native.step(
        "distinct_fixed_states/1", [Q - 1] * 2, [0] * 2, [0, 1], [0] * 2
    )
    require(states == [0, 1], "two distinct native fixed states")
    records.append({"case": "distinct_fixed_states", "actual": states})
    a, b, state = [1 - Q] * 2, [0] * 2, [1, -1]
    reference, bounds = [F(1, Q), F(-1, Q)], [F(0)] * 2
    snapshots = []
    for step in range(1, 9):
        state = native.step(f"negative_cycle/{step}", a, b, state, [0, 0])
        require(state == [(-1) ** step, -((-1) ** step)], "negative native two-cycle")
        reference, bounds, errors = reference_step(
            a, b, state, [0, 0], [F(0), F(0)], reference, bounds
        )
        snapshots.append(snapshot(step, state, reference, errors, bounds))
    records.append({"case": "negative_cycle", "steps": 8, "snapshots": snapshots})
    for label, coefficient, initial, steps in [
        ("reset_reachable_positive", Q - 1, Q // 2, 16),
        ("reset_reachable_negative", 1 - Q, 1, 8),
    ]:
        a, b = [coefficient], [Q]
        state = native.step(label + "/reset", a, b, [Q], [Q], mode=1)
        state = native.step(label + "/initialize", a, b, state, [initial])
        require(state == [initial], "exact post-reset initialization")
        reference, bounds = [F(initial, Q)], [F(0)]
        snapshots = []
        for step in range(1, steps + 1):
            state = native.step(f"{label}/{step}", a, b, state, [0])
            reference, bounds, errors = reference_step(
                a, b, state, [0], [F(0)], reference, bounds
            )
            expected = initial if coefficient > 0 else initial * (-1) ** step
            require(state == [expected], "reset-reachable counterexample")
            if coefficient > 0:
                require(errors == bounds, "reset-reachable tight bound")
            if step in [1, steps]:
                snapshots.append(snapshot(step, state, reference, errors, bounds))
        records.append({"case": label, "zero_input_steps": steps, "snapshots": snapshots})
    return records


def rational_inputs(native):
    a, b, state = trajectory_parameters()
    reference = [F(x, Q) for x in state]
    bounds = [F(0)] * 6
    cycle = [
        F(-1), F(1), F(0), F(1, 3 * Q), F(-1, 3 * Q),
        F(1, 2 * Q), F(-1, 2 * Q), F(3, 2 * Q),
        F(-3, 2 * Q), F(1, 3), F(-2, 3),
    ]
    snapshots, exact_inputs = [], []
    maximum_input_error = F(0)
    for step in range(1, 34):
        real_inputs = [cycle[(step - 1 + j) % len(cycle)] for j in range(6)]
        inputs = [half_up(u * Q) for u in real_inputs]
        input_errors = [
            abs(F(q, Q) - u) for q, u in zip(inputs, real_inputs, strict=True)
        ]
        require(max(input_errors) <= F(1, 2 * Q), "exact rational input quantization")
        maximum_input_error = max(maximum_input_error, *input_errors)
        state = native.step(f"rational_inputs/{step}", a, b, state, inputs)
        reference, bounds, errors = reference_step(
            a, b, state, inputs, real_inputs, reference, bounds
        )
        exact_inputs.append(list(map(str, real_inputs)))
        if step in [1, 2, 8, 33]:
            snapshots.append(snapshot(step, state, reference, errors, bounds))
    return {
        "case": "rational_inputs",
        "steps": 33,
        "real_inputs": exact_inputs,
        "maximum_input_quantization_error": str(maximum_input_error),
        "snapshots": snapshots,
    }


def resets(native, a, b, final_state):
    for width in [1, 6, 1024]:
        state = [Q if j % 2 == 0 else -Q for j in range(width)]
        actual = native.step(
            f"reset_width/{width}", [Q - 1] * width, [Q] * width,
            state, [Q] * width, mode=1,
        )
        require(actual == [0] * width, "exact reset at boundary width")
    state = native.step("trajectory_reset/1", a, b, final_state, input_at(257), mode=1)
    state = native.step("trajectory_reset/next_step", a, b, state, input_at(257))
    require(state == integer_oracle(a, b, [0] * 6, input_at(257)), "step after real reset")
    return {"case": "resets", "widths": [1, 6, 1024], "post_reset_state": state}


