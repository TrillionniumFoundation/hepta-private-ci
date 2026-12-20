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


def invalid_cases():
    source = packed([-Q + 1, Q - 1, Q, -Q])
    output = b"\x6d" * 4
    workspace = struct.pack("<QQ", 0, 2) + packed([-Q, Q, Q, -Q])
    for length in [0, 8, 15]:
        yield f"reject/header/{length}", source, output, workspace[:length]
    for mode in [2, 2**64 - 1]:
        changed = struct.pack("<Q", mode) + workspace[8:]
        yield f"reject/mode/{mode}", source, output, changed
    for width in [0, 1025, 2**64 - 1]:
        if width <= 1025:
            changed = struct.pack("<QQ", 0, width) + bytes(4 * width)
            yield f"reject/width/{width}", bytes(4 * width), b"\x6d" * (2 * width), changed
        else:
            changed = workspace[:8] + struct.pack("<Q", width) + workspace[16:]
            yield f"reject/width/{width}", source, output, changed
    for index, name in enumerate(["source", "output", "workspace"]):
        for delta in [-1, 1]:
            buffers = [source, output, workspace]
            buffers[index] = buffers[index][:-1] if delta < 0 else buffers[index] + b"\0"
            yield f"reject/length/{name}/{delta}", *buffers
    ranges = [
        ("a", 0, 0, [-Q, Q, -32768, 32767]),
        ("b", 0, 4, [-Q - 1, Q + 1]),
        ("state", 2, 16, [-Q - 1, Q + 1]),
        ("input", 2, 20, [-Q - 1, Q + 1]),
    ]
    for mode in [0, 1]:
        for name, buffer_index, offset, values in ranges:
            for coordinate in [0, 1]:
                for value in values:
                    buffers = [source, output, struct.pack("<Q", mode) + workspace[8:]]
                    raw = bytearray(buffers[buffer_index])
                    struct.pack_into("<h", raw, offset + 2 * coordinate, value)
                    buffers[buffer_index] = bytes(raw)
                    yield f"reject/{name}/{mode}/{coordinate}/{value}", *buffers


def verify_build(args, frozen):
    result_path = args.build / "BUILD_RESULT.json"
    record = json.loads(result_path.read_bytes())
    require(record["schema"] == "hepta.hia-diagonal-build.v1", "build schema")
    require(record["status"] == "PASS", "successful original build")
    require(record["compiler_revision"] == REVISION, "compiler revision")
    require(record["compiler_sha256"] == COMPILER_SHA, "original compiler image")
    require(record["freeze_sha256"] == sha(args.freeze), "build source freeze")
    require(record["source_files"] == frozen["files"], "build source inventory")
    require(len(record["modules"]) == 1, "single new module")
    module = record["modules"][0]
    require(module["name"] == MODULE, "built module identity")
    require(module["source_sha256"] == frozen["files"][MODULE + ".hepta"], "module source")
    require(module["library"] == "lib" + MODULE + ".so", "canonical library name")
    library = args.build / module["library"]
    require(library.stat().st_size == module["library_bytes"], "library size")
    require(sha(library) == module["library_sha256"], "built library identity")
    return library, module["library_sha256"], sha(result_path)


def suffix_child(native, payload_path, expected_sha, build_sha, library_sha, freeze_sha):
    payload_bytes = payload_path.read_bytes()
    require(
        hashlib.sha256(payload_bytes).hexdigest() == expected_sha,
        "original suffix input identity",
    )
    payload = json.loads(payload_bytes)
    require(payload["schema"] == "hepta.hia-diagonal-saved-state.v1", "suffix schema")
    require(payload["build_result_sha256"] == build_sha, "suffix original build")
    require(payload["library_sha256"] == library_sha, "suffix original library")
    require(payload["freeze_sha256"] == freeze_sha, "suffix original source")
    a, b, _ = trajectory_parameters()
    require(payload["a"] == a and payload["b"] == b, "unchanged suffix parameters")
    require(payload["first_step"] == 65 and payload["last_step"] == 256, "suffix range")
    require(payload["inputs"] == [input_at(t) for t in range(65, 257)], "suffix inputs")
    state = payload["saved_actual_state"]
    states = []
    for step, inputs in enumerate(payload["inputs"], start=65):
        state = native.step(f"fresh_process_suffix/{step}", a, b, state, inputs)
        states.append(state)
    require(len(states) == 192, "complete fresh-process suffix")
    return {"case": "fresh_process_suffix", "states": states, "input_sha256": expected_sha}


