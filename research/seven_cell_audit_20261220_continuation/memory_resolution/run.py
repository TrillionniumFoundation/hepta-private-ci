"""One predeclared, source-pinned native state-resolution experiment."""

import argparse
import csv
import datetime
import hashlib
import json
import os
import resource
import shutil
import sys
import time
import traceback
from pathlib import Path
from types import ModuleType


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def write(path, value):
    with path.open("x", encoding="utf-8") as handle:
        json.dump(value, handle, sort_keys=True, indent=2, allow_nan=False)
        handle.write("\n")
        handle.flush()
        os.fsync(handle.fileno())


def verify(manifest_path, pin):
    if digest(manifest_path) != pin:
        raise ValueError("external source manifest differs")
    manifest = json.loads(manifest_path.read_bytes())
    root = Path(__file__).resolve().parent
    expected = {row["path"]: row for row in manifest["files"]}
    names = {p.name for p in root.iterdir() if p.is_file()}
    if len(expected) != len(manifest["files"]) or names != set(expected):
        raise ValueError("complete frozen source set differs")
    verified = {}
    for name, row in expected.items():
        path = root / name
        if path.is_symlink() or path.resolve().parent != root:
            raise ValueError("source closure path is invalid")
        raw = path.read_bytes()
        if len(raw) != row["bytes"] or hashlib.sha256(raw).hexdigest() != row["sha256"]:
            raise ValueError("frozen source differs: " + name)
        verified[name] = raw
    if list(root.rglob("*.pyc")) or sys.flags.optimize:
        raise ValueError("unoptimized, source-only execution required")
    return manifest, verified


def load_verified(name, raw):
    alias = "hepta_memory_" + name.removesuffix(".py")
    if alias in sys.modules:
        raise ValueError("research module was already loaded")
    module = ModuleType(alias)
    module.__file__ = str(Path(__file__).with_name(name))
    sys.modules[alias] = module
    exec(compile(raw, module.__file__, "exec"), module.__dict__)  # noqa: S102 -- frozen byte identity verified first
    return module


