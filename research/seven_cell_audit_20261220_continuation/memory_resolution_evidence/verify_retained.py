"""Read recorded memory-resolution bytes; never import or call native code."""

import argparse
import csv
import datetime
import hashlib
import io
import json
import math
import struct
import time
import traceback
from fractions import Fraction
from pathlib import Path


def require(condition, message):
    if not condition:
        raise ValueError(message)


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def load(path, pin=None):
    raw = path.read_bytes()
    if pin is not None:
        require(sha(raw) == pin, "external pin differs: " + str(path))
    return raw


def json_read(path, pin=None):
    return json.loads(load(path, pin))


def integer(value, label):
    require(type(value) is int and value >= 0, "invalid integer: " + label)
    return value


def round_rational(value):
    whole, remainder = divmod(value.numerator, value.denominator)
    return whole + int(2 * remainder >= value.denominator)


def exact_output(states, ticks, damping, rotation):
    # Integer-coordinate implicit equation, independently solved from raw frames.
    real = 65536 + ticks * damping
    imag = ticks * rotation
    determinant = real**2 + imag**2
    return [
        [
            round_rational(Fraction(65536 * (real * x - imag * y), determinant)),
            round_rational(Fraction(65536 * (imag * x + real * y), determinant)),
        ]
        for x, y in states
    ]


def frame(event, before=None):
    require(event["payload_lengths"] == [16, 16, 32], "fixed payload sizes")
    raw = [bytes.fromhex(value) for value in event["before_hex"]]
    require(len(raw) == 3, "three before buffers")
    guard = bytes([0xA7]) * 16
    for item, size in zip(raw, [16, 16, 32], strict=True):
        require(len(item) == size + 32, "buffer and guard sizes")
        require(item[:16] == guard == item[-16:], "before canaries")
    require(raw[1][16:-16] == bytes([0x6D]) * 16, "output initial sentinel")
    if before is None:
        return raw
    require(raw == before, "intent/completion before bytes differ")
    after = [bytes.fromhex(value) for value in event["after_hex"]]
    require(len(after) == 3, "three after buffers")
    for original, item in zip(raw, after, strict=True):
        require(len(original) == len(item), "after buffer sizes")
        require(item[:16] == guard == item[-16:], "after canaries")
    require(after[0] == raw[0] and after[2] == raw[2], "immutable native inputs")
    require(
        event["status"] == 16 and event["abi_checks_passed"] is True, "native status"
    )
    require("error" not in event, "completion error")
    return after


def scalar_diagnostics(ticks, rotation, step):
    delta, lam, omega = ticks / 256, 0.5, rotation / 256
    d = (1 + delta * lam) ** 2 + (delta * omega) ** 2
    phase = math.atan2(delta * omega, 1 + delta * lam)
    radius = math.exp(-step * math.log(d) / 2)
    continuous = math.exp(-lam * step * delta)
    return {
        "elapsed": step * delta,
        "unquantized_be_radius_binary64": radius,
        "continuous_radius_binary64": continuous,
        "unquantized_be_x_binary64": radius * math.cos(step * phase),
        "unquantized_be_y_binary64": radius * math.sin(step * phase),
        "continuous_x_binary64": continuous * math.cos(omega * step * delta),
        "continuous_y_binary64": continuous * math.sin(omega * step * delta),
        "effective_damping_binary64": math.log(d) / (2 * delta),
        "effective_rotation_binary64": phase / delta,
    }


