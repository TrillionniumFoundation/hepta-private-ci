"""Finite native ABI, sign, boundary, exact arithmetic and zero-write verification."""

import argparse
import itertools
import json
import math
from pathlib import Path
import random
import shutil
import struct
import sys
import time
import traceback

from build import SOURCES, require, sha, write
from native_runtime import NativeTemporal, packed_state, packed_workspace
from reference import STATE_SCALE as S, check_step

FILES = SOURCES + ("reference.py", "verify_one_step.py")


def successful_cases():
    radius = 8*S
    diagonal = math.isqrt(radius*radius // 2)
    states = [(0, 0), (radius, 0), (-radius, 0), (0, radius), (0, -radius),
              (diagonal, diagonal), (diagonal, -diagonal), (-diagonal, diagonal),
              (-diagonal, -diagonal), (1, -1), (-1, 1), (S//3, -S//7)]
    params = list(itertools.product((64, 65, 256, 512), (-768, -1, 0, 1, 768),
                                    ((-4096, -4096), (-4096, 4096), (0, 0), (4096, -4096),
                                     (4096, 4096), (-1, 1), (1, -1))))
    pairs = [(state, (lam, omega, *drive)) for state in states for lam, omega, drive in params]
    cases = []
    for ticks in (0, 1, 2, 63, 127, 256, 511, 512):
        for offset in range(0, len(pairs), 512):
            batch = pairs[offset:offset+512]
            cases.append(dict(label=f"boundary-t{ticks}-i{offset}", ticks=ticks,
                              states=[pair[0] for pair in batch], parameters=[pair[1] for pair in batch]))
    rng = random.Random(2026122061)
    for ticks in (0, 1, 7, 83, 256, 512):
        states, params = [], []
        for _ in range(512):
            hx = rng.randint(-radius, radius)
            bound = math.isqrt(radius*radius - hx*hx)
            states.append((hx, rng.randint(-bound, bound)))
            params.append((rng.randint(64, 512), rng.randint(-768, 768),
                           rng.randint(-4096, 4096), rng.randint(-4096, 4096)))
        cases.append(dict(label=f"seeded-t{ticks}", ticks=ticks, states=states, parameters=params))
    cases.extend([
        dict(label="signed-half-ties", ticks=256, states=[(1, -1)], parameters=[(256, 0, 0, 0)], expected=[[1, 0]]),
        dict(label="negative-nonhalf-floor", ticks=256, states=[(-1, -2)], parameters=[(512, 0, 0, 0)], expected=[[0, -1]]),
        dict(label="positive-rotation", ticks=256, states=[(S, 0)], parameters=[(256, 256, 0, 0)], positive_y=True),
        dict(label="negative-rotation", ticks=256, states=[(S, 0)], parameters=[(256, -256, 0, 0)], negative_y=True),
    ])
    return cases


def rejected_cases():
    state = [(S, 0), (-S, S)]
    parameters = [(256, 128, 4096, -4096)] * 2
    source, output = packed_state(state), b"\x6d"*16
    workspace = packed_workspace(64, parameters)
    cases = []

    def add(label, buffers):
        cases.append(dict(label=label, buffers_hex=[raw.hex() for raw in buffers]))

    for count in (0, 1, 8, 15):
        add(f"short-header-{count}", (source, output, workspace[:count]))
    for ticks, width in ((513, 2), (2**64-1, 2), (64, 0), (64, 513), (64, 2**64-1)):
        add(f"header-{ticks}-{width}", (source, output, struct.pack("<QQ", ticks, width) + workspace[16:]))
    for index in range(3):
        for delta in (-1, 1):
            buffers = [source, output, workspace]
            buffers[index] = buffers[index][:-1] if delta < 0 else buffers[index] + b"\x00"
            add(f"size-{index}-{delta}", buffers)
    for field, values in ((0, (0, 63, 513, 65535)), (1, (-769, 769, -32768, 32767)),
                          (2, (-4097, 4097, -32768, 32767)), (3, (-4097, 4097, -32768, 32767))):
        for value in values:
            rows = [list(row) for row in parameters]
            rows[-1][field] = value
            add(f"late-parameter-{field}-{value}", (source, output, packed_workspace(64, rows)))
    invalid_states = [(-8*S-1, 0), (8*S+1, 0), (-2**31, 0), (2**31-1, 0),
                      (0, -2**31), (0, 2**31-1), (8*S, 1), (-8*S, 1), (8*S, 8*S), (-8*S, -8*S)]
    for index, bad in enumerate(invalid_states):
        add(f"late-state-{index}", (packed_state([state[0], bad]), output, workspace))
    add("zero-time-validates-state", (packed_state([state[0], (8*S, 1)]), output, packed_workspace(0, parameters)))
    add("zero-time-validates-parameter", (source, output, packed_workspace(0, [parameters[0], (63, 0, 0, 0)])))
    rows = [(64, 768, 4096, -4096)] * 511 + [(64, 768, 4096, -4097)]
    add("last-of-512-rejects-before-first-store", (packed_state([(0, 0)]*512), b"\x6d"*4096, packed_workspace(512, rows)))
    return cases


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--build", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    output, source = args.output.resolve(), Path(__file__).resolve().parent
    output.mkdir(parents=True, exist_ok=False)
    report, native = dict(schema="hepta.temporal-one-step.v1", status="FAIL"), None
    started = time.perf_counter_ns()
    try:
        frozen = {name: sha(source / name) for name in FILES}
        snapshot = output / "source_snapshot"
        snapshot.mkdir()
        for name in FILES:
            shutil.copyfile(source / name, snapshot / name)
        valid, rejected = successful_cases(), rejected_cases()
        write(output / "FROZEN_PLAN.json", dict(argv=sys.argv, source_files=frozen,
              build_receipt_sha256=sha(args.build / "BUILD_RESULT.json"),
              selection="fixed before native calls", seed=2026122061, valid=valid, rejected=rejected))
        native = NativeTemporal(args.build, output / "NATIVE_CALLS.jsonl")
        for case in valid:
            actual = check_step(native, case["states"], case["ticks"], case["parameters"], case["label"])
            if "expected" in case:
                require(actual == case["expected"], case["label"])
            if "positive_y" in case:
                require(actual[0][1] > 0, case["label"])
            if "negative_y" in case:
                require(actual[0][1] < 0, case["label"])
        for case in rejected:
            native.raw_call(*[bytes.fromhex(raw) for raw in case["buffers_hex"]],
                            expect_rejection=True, label=case["label"])
        require(frozen == {name: sha(source / name) for name in FILES}, "source changed during verification")
        report.update(status="PASS", source_files=frozen, successful_cases=len(valid),
                      rejected_cases=len(rejected), library_sha256=native.library_sha256,
                      exact_reference="independent Fraction Gaussian elimination",
                      checks=["all coordinates exactly equal", "ball invariance", "coordinate rounding bound",
                              "signed half-ties and negative non-ties", "rotation sign", "dt=0 identity",
                              "full input validation", "late-row zero-write rejection", "input/guard preservation"])
    except BaseException:
        report["error"] = traceback.format_exc()
        raise
    finally:
        report["wall_elapsed_ns"] = time.perf_counter_ns() - started
        if native is not None:
            report.update(native_calls=native.calls, native_coordinates=native.coordinates,
                          native_rejections=native.rejections, native_elapsed_ns=native.native_ns)
            native.close()
        write(output / "RESULT.json", report)
        print(json.dumps({key: report[key] for key in ("status", "wall_elapsed_ns")}))


if __name__ == "__main__":
    main()