def experiment(output, protocol, library, reference, native_module):
    summaries = []
    scale = protocol["state_scale"]
    with (output / "NATIVE_TRACE.jsonl").open("x") as trace:
        native = native_module.NativeTrace(library, trace)
        try:
            for rotation in protocol["rotation_q8"]:
                for ticks in protocol["ticks_q8"]:
                    case = f"rotation-{rotation}-ticks-{ticks}"
                    damping = protocol["damping_q8"]
                    steps = protocol["physical_horizon_ticks"] // ticks
                    states = [list(row) for row in protocol["initial_states_q24"]]
                    low, high, denominator = reference.factors(
                        ticks, damping, rotation, protocol["bound_fraction_bits"]
                    )
                    lower = upper = 2 * scale * denominator
                    first_collision = None
                    with (output / (case + ".csv")).open("x", newline="") as handle:
                        writer = None
                        for step in range(1, steps + 1):
                            previous = states
                            states = native.step(
                                states, ticks, damping, rotation, case, step
                            )
                            expected = reference.solve(
                                previous, ticks, damping, rotation
                            )
                            reference.require(
                                states == expected, "Fraction/native output differs"
                            )
                            lower, upper = reference.next_bounds(
                                lower, upper, low, high, denominator
                            )
                            gap_squared = sum(
                                (x - y) ** 2 for x, y in zip(*states, strict=True)
                            )
                            reference.require(
                                lower * lower
                                <= gap_squared * denominator * denominator
                                <= upper * upper,
                                "quantized history gap is outside its integer enclosure",
                            )
                            reference.require(
                                all(
                                    sum(x * x for x in row) <= (8 * scale) ** 2
                                    for row in states
                                ),
                                "native state is outside its existing ABI radius",
                            )
                            if states[0] == states[1] and first_collision is None:
                                first_collision = step
                            row = dict(
                                step=step,
                                ticks=ticks,
                                rotation_q8=rotation,
                                positive_x_q24=states[0][0],
                                positive_y_q24=states[0][1],
                                negative_x_q24=states[1][0],
                                negative_y_q24=states[1][1],
                                gap_squared_q48=gap_squared,
                                lower_numerator=lower,
                                upper_numerator=upper,
                                bound_denominator=denominator,
                                **reference.describe(ticks, damping, rotation, step),
                            )
                            if writer is None:
                                writer = csv.DictWriter(handle, fieldnames=list(row))
                                writer.writeheader()
                            writer.writerow(row)
                    summaries.append(
                        {
                            "case": case,
                            "steps": steps,
                            "final_states_q24": states,
                            "first_actual_collision_step": first_collision,
                            "final": row,
                            "q_low_numerator": low,
                            "q_high_numerator": high,
                            "q_denominator": denominator,
                        }
                    )
        finally:
            trace.flush()
            os.fsync(trace.fileno())
            write(
                output / "NATIVE_COST.json",
                {
                    "attempted_calls": native.attempts,
                    "returned_calls": native.returns,
                    "accepted_status_calls": native.accepted_status,
                    "validated_abi_calls": native.validated_frames,
                    "native_ns": native.native_ns,
                    "cell_updates_with_success_status": 2 * native.accepted_status,
                    "validated_cell_updates": 2 * native.validated_frames,
                    "validated_coordinate_updates": 4 * native.validated_frames,
                    "training_runs": 0,
                    "teacher_labels": 0,
                    "scientific_seeds": 0,
                },
            )
    reference.require(
        native.attempts
        == native.returns
        == native.accepted_status
        == native.validated_frames
        == protocol["expected_native_calls"],
        "fixed successful call budget differs",
    )
    return summaries


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--manifest", type=Path, required=True)
    parser.add_argument("--source-pin", required=True)
    parser.add_argument("--library", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    output = args.output.resolve()
    source = Path(__file__).resolve().parent
    if output == source or source in output.parents:
        raise ValueError("result must be outside frozen source")
    output.mkdir(parents=True, exist_ok=False)
    started, cpu = time.monotonic_ns(), time.process_time_ns()
    record = {
        "schema": "hepta.memory-resolution.run.v1",
        "status": "STARTED",
        "argv": sys.argv,
        "source_pin": args.source_pin,
        "utc_start": datetime.datetime.now(datetime.UTC).isoformat(),
        "python": sys.version,
        "executable": sys.executable,
    }
    write(output / "ATTEMPT.json", record)
    protocol = None
    error = None
    retained_library = output / "libtemporal_be_q24.so"
    try:
        manifest, verified = verify(args.manifest, args.source_pin)
        protocol = json.loads(verified["protocol.json"])
        if digest(args.library) != protocol["forward_library_sha256"]:
            raise ValueError("forward library differs before execution")
        shutil.copyfile(args.library, retained_library)
        if digest(retained_library) != protocol["forward_library_sha256"]:
            raise ValueError("retained forward library differs")
        record["library_bytes_copied"] = retained_library.stat().st_size
        write(output / "SOURCE_MANIFEST.json", manifest)
        write(output / "PROTOCOL.json", protocol)
        reference = load_verified(
            "memory_reference.py", verified["memory_reference.py"]
        )
        native = load_verified("native_trace.py", verified["native_trace.py"])
        summaries = experiment(output, protocol, retained_library, reference, native)
        verify(args.manifest, args.source_pin)
        if any(
            digest(p) != protocol["forward_library_sha256"]
            for p in [args.library, retained_library]
        ):
            raise ValueError("forward library differs after execution")
        write(
            output / "RESULT.json",
            {
                "schema": "hepta.memory-resolution.result.v1",
                "status": "PASS",
                "cases": summaries,
                "source_pin": args.source_pin,
                "library_sha256": protocol["forward_library_sha256"],
                "meaning_of_PASS": "functional byte agreement and exact gap enclosures; no task memory claim",
                "new_training_runs": 0,
                "new_teacher_labels": 0,
                "independent_scientific_seeds": 0,
                "binary64_diagnostics_are_not_formal_bounds": True,
            },
        )
        record["status"] = "PASS"
    except BaseException as exception:  # noqa: BLE001 -- preserve evidence and re-raise after final checks
        error = exception
        record.update(
            status="FAIL",
            error=f"{type(exception).__name__}: {exception}",
            traceback=traceback.format_exc(),
        )
    finally:
        try:
            verify(args.manifest, args.source_pin)
            if protocol is None or any(
                digest(p) != protocol["forward_library_sha256"]
                for p in [args.library, retained_library]
            ):
                raise ValueError("final source/library qualification incomplete")
            record["source_and_library_unchanged"] = True
        except BaseException as exception:  # noqa: BLE001 -- retain postcheck failure and re-raise below
            record.update(
                status="FAIL",
                finalization_error=f"{type(exception).__name__}: {exception}",
            )
            error = error or exception
        usage = resource.getrusage(resource.RUSAGE_SELF)
        record.update(
            utc_end=datetime.datetime.now(datetime.UTC).isoformat(),
            wall_ns=time.monotonic_ns() - started,
            cpu_ns=time.process_time_ns() - cpu,
            process_user_cpu_seconds=usage.ru_utime,
            process_system_cpu_seconds=usage.ru_stime,
        )
        write(output / "RUN.json", record)
    if error is not None:
        raise error


if __name__ == "__main__":
    main()
