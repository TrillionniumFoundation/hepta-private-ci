"""Compare actual compiled fields with the direct analytic HCSN implementation.

No weights or thresholds are changed. All implementations receive the same
frozen numeric workload; reported choices apply only to this specified workload.
"""

from datetime import datetime, timezone
import hashlib
import importlib.metadata
import json
from pathlib import Path
import platform
import time

import numpy as np

from .benchmark_reference import (AnalyticRuleOracle, analytic_field,
                                  indexed_candidate, indexed_step)
from .benchmarks import field_probes, trajectory_probes
from .compact import CompactProgrammableStem
from .model import AnalyticStem, StructuredStem


def _digest_cases(cases):
    return hashlib.sha256(json.dumps([vars(case) for case in cases], sort_keys=True,
                                    allow_nan=False).encode()).hexdigest()


def _latencies(values):
    micros = np.asarray(values, dtype=np.float64) / 1000
    return dict(calls=len(values), total_seconds=float(np.sum(micros) / 1e6),
                mean_microseconds=float(np.mean(micros)),
                median_microseconds=float(np.median(micros)),
                p95_microseconds=float(np.quantile(micros, .95)),
                minimum_microseconds=float(np.min(micros)),
                maximum_microseconds=float(np.max(micros)))


def _time_fields(function, probes, expected, protocol, repeats):
    prepared = [(case.role, np.asarray(case.coordinates, dtype=np.float64)) for case in probes]
    warmups = min(28, len(prepared))
    for index in np.linspace(0, len(prepared) - 1, warmups, dtype=int):
        role, coordinates = prepared[index]
        function(role, coordinates.copy())
    latencies, per_pass_seconds = [], []
    maximum_error = 0.0
    point_errors = np.zeros(len(probes))
    pass_flags = np.ones(len(probes), dtype=bool)
    atol, rtol = protocol["field_absolute_tolerance"], protocol["field_relative_tolerance"]
    for _ in range(repeats):
        pass_nanoseconds = 0
        for index, (role, coordinates) in enumerate(prepared):
            values = coordinates.copy()
            started = time.perf_counter_ns()
            actual = np.asarray(function(role, values), dtype=np.float64)
            elapsed = time.perf_counter_ns() - started
            latencies.append(elapsed)
            pass_nanoseconds += elapsed
            if actual.shape != (14,) or not np.all(np.isfinite(actual)):
                raise ValueError("implementation produced nonfinite or malformed field")
            error = np.abs(actual - expected[index])
            point_errors[index] = max(point_errors[index], float(np.max(error)))
            maximum_error = max(maximum_error, float(np.max(error)))
            pass_flags[index] &= bool(np.all(error <= atol + rtol * np.abs(expected[index])))
        per_pass_seconds.append(pass_nanoseconds / 1e9)
    return dict(sample_count=len(probes), measured_repeats=repeats,
                measured_calls=len(latencies), warmup_calls=warmups,
                workload_order="frozen probe order, grouped by family",
                latency=_latencies(latencies), per_pass_seconds=per_pass_seconds,
                absolute_tolerance=atol, relative_tolerance=rtol,
                passed_cases=int(np.count_nonzero(pass_flags)),
                all_passed=bool(np.all(pass_flags)),
                maximum_absolute_error=maximum_error,
                mean_point_maximum_error=float(np.mean(point_errors)),
                p95_point_maximum_error=float(np.quantile(point_errors, .95)))


def _numeric_step(result):
    state = result["state"]
    if isinstance(state, dict):
        vector = [state[key] for key in ("x", "v", "b")]
    elif hasattr(state, "as_tuple"):
        vector = state.as_tuple()
    else:
        vector = state
    observation = [result[key] for key in ("margin", "risk", "call")]
    observation.extend(result["outputs"])
    array = np.concatenate((np.asarray(vector, dtype=np.float64),
                            np.asarray(observation, dtype=np.float64)))
    if array.shape != (20,) or not np.all(np.isfinite(array)):
        raise ValueError("implementation produced nonfinite or malformed step")
    return array


def _trajectory_reference(cases):
    oracle = AnalyticRuleOracle()
    reference = []
    for case in cases:
        state = None
        history = []
        for coordinates in case.coordinates:
            result = oracle.step(case.role, np.asarray(coordinates), state)
            history.append(_numeric_step(result))
            state = result["state"]
        reference.append(np.asarray(history))
    return reference