def check_case(summary, rows, events, offset, rotation, ticks):
    case = f"rotation-{rotation}-ticks-{ticks}"
    count, scale, bound_scale = 8192 // ticks, 1 << 24, 1 << 80
    require(summary["case"] == case and summary["steps"] == count, "case order")
    require(len(rows) == count, "complete CSV rows")
    low, high = summary["q_low_numerator"], summary["q_high_numerator"]
    require(type(low) is int and low >= 0 and high == low + 1, "q integer neighbors")
    divisor = (65536 + ticks * 128) ** 2 + (ticks * rotation) ** 2
    numerator = (bound_scale * 65536) ** 2
    require(low**2 * divisor <= numerator < high**2 * divisor, "q enclosure")
    require(high < bound_scale and summary["q_denominator"] == bound_scale, "q scale")
    lower = upper = 2 * scale * bound_scale
    previous = [[scale, 0], [-scale, 0]]
    first_collision = first_zero_bound = first_fixed_point = None
    native_ns = 0
    final = None
    for step, row in enumerate(rows, 1):
        number = offset + step - 1
        intent, completion = events[2 * number : 2 * number + 2]
        for event, phase in ((intent, "dispatch_intent"), (completion, "completion")):
            require(event["phase"] == phase, "ordered intent/completion phases")
            require(event["call_index"] == number, "unique consecutive call index")
            require(event["case"] == case and event["step"] == step, "frame location")
        require("status" not in intent and "after_hex" not in intent, "intent scope")
        before = frame(intent)
        after = frame(completion, before)
        states = [list(x) for x in struct.iter_unpack("<ii", before[0][16:-16])]
        require(states == previous, "trajectory input linkage")
        time_ticks, batch_count = struct.unpack("<QQ", before[2][16:32])
        parameters = list(struct.iter_unpack("<Hhhh", before[2][32:-16]))
        require(time_ticks == ticks and batch_count == 2, "workspace clock/batch")
        require(
            parameters == [(128, rotation, 0, 0)] * 2, "actual workspace coefficients"
        )
        actual = [list(x) for x in struct.iter_unpack("<ii", after[1][16:-16])]
        require(
            actual == exact_output(states, ticks, 128, rotation),
            "exact rational output",
        )
        require(
            all(sum(x * x for x in state) <= (8 * scale) ** 2 for state in actual),
            "radius8",
        )
        gap = sum((a - b) ** 2 for a, b in zip(*actual, strict=True))
        lower = max(0, low * lower // bound_scale - 3 * bound_scale // 2)
        upper = -((-high * upper) // bound_scale) + 3 * bound_scale // 2
        require(lower**2 <= gap * bound_scale**2 <= upper**2, "integer gap interval")
        if lower == 0 and first_zero_bound is None:
            first_zero_bound = step
        if actual[0] == actual[1] and first_collision is None:
            first_collision = step
        if first_collision is not None:
            require(
                actual[0] == actual[1], "collision persists under identical updates"
            )
        if actual == states and first_fixed_point is None:
            first_fixed_point = step
        if first_fixed_point is not None:
            require(actual == states, "constant-input fixed point persists")
        exact = {
            "step": step,
            "ticks": ticks,
            "rotation_q8": rotation,
            "positive_x_q24": actual[0][0],
            "positive_y_q24": actual[0][1],
            "negative_x_q24": actual[1][0],
            "negative_y_q24": actual[1][1],
            "gap_squared_q48": gap,
            "lower_numerator": lower,
            "upper_numerator": upper,
            "bound_denominator": bound_scale,
        }
        diagnostic = scalar_diagnostics(ticks, rotation, step)
        require(set(row) == set(exact) | set(diagnostic), "CSV complete fields")
        for key, value in exact.items():
            require(int(row[key]) == value, "CSV exact field: " + key)
        for key, value in diagnostic.items():
            require(
                math.isfinite(float(row[key]))
                and math.isclose(float(row[key]), value, rel_tol=5e-12, abs_tol=1e-15),
                "binary64 descriptive field: " + key,
            )
        final = {**exact, **{key: float(row[key]) for key in diagnostic}}
        previous = actual
        native_ns += integer(completion["native_ns"], "native_ns")
    require(summary["final_states_q24"] == previous, "summary final states")
    require(
        summary["first_actual_collision_step"] == first_collision,
        "first actual collision",
    )
    require(summary["final"] == final, "summary full final CSV row")
    return {
        "case": case,
        "steps": count,
        "final_states_q24": previous,
        "gap_squared_q48": final["gap_squared_q48"],
        "first_actual_collision_step": first_collision,
        "first_zero_lower_bound_step": first_zero_bound,
        "first_pair_fixed_point_step": first_fixed_point,
        "native_ns": native_ns,
        "effective_damping_binary64": final["effective_damping_binary64"],
        "effective_rotation_binary64": final["effective_rotation_binary64"],
        "new_native_calls": 0,
        "new_labels": 0,
    }


def review(args, snapshots):
    manifest = json_read(args.manifest, args.source_pin)
    names = {row["path"] for row in manifest["files"]}
    require(len(names) == len(manifest["files"]) == 6, "six-source manifest")
    require(
        {p.name for p in args.source_root.iterdir() if p.is_file()} == names,
        "source closure",
    )
    for entry in manifest["files"]:
        path = args.source_root / entry["path"]
        require(
            path.resolve().parent == args.source_root and not path.is_symlink(),
            "source path",
        )
        raw = load(path, entry["sha256"])
        require(len(raw) == entry["bytes"], "source byte length")
        snapshots[path] = sha(raw)
    snapshots[args.manifest] = sha(load(args.manifest))
    protocol = json_read(args.source_root / "protocol.json")
    expected = {
        "state_scale": 1 << 24,
        "damping_q8": 128,
        "rotation_q8": [0, 768],
        "ticks_q8": [16, 64, 256, 512],
        "physical_horizon_ticks": 8192,
        "initial_states_q24": [[1 << 24, 0], [-(1 << 24), 0]],
        "drive_q12": [0, 0],
        "bound_fraction_bits": 80,
        "expected_native_calls": 1376,
        "expected_cell_updates": 2752,
        "expected_coordinate_updates": 5504,
        "training_runs": 0,
        "teacher_labels": 0,
        "scientific_seed_count": 0,
    }
    require(
        all(protocol[key] == value for key, value in expected.items()), "fixed protocol"
    )
    pins = json_read(args.pins, args.pins_sha256)
    require(pins["source_pin"] == args.source_pin, "root pin source binding")
    snapshots[args.pins] = sha(load(args.pins))
    names = [
        "RESULT.json",
        "RUN.json",
        "NATIVE_COST.json",
        "NATIVE_TRACE.jsonl",
        "SOURCE_MANIFEST.json",
        "PROTOCOL.json",
        "ATTEMPT.json",
        "libtemporal_be_q24.so",
    ]
    cases = [(r, t) for r in (0, 768) for t in (16, 64, 256, 512)]
    names += [f"rotation-{r}-ticks-{t}.csv" for r, t in cases]
    entries = {row["path"]: row for row in pins["files"]}
    require(
        set(entries) == set(names) and len(entries) == len(pins["files"]),
        "all16 external pins",
    )
    raw = {}
    for name in names:
        path = args.root / name
        require(not path.is_symlink(), "retained evidence is not a symlink")
        raw[name] = load(path, entries[name]["sha256"])
        require(len(raw[name]) == entries[name]["bytes"], "retained byte length")
        snapshots[path] = sha(raw[name])
    require(
        json.loads(raw["SOURCE_MANIFEST.json"]) == manifest, "retained source manifest"
    )
    require(json.loads(raw["PROTOCOL.json"]) == protocol, "retained protocol")
    require(
        sha(raw["libtemporal_be_q24.so"]) == protocol["forward_library_sha256"],
        "retained library",
    )
    result, run, cost = [
        json.loads(raw[name])
        for name in ("RESULT.json", "RUN.json", "NATIVE_COST.json")
    ]
    attempt = json.loads(raw["ATTEMPT.json"])
    require(result["status"] == run["status"] == "PASS", "result and final RUN PASS")
    require(
        run["source_and_library_unchanged"] is True, "final source/library postcheck"
    )
    require(
        all(x["source_pin"] == args.source_pin for x in (result, run, attempt)),
        "source pin chain",
    )
    require(attempt["status"] == "STARTED", "initial attempt record")
    require(
        run["argv"] == attempt["argv"] and run["utc_start"] == attempt["utc_start"],
        "same run",
    )
    require(
        run["library_bytes_copied"] == len(raw["libtemporal_be_q24.so"]),
        "retained library size",
    )
    require(
        result["library_sha256"] == protocol["forward_library_sha256"],
        "result library identity",
    )
    require(len(result["cases"]) == 8, "all eight cases retained")
    require(
        all(
            result[k] == 0
            for k in (
                "new_training_runs",
                "new_teacher_labels",
                "independent_scientific_seeds",
            )
        ),
        "no learning claims",
    )
    events = [json.loads(line) for line in raw["NATIVE_TRACE.jsonl"].splitlines()]
    require(len(events) == 2752, "1376 complete intent/completion pairs")
    reviewed, offset = [], 0
    for summary, (rotation, ticks) in zip(result["cases"], cases, strict=True):
        data = raw[f"rotation-{rotation}-ticks-{ticks}.csv"].decode()
        rows = list(csv.DictReader(io.StringIO(data)))
        checked = check_case(summary, rows, events, offset, rotation, ticks)
        reviewed.append(checked)
        offset += checked["steps"]
    for field in (
        "attempted_calls",
        "returned_calls",
        "accepted_status_calls",
        "validated_abi_calls",
    ):
        require(cost[field] == 1376, "actual cost: " + field)
    require(
        cost["cell_updates_with_success_status"]
        == cost["validated_cell_updates"]
        == 2752,
        "state costs",
    )
    require(cost["validated_coordinate_updates"] == 5504, "coordinate costs")
    require(
        cost["native_ns"] == sum(case["native_ns"] for case in reviewed),
        "trace time ledger",
    )
    require(
        all(
            cost[k] == 0
            for k in ("training_runs", "teacher_labels", "scientific_seeds")
        ),
        "zero training cost",
    )
    integer(run["wall_ns"], "run wall time")
    integer(run["cpu_ns"], "run CPU time")
    return {
        "cases": reviewed,
        "retained_cost": cost,
        "retained_whole_run_wall_ns": run["wall_ns"],
        "retained_whole_run_cpu_ns": run["cpu_ns"],
        "reference_verified_existing_coordinates": 5504,
        "formal_bounds": "integer and exact rational only",
        "binary64_diagnostic_tolerance": {"relative": 5e-12, "absolute": 1e-15},
    }


def main():
    parser = argparse.ArgumentParser()
    for name in ("root", "source-root", "manifest", "pins", "output"):
        parser.add_argument("--" + name, type=Path, required=True)
    for name in ("source-pin", "pins-sha256"):
        parser.add_argument("--" + name, required=True)
    args = parser.parse_args()
    for name in ("root", "source_root", "manifest", "pins", "output"):
        setattr(args, name, getattr(args, name).resolve())
    require(
        all(
            args.output != p and p not in args.output.parents
            for p in (args.root, args.source_root)
        ),
        "review output outside science",
    )
    args.output.mkdir(parents=True, exist_ok=False)
    started, cpu = time.perf_counter_ns(), time.process_time_ns()
    snapshots, error = {}, None
    checker = Path(__file__).resolve()
    snapshots[checker] = sha(load(checker))
    record = {
        "schema": "hepta.memory-resolution.independent-readonly-review.v1",
        "status": "STARTED",
        "utc_start": datetime.datetime.now(datetime.UTC).isoformat(),
        "inputs": {key: str(value) for key, value in vars(args).items()},
        "checker_sha256": snapshots[checker],
        "new_native_calls": 0,
        "new_labels_or_samples": 0,
        "imports_of_scientific_implementation": 0,
    }
    try:
        record.update(review(args, snapshots))
        record["status"] = "PASS"
    except Exception as exception:  # noqa: BLE001 -- retain evidence and re-raise after final checks
        error = exception
        record.update(
            status="FAIL",
            error=f"{type(exception).__name__}: {exception}",
            traceback=traceback.format_exc(),
        )
    finally:
        unchanged, read_errors = {}, {}
        for path, pin in snapshots.items():
            try:
                unchanged[str(path)] = sha(load(path)) == pin
            except OSError as exception:
                unchanged[str(path)] = False
                read_errors[str(path)] = f"{type(exception).__name__}: {exception}"
        if not all(unchanged.values()):
            record["status"] = "FAIL"
            error = error or ValueError("read-only inputs changed")
        record.update(
            source_and_inputs_unchanged=all(unchanged.values()),
            reviewed_input_sha256={str(path): pin for path, pin in snapshots.items()},
            unchanged=unchanged,
            postcheck_read_errors=read_errors,
            utc_end=datetime.datetime.now(datetime.UTC).isoformat(),
            wall_ns=time.perf_counter_ns() - started,
            cpu_ns=time.process_time_ns() - cpu,
        )
        with (args.output / "RESULT.json").open("x") as handle:
            json.dump(record, handle, sort_keys=True, indent=2, allow_nan=False)
            handle.write("\n")
    if error:
        raise error


if __name__ == "__main__":
    main()
