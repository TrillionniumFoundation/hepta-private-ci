"""Finite native LMS qualification against exact SGD and cold weight continuation."""

import argparse
import ctypes
from fractions import Fraction as F
import itertools
import json
from pathlib import Path
import random
import struct
import subprocess
import sys
import time
import traceback

from build import COMPILER_SHA, REVISION, SOURCES, require, sha
from generate_source import MODULE, Q, S, render


def write(path, value):
    with path.open("x") as stream:
        json.dump(value, stream, sort_keys=True, indent=2)


def packed(values, code):
    return struct.pack("<" + code * len(values), *values)


def clipped(value):
    return max(F(-1), min(F(1), value))


def reference(weight, inputs, target, k):
    w, x, y, eta = F(weight, S), F(inputs, Q), F(target, Q), F(1, 2**k)
    proposed = clipped(w - eta * x * (w * x - y))
    scaled = proposed * S + F(1, 2)
    return scaled.numerator // scaled.denominator, proposed


class Native:
    def __init__(self, build, output):
        record = json.loads((build / "BUILD_RESULT.json").read_bytes())
        require(record["status"] == "PASS" and record["compiler_revision"] == REVISION
                and record["compiler_sha256"] == COMPILER_SHA, "qualified compiler/build")
        source = Path(__file__).resolve().parent
        require(record["source_files"] == {name: sha(source / name) for name in SOURCES}, "frozen source")
        require((build / (MODULE + ".hepta")).read_bytes() == render().encode(), "exact source")
        library = build / record["library"]
        require(sha(library) == record["library_sha256"], "actual library identity")
        self.handle = ctypes.CDLL(str(library.resolve()))
        self.function = self.handle.f0
        self.function.argtypes = [ctypes.c_void_p, ctypes.c_size_t] * 3
        self.function.restype = ctypes.c_uint64
        self.trace = (output / "NATIVE_CALLS.jsonl").open("x")
        self.calls = self.rejections = self.coordinates = self.native_ns = 0
        self.library_sha256 = record["library_sha256"]

    def call(self, source, output, workspace, reject=False):
        before, guard = (source, output, workspace), b"\xa7" * 16
        buffers = [ctypes.create_string_buffer(guard + raw + guard) for raw in before]
        arguments = [value for buf, raw in zip(buffers, before, strict=True)
                     for value in (ctypes.addressof(buf) + 16, len(raw))]
        self.calls += 1
        self.trace.write(json.dumps(dict(event="before", call=self.calls, reject=reject,
                                         buffers_hex=[raw.hex() for raw in before])) + "\n")
        self.trace.flush()
        started = time.perf_counter_ns()
        result = self.function(*arguments)
        elapsed = time.perf_counter_ns() - started
        self.native_ns += elapsed
        after = [bytes(buf)[16:16 + len(raw)] for buf, raw in zip(buffers, before, strict=True)]
        guards = [(bytes(buf)[:16], bytes(buf)[16 + len(raw):32 + len(raw)])
                  for buf, raw in zip(buffers, before, strict=True)]
        self.trace.write(json.dumps(dict(event="after", call=self.calls, result=result,
                                         buffers_hex=[raw.hex() for raw in after], elapsed_ns=elapsed)) + "\n")
        self.trace.flush()
        require(all(pair == (guard, guard) for pair in guards), "buffer guards")
        require(after[0] == source and after[2] == workspace, "immutable inputs")
        if reject:
            require(result == 0xFFFFFFFF and tuple(after) == before, "zero-write rejection")
            self.rejections += 1
            return None
        require(result == len(output), "returned output length")
        self.coordinates += len(output) // 4
        return list(struct.unpack("<" + "i" * (len(output) // 4), after[1]))

    def step(self, weights, inputs, targets, k):
        width = len(weights)
        require(len(inputs) == len(targets) == width, "fixture dimensions")
        actual = self.call(packed(weights, "i"), b"\x6d" * (4 * width),
                           struct.pack("<QQ", k, width) + packed(inputs + targets, "h"))
        for old, xq, yq, result in zip(weights, inputs, targets, actual, strict=True):
            expected, real = reference(old, xq, yq, k)
            require(result == expected and abs(result) <= S, "exact rational SGD")
            w, x, y, eta = F(old, S), F(xq, Q), F(yq, Q), F(1, 2**k)
            require(abs(F(result, S) - real) <= F(1, 2*S), "single-step round allowance")
            before, after = (w*x-y)**2 / 2, (F(result, S)*x-y)**2 / 2
            require(after <= before - (1/eta-x*x/2)*(real-w)**2 + F(1, S), "descent allowance")
        return actual


def boundary_cases(native):
    require(native.step([0], [Q], [Q], 0) == [S], "unit-width exact fit")
    values = list(itertools.product((-S, -S+1, -1, 0, 1, S-1, S),
                                   (-Q, -Q+1, -Q//2, -1, 0, 1, Q//2, Q-1, Q),
                                   (-Q, -Q//2, -1, 0, 1, Q//2, Q)))
    for k in range(13):
        native.step(*[list(part) for part in zip(*values)], k)
    require(native.step([1, -1], [Q, Q], [0, 0], 1) == [1, 0], "signed half ties")
    require(native.step([S, -S], [Q//2, Q//2], [Q, -Q], 0) == [S, -S], "projection saturation")
    rng = random.Random(2026122051)
    for k in (0, 6, 12):
        native.step([rng.randint(-S, S) for _ in range(1024)],
                    [rng.randint(-Q, Q) for _ in range(1024)],
                    [rng.randint(-Q, Q) for _ in range(1024)], k)
    source, output = packed([S, 0], "i"), b"\x6d" * 8
    workspace = struct.pack("<QQ", 2, 2) + packed([Q, 0, Q, 0], "h")
    malformed = [(source, output, workspace[:n]) for n in (0, 8, 15)]
    malformed += [(source, output, struct.pack("<QQ", k, d) + workspace[16:])
                  for k, d in ((13, 2), (2**64-1, 2), (2, 0), (2, 1025))]
    for index in range(3):
        for amount in (-1, 1):
            buffers = [source, output, workspace]
            buffers[index] = buffers[index][:-1] if amount < 0 else buffers[index] + b"\x00"
            malformed.append(tuple(buffers))
    for value in (-S-1, S+1, -2**31, 2**31-1):
        malformed.append((packed([0, value], "i"), output, workspace))
    for index in (1, 3):
        for value in (-Q-1, Q+1, -32768, 32767):
            samples = [Q, 0, Q, 0]
            samples[index] = value
            malformed.append((source, output, workspace[:16] + packed(samples, "h")))
    for buffers in malformed:
        native.call(*buffers, reject=True)


def loss(weights, teacher):
    xs = (-7*Q//8, -5*Q//8, -3*Q//8, 3*Q//8, 5*Q//8, 7*Q//8)
    return sum((F(w, S)*F(x, Q)-a*F(x, Q))**2 / 2
               for w, a in zip(weights, teacher, strict=True) for x in xs) / (len(weights)*len(xs))


def learning(native, output, build):
    teacher = [F(n, 8) for n in (6, -4, 2, -6, 0, 4, 1, -1)]
    rng = random.Random(2026122052)
    rows = []
    for stage in (teacher, [-a for a in teacher]):
        for _ in range(128):
            xs = [rng.choice((-Q, -Q//2, -Q//4, Q//4, Q//2, Q)) for _ in teacher]
            rows.append(dict(x=xs, y=[int(a*x) for a, x in zip(stage, xs, strict=True)], k=2))
    write(output / "FROZEN_LEARNING_PLAN.json", dict(rows=rows, teacher=[str(a) for a in teacher],
                                                    selection="fixed before learning", cold_split=64,
                                                    evaluation_x=[-7*Q//8, -5*Q//8, -3*Q//8, 3*Q//8, 5*Q//8, 7*Q//8]))
    weights, real, bounds = [0]*8, [F(0)]*8, [F(0)]*8
    initial = loss(weights, teacher)
    checkpoint, suffix, maximum_error = None, [], F(0)
    after_a = after_b = None
    for index, row in enumerate(rows):
        weights = native.step(weights, row["x"], row["y"], row["k"])
        for j, (xq, yq) in enumerate(zip(row["x"], row["y"], strict=True)):
            x, y = F(xq, Q), F(yq, Q)
            real[j] = clipped(real[j] - F(1, 4)*x*(real[j]*x-y))
            bounds[j] = (1-F(1, 4)*x*x)*bounds[j] + F(1, 2*S)
            error = abs(F(weights[j], S)-real[j])
            require(error <= bounds[j], "time-varying trajectory error")
            maximum_error = max(maximum_error, error)
        if index == 63:
            checkpoint = list(weights)
        if 64 <= index < 128:
            suffix.append(list(weights))
        if index == 127:
            after_a = [loss(weights, teacher), loss(weights, [-a for a in teacher])]
    after_b = [loss(weights, teacher), loss(weights, [-a for a in teacher])]
    require(after_a[0] < initial and after_b[1] < after_a[1], "both teacher acquisitions")
    write(output / "RESUME_INPUT.json", dict(weights=checkpoint, rows=rows[64:128],
                                             library_sha256=native.library_sha256))
    child_output = output / "cold-suffix"
    argv = [sys.executable, "-B", str(Path(__file__).resolve()), "--build", str(build),
            "--output", str(child_output), "--resume", str(output / "RESUME_INPUT.json")]
    write(output / "CHILD_COMMAND.json", dict(argv=argv, automatic_restart=False))
    child = subprocess.run(argv, capture_output=True, timeout=30)
    (output / "CHILD_STDOUT").write_bytes(child.stdout)
    (output / "CHILD_STDERR").write_bytes(child.stderr)
    write(output / "CHILD_RESULT.json", dict(exit_code=child.returncode, relaunched=False))
    require(child.returncode == 0, "original cold child failed")
    result = json.loads((child_output / "RESULT.json").read_bytes())
    require(result["status"] == "PASS" and result["states"] == suffix, "cold suffix exact match")
    return dict(initial_a=float(initial), after_a=dict(a=float(after_a[0]), b=float(after_a[1])),
                after_b=dict(a=float(after_b[0]), b=float(after_b[1])),
                old_task_forgetting=float(after_b[0]-after_a[0]), maximum_error=float(maximum_error),
                uniform_error_bound=str(F(32, S)), cold_suffix_steps=64,
                cold_native_calls=result["native_calls"], samples=256, dimensions=8,
                scope="finite diagonal regression fixture, no statistical generalization or RSI claim")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--build", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--resume", type=Path)
    args = parser.parse_args()
    args.build, args.output = args.build.resolve(), args.output.resolve()
    args.output.mkdir(parents=True, exist_ok=False)
    started, native = time.perf_counter_ns(), None
    report = dict(schema="hepta.hia-local-lms-check.v1", status="FAIL", native_training=False,
                  owner_integration=False, full_scientific_confirmation=False)
    try:
        native = Native(args.build, args.output)
        if args.resume:
            resume = json.loads(args.resume.read_bytes())
            require(resume["library_sha256"] == native.library_sha256, "resume model code")
            weights, states = resume["weights"], []
            for row in resume["rows"]:
                weights = native.step(weights, row["x"], row["y"], row["k"])
                states.append(weights)
            report["states"] = states
            report["native_training"] = bool(states)
        else:
            boundary_cases(native)
            report["learning"] = learning(native, args.output, args.build)
            report["native_training"] = True
        frozen = json.loads((args.build / "BUILD_RESULT.json").read_bytes())
        source = Path(__file__).resolve().parent
        require(frozen["source_files"] == {name: sha(source / name) for name in SOURCES}, "source changed")
        require(sha(args.build / frozen["library"]) == native.library_sha256, "library changed")
        report["status"] = "PASS"
    except BaseException:
        report["error"] = traceback.format_exc()
        raise
    finally:
        report["wall_elapsed_ns"] = time.perf_counter_ns()-started
        if native is not None:
            native.trace.close()
            report.update(native_calls=native.calls, rejections=native.rejections,
                          coordinates=native.coordinates, native_span_ns=native.native_ns,
                          trace_sha256=sha(args.output / "NATIVE_CALLS.jsonl"),
                          library_sha256=native.library_sha256)
        write(args.output / "RESULT.json", report)
        print(json.dumps({k: report[k] for k in ("status", "wall_elapsed_ns")}))


if __name__ == "__main__":
    main()