def run_suffix(args, a, b, states, inputs_all, build_sha, library_sha):
    payload_path = args.output / "RESUME_INPUT.json"
    write(
        payload_path,
        {
            "schema": "hepta.hia-diagonal-saved-state.v1",
            "build_result_sha256": build_sha,
            "library_sha256": library_sha,
            "freeze_sha256": sha(args.freeze),
            "a": a, "b": b, "saved_actual_state": states[63],
            "first_step": 65, "last_step": 256, "inputs": inputs_all[64:],
        },
    )
    child_output = args.output / "fresh-process-suffix"
    command = [
        sys.executable, "-B", str(Path(__file__).resolve()),
        "--build", str(args.build.resolve()), "--freeze", str(args.freeze.resolve()),
        "--output", str(child_output.resolve()),
        "--child-payload", str(payload_path.resolve()),
        "--child-payload-sha256", sha(payload_path),
    ]
    record = {
        "schema": "hepta.hia-diagonal-child-process.v1",
        "command": command,
        "started_utc": datetime.now(timezone.utc).isoformat(),
        "timeout_seconds": 30,
        "retried": False,
    }
    before = resource.getrusage(resource.RUSAGE_CHILDREN)
    started = time.perf_counter()
    try:
        with (args.output / "CHILD_STDOUT.log").open("xb") as stdout:
            with (args.output / "CHILD_STDERR.log").open("xb") as stderr:
                process = subprocess.Popen(command, stdout=stdout, stderr=stderr)
                record["pid"] = process.pid
                try:
                    record["returncode"] = process.wait(timeout=30)
                    record["timed_out"] = False
                except subprocess.TimeoutExpired:
                    process.kill()
                    record["returncode"] = process.wait()
                    record["timed_out"] = True
    except Exception:
        record["error"] = traceback.format_exc()
        raise
    finally:
        after = resource.getrusage(resource.RUSAGE_CHILDREN)
        record["wall_seconds"] = time.perf_counter() - started
        record["child_user_seconds"] = after.ru_utime - before.ru_utime
        record["child_system_seconds"] = after.ru_stime - before.ru_stime
        write(args.output / "CHILD_PROCESS.json", record)
    require(record["returncode"] == 0 and not record["timed_out"], "fresh child execution")
    result_path = child_output / "CHECK_RESULT.json"
    result = json.loads(result_path.read_bytes())
    require(result["status"] == "PASS", "fresh child qualification")
    require(result["library_sha256"] == library_sha, "fresh child library")
    require(result["build_result_sha256"] == build_sha, "fresh child build")
    require(result["freeze_sha256"] == sha(args.freeze), "fresh child source")
    require(result["native"]["native_calls_attempted"] == 192, "fresh child call count")
    require(result["cases"][0]["states"] == states[64:], "all saved-state suffix outputs")
    return {
        "case": "saved_state_continuation",
        "saved_after_step": 64,
        "suffix_steps": 192,
        "all_outputs_equal": True,
        "child_pid": record["pid"],
        "child_process_record_sha256": sha(args.output / "CHILD_PROCESS.json"),
        "child_result_sha256": sha(result_path),
        "child_native": result["native"],
        "scope": "explicit state in a fresh process; no owner or crash journal",
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--build", type=Path, required=True)
    parser.add_argument("--freeze", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--child-payload", type=Path)
    parser.add_argument("--child-payload-sha256")
    args = parser.parse_args()
    require(
        bool(args.child_payload) == bool(args.child_payload_sha256), "complete child input"
    )
    source = Path(__file__).resolve().parent
    require(
        args.output.resolve() != source and source not in args.output.resolve().parents,
        "output outside frozen source",
    )
    require(
        args.output.resolve() != args.build.resolve()
        and args.build.resolve() not in args.output.resolve().parents,
        "output outside original build",
    )
    args.output.mkdir(parents=True, exist_ok=False)
    started, cpu_started = time.perf_counter(), time.process_time()
    report = {
        "schema": "hepta.hia-diagonal-check.v1",
        "status": "FAIL",
        "role": "fresh_process_suffix" if args.child_payload else "parent",
        "started_utc": datetime.now(timezone.utc).isoformat(),
        "pid": os.getpid(),
        "python": sys.version,
        "platform": platform.platform(),
        "cases": [],
    }
    native = None
    try:
        cpu_limit = 20 if args.child_payload else 120
        memory_limit = (256 if args.child_payload else 512) * 1024**2
        resource.setrlimit(resource.RLIMIT_CPU, (cpu_limit, cpu_limit))
        resource.setrlimit(resource.RLIMIT_AS, (memory_limit, memory_limit))
        report["limits"] = {"cpu_seconds": cpu_limit, "address_space_bytes": memory_limit}
        require(
            platform.system() == "Linux" and platform.machine() == "x86_64", "target"
        )
        frozen = verify_source(args.freeze)
        library, library_sha, build_sha = verify_build(args, frozen)
        report.update(
            freeze_sha256=sha(args.freeze),
            source_files=frozen["files"],
            compiler_revision=REVISION,
            compiler_sha256=COMPILER_SHA,
            library_sha256=library_sha,
            build_result_sha256=build_sha,
        )
        native = Native(library, library_sha, args.output)
        if args.child_payload:
            report["cases"].append(
                suffix_child(
                    native, args.child_payload, args.child_payload_sha256,
                    build_sha, library_sha, sha(args.freeze),
                )
            )
            require(
                native.calls == native.successes == 192
                and native.coordinates == 1152 and not native.rejections,
                "complete child execution inventory",
            )
        else:
            report["cases"].extend(boundary_cases(native))
            record, a, b, states, inputs_all = main_trajectory(native)
            report["cases"].append(record)
            report["cases"].append(
                run_suffix(args, a, b, states, inputs_all, build_sha, library_sha)
            )
            report["cases"].extend(counterexamples(native))
            report["cases"].append(rational_inputs(native))
            report["cases"].append(resets(native, a, b, states[-1]))
            invalid = list(invalid_cases())
            require(len(invalid) == len({row[0] for row in invalid}) == 54, "reject inventory")
            for name, raw, output, workspace in invalid:
                native.call(name, raw, output, workspace, reject=True)
            report["cases"].append({"case": "invalid_inputs", "cases": 54})
            require(
                native.calls == 653 and native.successes == 599
                and native.coordinates == 14544 and len(native.rejections) == 54
                and native.modes == {"step": 593, "reset": 6},
                "complete parent execution inventory",
            )
            report["parent_and_child_native_calls"] = 845
            report["parent_and_child_successful_coordinates"] = 15696
        require(verify_source(args.freeze) == frozen, "source freeze after execution")
        require(sha(library) == library_sha, "library after execution")
        require(sha(args.build / "BUILD_RESULT.json") == build_sha, "build record unchanged")
        report["status"] = "PASS"
    except Exception:
        report["error"] = traceback.format_exc()
        raise
    finally:
        if native is not None:
            native.trace.close()
            report["native"] = native.summary()
        report["wall_seconds"] = time.perf_counter() - started
        report["self_cpu_seconds"] = time.process_time() - cpu_started
        report["output_files"] = {
            str(path.relative_to(args.output)): sha(path)
            for path in sorted(args.output.rglob("*")) if path.is_file()
        }
        write(args.output / "CHECK_RESULT.json", report)
        print(
            json.dumps(
                {
                    "status": report["status"], "role": report["role"],
                    "native": report.get("native"),
                    "wall_seconds": report["wall_seconds"],
                    "self_cpu_seconds": report["self_cpu_seconds"],
                },
                sort_keys=True,
            ),
            flush=True,
        )


if __name__ == "__main__":
    main()
