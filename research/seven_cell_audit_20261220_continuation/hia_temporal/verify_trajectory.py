"""Native irregular-time state, exact error envelopes, ODE control, and cold continuation."""

import argparse
from fractions import Fraction as F
import json
import math
from pathlib import Path
import random
import shutil
import subprocess
import sys
import time
import traceback

import mpmath

from build import SOURCES, require, sha, write
from native_runtime import NativeTemporal, packed_state
from ode_control import refinement
from reference import STATE_SCALE as S, check_step, solve

FILES = SOURCES + ("reference.py", "ode_control.py", "verify_trajectory.py")


def plan():
    rng = random.Random(2026122062)
    diagonal = math.isqrt((8*S)**2 // 2)
    initial = [[8*S, 0], [-8*S, 0], [diagonal, diagonal], [-diagonal, diagonal], [0, 0], [S, -2*S]]
    coefficients = [(64, 0), (64, 768), (128, -768), (256, 256), (512, -1), (512, 0)]
    rows = []
    for index in range(256):
        parameters = []
        for lane in range(len(initial)):
            lam, omega = coefficients[(lane + index//64) % len(coefficients)]
            drive = [rng.randint(-4096, 4096), rng.randint(-4096, 4096)]
            if index % 16 == 1:
                drive = [4096, -4096] if lane % 2 else [-4096, 4096]
            parameters.append([lam, omega, *drive])
        rows.append(dict(ticks=(0, 1, 3, 17, 64, 128, 255, 512)[index % 8], parameters=parameters))
    return dict(schema="hepta.temporal-trajectory-plan.v1", seed=2026122062, initial=initial,
                cold_cursor=97, rows=rows, selection="fixed before native trajectory or ODE calls",
                ode=dict(state=[2*S, -S], parameters=[128, 256, 1024, -2048], horizon_ticks=512,
                         step_counts=[1, 2, 4, 8, 16, 32, 64, 128, 256, 512],
                         decimal_precision=80, criterion="final 3 exact-BE/ODE error ratios in (1.8,2.2)"))


def serialized(rows):
    return "".join(json.dumps(row, sort_keys=True) + "\n" for row in rows).encode()


def record(cursor, clock, states):
    return dict(cursor=cursor, clock_ticks=clock, state_hex=packed_state(states).hex())


def run_parent(native, fixture, plan_path, output, build):
    state = fixture["initial"]
    real = [[F(value, S) for value in pair] for pair in state]
    bounds = [F(0)]*len(state)
    clock, maximum_squared_error, maximum_bound = 0, F(0), F(0)
    transcript = []
    for index, row in enumerate(fixture["rows"]):
        state = check_step(native, state, row["ticks"], row["parameters"], f"irregular-{index}")
        for lane, parameters in enumerate(row["parameters"]):
            real[lane] = solve(real[lane], row["ticks"], parameters)
            qbar = 1 / (1 + F(parameters[0], 256)*F(row["ticks"], 256))
            bounds[lane] = qbar*bounds[lane] + (F(1, S) if row["ticks"] else F(0))
            error_squared = sum((F(value, S)-ref)**2 for value, ref in zip(state[lane], real[lane], strict=True))
            require(error_squared <= bounds[lane]**2, "exact time-varying vector-error envelope")
            maximum_squared_error = max(maximum_squared_error, error_squared)
            maximum_bound = max(maximum_bound, bounds[lane])
        clock += row["ticks"]
        transcript.append(record(index+1, clock, state))
        if index+1 == fixture["cold_cursor"]:
            write(output / "CHECKPOINT.json", dict(schema="hepta.temporal-checkpoint.v1", cursor=index+1,
                  clock_ticks=clock, states=state, library_sha256=native.library_sha256,
                  plan_sha256=sha(plan_path)))
    (output / "STATE_TRANSCRIPT.jsonl").write_bytes(serialized(transcript))
    child_output = output / "cold-suffix"
    argv = [sys.executable, "-B", str(Path(__file__).resolve()), "--build", str(build.resolve()),
            "--output", str(child_output), "--resume", str(output / "CHECKPOINT.json"), "--plan", str(plan_path)]
    write(output / "CHILD_COMMAND.json", dict(argv=argv, automatic_restart=False))
    child = subprocess.run(argv, capture_output=True, timeout=60)
    (output / "CHILD_STDOUT").write_bytes(child.stdout)
    (output / "CHILD_STDERR").write_bytes(child.stderr)
    write(output / "CHILD_RESULT.json", dict(exit_code=child.returncode, relaunched=False))
    require(child.returncode == 0, "original cold child failed")
    child_result = json.loads((child_output / "RESULT.json").read_bytes())
    require(child_result["status"] == "PASS", "cold child status")
    suffix = serialized(transcript[fixture["cold_cursor"]:])
    require((child_output / "STATE_TRANSCRIPT.jsonl").read_bytes() == suffix, "every cold state/cursor/clock byte")
    return dict(steps=len(transcript), final_clock_ticks=clock, final_physical_time=str(F(clock, 256)),
                maximum_vector_error=math.sqrt(float(maximum_squared_error)),
                maximum_recurrence_bound=float(maximum_bound), uniform_bound=str(F(1025, S)),
                exact_squared_error_checks=len(transcript)*len(state),
                cold_cursor=fixture["cold_cursor"], cold_native_calls=child_result["native_calls"],
                cold_native_coordinates=child_result["native_coordinates"], cold_suffix_matches=True,
                scope="same quantized inputs versus unrounded BE, not versus exact ODE or unquantized time")


def run_child(native, fixture, plan_path, resume, output):
    checkpoint = json.loads(resume.read_bytes())
    require(checkpoint["schema"] == "hepta.temporal-checkpoint.v1" and checkpoint["plan_sha256"] == sha(plan_path)
            and checkpoint["library_sha256"] == native.library_sha256, "checkpoint identities")
    cursor, clock = checkpoint["cursor"], checkpoint["clock_ticks"]
    require(cursor == fixture["cold_cursor"] and clock == sum(row["ticks"] for row in fixture["rows"][:cursor]),
            "checkpoint cursor/clock")
    state, transcript = checkpoint["states"], []
    for index, row in enumerate(fixture["rows"][cursor:], start=cursor):
        state = check_step(native, state, row["ticks"], row["parameters"], f"cold-{index}")
        clock += row["ticks"]
        transcript.append(record(index+1, clock, state))
    (output / "STATE_TRANSCRIPT.jsonl").write_bytes(serialized(transcript))
    return dict(steps=len(transcript), final_clock_ticks=clock, resumed_from_bytes=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--build", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--resume", type=Path)
    parser.add_argument("--plan", type=Path)
    args = parser.parse_args()
    output, source = args.output.resolve(), Path(__file__).resolve().parent
    output.mkdir(parents=True, exist_ok=False)
    report, native = dict(schema="hepta.temporal-trajectory.v1", status="FAIL"), None
    started = time.perf_counter_ns()
    try:
        frozen = {name: sha(source / name) for name in FILES}
        snapshot = output / "source_snapshot"
        snapshot.mkdir()
        for name in FILES:
            shutil.copyfile(source / name, snapshot / name)
        require((args.resume is None) == (args.plan is None), "resume requires a frozen plan")
        fixture = plan() if args.plan is None else json.loads(args.plan.read_bytes())
        plan_path = output / "FROZEN_PLAN.json" if args.plan is None else args.plan.resolve()
        if args.plan is None:
            write(plan_path, fixture)
        dependency = Path(mpmath.__file__).resolve().parent
        dependency_files = {str(path.relative_to(dependency)): sha(path) for path in sorted(dependency.rglob("*.py"))}
        write(output / "RUN_INPUT.json", dict(argv=sys.argv, source_files=frozen, python=sys.version,
              build_receipt_sha256=sha(args.build / "BUILD_RESULT.json"), plan_sha256=sha(plan_path),
              checkpoint_sha256=sha(args.resume) if args.resume else None,
              mpmath_version=mpmath.__version__, mpmath_sources=dependency_files))
        native = NativeTemporal(args.build, output / "NATIVE_CALLS.jsonl")
        if args.resume:
            report["continuation"] = run_child(native, fixture, plan_path, args.resume, output)
        else:
            report["trajectory"] = run_parent(native, fixture, plan_path, output, args.build)
            report["ode_refinement"] = refinement(native, fixture["ode"])
        require(frozen == {name: sha(source / name) for name in FILES}, "source changed during run")
        require(dependency_files == {str(path.relative_to(dependency)): sha(path)
                                     for path in sorted(dependency.rglob("*.py"))}, "mpmath source changed")
        report.update(status="PASS", source_files=frozen, library_sha256=native.library_sha256)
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