def _time_trajectories(function, cases, reference, protocol):
    latencies, errors = [], []
    passed = 0
    atol = protocol["trajectory_absolute_tolerance"]
    rtol = protocol["trajectory_relative_tolerance"]
    for case, expected in zip(cases, reference):
        state = None
        trajectory_passed = True
        for index, coordinates in enumerate(case.coordinates):
            values = np.asarray(coordinates, dtype=np.float64)
            started = time.perf_counter_ns()
            result = function(case.role, values, state)
            latencies.append(time.perf_counter_ns() - started)
            actual = _numeric_step(result)
            error = np.abs(actual - expected[index])
            errors.append(error)
            trajectory_passed &= bool(np.all(error <= atol + rtol * np.abs(expected[index])))
            state = result["state"]
        passed += int(trajectory_passed)
    error_array = np.asarray(errors)
    return dict(trajectory_count=len(cases), measured_calls=len(latencies),
                latency=_latencies(latencies), passed_trajectories=passed,
                all_passed=passed == len(cases),
                absolute_tolerance=atol, relative_tolerance=rtol,
                maximum_state_absolute_error=float(np.max(error_array[:, :3])),
                maximum_observation_absolute_error=float(np.max(error_array[:, 3:])),
                state_propagation="each implementation uses its own previous state",
                warmup_note="field timings run first; each trajectory starts from its own initial state")


def compare(model_directories, *, compact_directory=None, field_repeats=3,
            include_trajectories=True):
    """Return a complete comparison without modifying any checkpoint.

    File-integrity verification reads checkpoint bytes before timing, so this
    experiment does not claim cold operating-system caches or cold disk latency.
    """
    if type(field_repeats) is not int or not 1 <= field_repeats <= 10:
        raise ValueError("field_repeats must be an integer in [1,10]")
    directories = [Path(directory).resolve() for directory in model_directories]
    compact_path = None if compact_directory is None else Path(compact_directory).resolve()
    persisted_paths = directories + ([] if compact_path is None else [compact_path])
    if not persisted_paths or len(set(persisted_paths)) != len(persisted_paths):
        raise ValueError("at least one distinct existing checkpoint directory required")
    started = time.perf_counter()
    source_dir = Path(__file__).resolve().parent
    protocol_path = (source_dir.parents[2] / "research" / "hcsn_foundation_20261227"
                     / "independent_benchmark_protocol.json")
    protocol = json.loads(protocol_path.read_text(encoding="utf-8"))
    probes = field_probes()
    cases = trajectory_probes()
    if (_digest_cases(probes) != protocol["field_input_sha256"]
            or _digest_cases(cases) != protocol["trajectory_input_sha256"]):
        raise ValueError("frozen workload digest mismatch")
    expected = np.asarray([analytic_field(case.role, case.coordinates) for case in probes])
    trajectory_reference = _trajectory_reference(cases) if include_trajectories else None
    rows = []
    implementations = [("direct_analytic", None, AnalyticStem)]
    if compact_path is not None:
        implementations.append(("compact_programmable", compact_path, CompactProgrammableStem))
    implementations.extend(("constructed_parameter_field", directory, StructuredStem)
                           for directory in directories)
    for implementation, directory, model_type in implementations:
        load_started = time.perf_counter()
        model = model_type() if directory is None else model_type(directory)
        load_seconds = time.perf_counter() - load_started
        try:
            row = dict(
                implementation=implementation,
                label="analytic" if directory is None else model.metadata["label"],
                checkpoint_directory=None if directory is None else str(directory),
                checkpoint_loading_seconds=load_seconds,
                loading_scope="construct fixed physical solver" if directory is None
                else "verify all checkpoint bytes, read profile and local coefficients",
                stored_parameter_count=None if directory is None
                else model.reader.manifest["counts"]["parameter_scalars"],
                checkpoint_physical_bytes=0 if directory is None
                else model.reader.manifest["counts"]["physical_bytes"],
                parameter_count_note="analytic implementation uses source constants; zero bytes means no checkpoint file"
                if directory is None else "actual verified manifest, no dense-equivalent parameter count",
                fields=_time_fields(indexed_candidate(model), probes, expected, protocol, field_repeats))
            if include_trajectories:
                row["trajectories"] = _time_trajectories(
                    indexed_step(model), cases, trajectory_reference, protocol)
            row["all_measured_error_gates_passed"] = bool(
                row["fields"]["all_passed"] and
                (not include_trajectories or row["trajectories"]["all_passed"]))
            if directory is not None:
                row["model_digest"] = model.model_digest
                row["compiler_source_sha256"] = model.metadata.get("compiler_source_sha256")
                row["mmap_cache_chunk_limit"] = model.reader.cache_chunks
            rows.append(row)
        finally:
            if directory is not None:
                model.reader.close()
    analytic = rows[0]
    for row in rows:
        row["field_median_latency_ratio_to_analytic"] = (
            row["fields"]["latency"]["median_microseconds"]
            / analytic["fields"]["latency"]["median_microseconds"])
        if include_trajectories:
            row["step_median_latency_ratio_to_analytic"] = (
                row["trajectories"]["latency"]["median_microseconds"]
                / analytic["trajectories"]["latency"]["median_microseconds"])
    eligible = [row for row in rows if row["all_measured_error_gates_passed"]]
    field_winner = min(eligible, key=lambda row: row["fields"]["latency"]["median_microseconds"]) if eligible else None
    step_winner = (min(eligible, key=lambda row: row["trajectories"]["latency"]["median_microseconds"])
                   if eligible and include_trajectories else None)
    return dict(
        schema="hepta.hcsn.implementation-comparison.v1",
        execution_utc=datetime.now(timezone.utc).isoformat(), client_date="2026-12-27",
        benchmark_protocol=protocol, trajectory_timing_included=include_trajectories,
        implementations=rows,
        fastest_eligible_field_implementation=None if field_winner is None else field_winner["label"],
        fastest_eligible_step_implementation=None if step_winner is None else step_winner["label"],
        selection_scope="lowest measured median CPU latency among implementations meeting frozen numeric error gates",
        selection_limits="fixed declared functions only; no inference about semantic knowledge, other tasks or edit-storage capacity",
        cache_notes=[
            "Checkpoint verification scans all bytes before measured queries and warms operating-system caches.",
            "No operating-system cache flush, process restart or device-cache control is performed.",
            "Fields receive 28 unmeasured warmup calls, then identical frozen ordered probes per pass.",
            "The same reader is reused across passes; mmap cache retains at most its declared chunk count.",
            "Latency includes Python/model overhead; this is not a GPU, hardware-energy or compiler-kernel benchmark."],
        versions=dict(python=platform.python_version(), numpy=np.__version__,
                      scipy=importlib.metadata.version("scipy"), machine=platform.machine()),
        source_sha256={name: hashlib.sha256((source_dir / name).read_bytes()).hexdigest()
                       for name in ("compare_implementations.py", "program.py", "model.py", "compact.py",
                                    "benchmarks.py", "benchmark_reference.py", "hcsn_adapter.py")},
        total_seconds=time.perf_counter() - started,
        gradient_steps=0, optimizer_steps=0, weights_modified=False,
        semantic_generalization_measured=False)


def main():
    import argparse
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--model", action="append", default=[],
                        help="existing checkpoint directory; repeat for each scale")
    parser.add_argument("--compact", help="existing compact programmable checkpoint")
    parser.add_argument("--output", required=True, help="new comparison JSON file")
    parser.add_argument("--field-repeats", type=int, default=3)
    parser.add_argument("--fields-only", action="store_true")
    args = parser.parse_args()
    output = Path(args.output).resolve()
    directories = args.model + ([] if args.compact is None else [args.compact])
    if any(Path(directory).resolve() in output.parents for directory in directories):
        raise ValueError("comparison output must be outside immutable checkpoints")
    if output.exists():
        raise FileExistsError(output)
    output.parent.mkdir(parents=True, exist_ok=True)
    report = compare(args.model, compact_directory=args.compact, field_repeats=args.field_repeats,
                     include_trajectories=not args.fields_only)
    with output.open("x", encoding="utf-8") as stream:
        json.dump(report, stream, indent=2, sort_keys=True, allow_nan=False)
        stream.write("\n")
    print(json.dumps(dict(
        output=str(output), implementations=len(report["implementations"]),
        fastest_eligible_field=report["fastest_eligible_field_implementation"],
        fastest_eligible_step=report["fastest_eligible_step_implementation"],
        seconds=report["total_seconds"]), sort_keys=True))


if __name__ == "__main__":
    main()
