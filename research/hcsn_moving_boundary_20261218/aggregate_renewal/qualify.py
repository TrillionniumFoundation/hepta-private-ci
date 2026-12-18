"""Frozen small forward-parity, domain and aggregate-budget panel."""

import argparse
import hashlib
import json
import math
import os
import re
import sys
import time
import traceback
from datetime import UTC, datetime
from pathlib import Path
from unittest.mock import patch

for thread_key in ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "MKL_NUM_THREADS"):
    os.environ[thread_key] = "1"

import numpy as np
import scipy

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from moving_boundary import killed_kernel
from renewal_transport import renewal_transport
from renewal_vjp.manual import RenewalProfile

import aggregate_renewal.forward as aggregate


def clean(value):
    if isinstance(value, dict):
        return {key: clean(item) for key, item in value.items()}
    if isinstance(value, (list, tuple)):
        return [clean(item) for item in value]
    if isinstance(value, np.ndarray):
        return clean(value.tolist())
    if isinstance(value, np.generic):
        return clean(value.item())
    if isinstance(value, float) and not math.isfinite(value):
        return {"nonfinite": str(value)}
    return value


def write(path, value):
    with path.open("x", encoding="utf-8") as stream:
        json.dump(clean(value), stream, indent=2, allow_nan=False)
        stream.write("\n")


def close(protocol, left, right):
    return bool(
        np.allclose(
            left,
            right,
            atol=protocol["acceptance"]["absolute_tolerance"],
            rtol=protocol["acceptance"]["relative_tolerance"],
        )
    )


def profile_parameters(protocol, case):
    return {
        "times": case["times"],
        "refractory": case["refractory"],
        **{
            key: protocol["parameters"][key]
            for key in ("nodes", "cutoff", "mass_tolerance", "array_budget_bytes")
        },
    }


def physical_parameters(protocol):
    return [
        protocol["parameters"][key]
        for key in ("initial_margin", "reset_margin", "drift", "sigma")
    ]


def cohort_superposition(profile, boundary, physical, old_intensity):
    """Keep cohorts separate, then combine with the original event weights."""
    initial, reset, drift, sigma = physical
    n, m = len(profile.times) - 1, profile.nodes
    cohort = np.zeros((n + 1, m))
    combined = np.zeros_like(cohort)
    rates = drift - np.diff(boundary) / profile.dt
    for index, rate in enumerate(rates):
        if index == 0:
            cohort[0] = killed_kernel(initial, profile.grid, rate, sigma, profile.dt)
        else:
            kernel = killed_kernel(
                profile.grid[:, None], profile.grid[None, :], rate, sigma, profile.dt
            )
            cohort[: index + 1] = (cohort[: index + 1] * profile.weights) @ kernel
        cohort[index + 1] = killed_kernel(reset, profile.grid, rate, sigma, profile.dt)
        combined[index + 1] = cohort[0]
        if index >= profile.delay_steps:
            event_weights = (
                profile.dt * old_intensity[: index - profile.delay_steps + 1]
            )
            combined[index + 1] += (
                event_weights @ cohort[profile.delay_steps + 1 : index + 2]
            )
    return combined


def case_check(protocol, case):
    settings = profile_parameters(protocol, case)
    profile = aggregate.AggregateProfile(**settings)
    old_profile = RenewalProfile(**settings)
    physical = physical_parameters(protocol)
    tape = aggregate.evaluate(profile, case["boundary"], *physical)
    old = renewal_transport(
        old_profile.times,
        case["boundary"],
        *physical,
        old_profile.refractory,
        nodes=old_profile.nodes,
        cutoff=old_profile.cutoff,
        mass_tolerance=old_profile.mass_tolerance,
    )
    reference_density = cohort_superposition(
        old_profile, np.asarray(case["boundary"]), physical, old["event_intensity"]
    )
    first_reset = profile.delay_steps + 2
    prefix = min(first_reset, len(tape.intensity))
    first_reset_increment = (
        float(
            tape.intensity[first_reset] - old["initial_first_hit_density"][first_reset]
        )
        if first_reset < len(tape.intensity)
        else None
    )
    checks = {
        "intensity_parity": close(protocol, tape.intensity, old["event_intensity"]),
        "count_parity": close(protocol, tape.mean_count, old["mean_count"]),
        "all_density_rows": close(protocol, tape.density, reference_density),
        "pre_reset_support": close(
            protocol, tape.intensity[:prefix], old["initial_first_hit_density"][:prefix]
        ),
        "reset_support": first_reset_increment is not None
        and first_reset_increment > protocol["acceptance"]["first_reinjection_minimum"]
        if case["reinjection_expected"]
        else close(protocol, tape.intensity, old["initial_first_hit_density"]),
        "read_only_arrays": all(
            not value.flags.writeable
            for value in (
                profile.times,
                profile.grid,
                profile.weights,
                tape.boundary,
                tape.density,
                tape.intensity,
            )
        ),
        "saved_density_bytes": tape.diagnostics["saved_density_bytes"]
        == 8 * len(profile.times) * profile.nodes,
        "retained_budget": tape.diagnostics["retained_array_bytes"]
        <= profile.estimated_array_bytes,
    }
    variants = {}
    for name in ("boundary_shift", "drift_and_boundary_velocity_shift"):
        boundary = np.array(case["boundary"], dtype=float)
        changed = physical.copy()
        shift = protocol["invariances"][name]
        if name == "boundary_shift":
            boundary += shift
        else:
            boundary += shift * profile.times
            changed[2] += shift
        moved = aggregate.evaluate(profile, boundary, *changed)
        passed = (
            close(protocol, moved.intensity, tape.intensity)
            and close(protocol, moved.mean_count, tape.mean_count)
            and close(protocol, moved.density, tape.density)
        )
        variants[name] = {
            "intensity": moved.intensity,
            "mean_count": moved.mean_count,
            "maximum_intensity_error": float(
                np.max(abs(moved.intensity - tape.intensity))
            ),
            "maximum_density_error": float(np.max(abs(moved.density - tape.density))),
            "passed": passed,
        }
        checks[name] = passed
    return {
        "name": case["name"],
        "case": case,
        "checks": checks,
        "intensity": tape.intensity,
        "old_intensity": old["event_intensity"],
        "mean_count": tape.mean_count,
        "old_mean_count": old["mean_count"],
        "density": tape.density,
        "cohort_superposition_density": reference_density,
        "maximum_intensity_error": float(
            np.max(abs(tape.intensity - old["event_intensity"]))
        ),
        "maximum_density_error": float(np.max(abs(tape.density - reference_density))),
        "count_absolute_error": abs(tape.mean_count - old["mean_count"]),
        "first_reset_index": first_reset,
        "first_reset_increment": first_reset_increment,
        "terminal_grid_mass": tape.diagnostics["terminal_grid_mass"],
        "old_active_mass": old["active_mass"],
        "terminal_mass_note": "Separate quantities; no equality or inherited conservation claim.",
        "old_profile_estimated_bytes": old_profile.estimated_array_bytes,
        "diagnostics": tape.diagnostics,
        "invariances": variants,
        "passed": all(checks.values()),
    }


class TrainableConfiguration:
    requires_grad = True


def domain_check(protocol, specification):
    case = protocol["cases"][2]
    settings = profile_parameters(protocol, case)
    physical = physical_parameters(protocol)
    boundary = np.array(case["boundary"], dtype=float)
    name = specification["name"]
    if name == "nonuniform_times":
        settings["times"] = np.array(case["times"], dtype=float)
        settings["times"][1] += 0.01
    elif name == "misaligned_delay":
        settings["refractory"] = 0.25
    elif name == "nonpositive_reset":
        physical[1] = 0.0
    elif name == "nonfinite_boundary":
        boundary[1] = np.nan
    elif name == "nonpositive_sigma":
        physical[3] = 0.0
    elif name == "wrong_boundary_shape":
        boundary = boundary[:-1]
    elif name == "unsupported_tiny_sigma":
        physical[3] = specification["sigma"]
    elif name == "unresolved_spatial_grid":
        settings["nodes"] = specification["nodes"]
    elif name == "trainable_times_configuration":
        settings["times"] = TrainableConfiguration()
    elif name == "trainable_refractory_configuration":
        settings["refractory"] = TrainableConfiguration()
    else:
        raise RuntimeError("unknown frozen domain check")
    expected = {"ValueError": ValueError, "ArithmeticError": ArithmeticError}[
        specification["expected_exception"]
    ]
    try:
        profile = aggregate.AggregateProfile(**settings)
        aggregate.evaluate(profile, boundary, *physical)
    except Exception as error:  # noqa: BLE001 - retain unexpected domain failures
        return {
            "name": name,
            "exception_type": type(error).__name__,
            "message": str(error),
            "passed": isinstance(error, expected),
        }
    return {"name": name, "passed": False, "error": "unexpectedly accepted"}


def budget_check(protocol):
    spec = protocol["budget"]
    times = np.linspace(0, spec["horizon"], spec["intervals"] + 1)
    settings = {
        "times": times,
        "refractory": spec["refractory"],
        "nodes": spec["nodes"],
        "cutoff": protocol["parameters"]["cutoff"],
        "mass_tolerance": protocol["parameters"]["mass_tolerance"],
        "array_budget_bytes": spec["shared_budget_bytes"],
    }
    old_rejection = {"passed": False, "error": "old profile unexpectedly accepted"}
    try:
        RenewalProfile(**settings)
    except MemoryError as error:
        old_rejection = {
            "passed": str(spec["old_profile_estimate_bytes"]) in str(error),
            "exception_type": type(error).__name__,
            "message": str(error),
        }
    profile = aggregate.AggregateProfile(**settings)
    exact = aggregate.AggregateProfile(
        **{**settings, "array_budget_bytes": spec["new_estimate_bytes"]}
    )
    below = {"passed": False, "error": "below-estimate profile unexpectedly accepted"}
    with patch.object(
        aggregate,
        "quadrature_grid",
        side_effect=AssertionError(
            "quadrature must not be allocated before budget rejection"
        ),
    ) as grid_call:
        try:
            aggregate.AggregateProfile(
                **{**settings, "array_budget_bytes": spec["new_estimate_bytes"] - 1}
            )
        except MemoryError as error:
            below = {
                "passed": True,
                "exception_type": type(error).__name__,
                "message": str(error),
            }
        below["quadrature_calls"] = grid_call.call_count
        below["passed"] = below["passed"] and grid_call.call_count == 0
    saved_times = profile.times.copy()
    times[1] += 0.001
    checks = {
        "old_budget_enforced": old_rejection["passed"],
        "new_budget_estimate": profile.estimated_array_bytes
        == spec["new_estimate_bytes"],
        "exact_budget_accepts": exact.estimated_array_bytes == exact.array_budget_bytes,
        "below_budget_rejects_before_grid": below["passed"],
        "fixed_times_copied": np.array_equal(saved_times, profile.times),
        "fixed_times_read_only": not profile.times.flags.writeable,
    }
    return {
        "checks": checks,
        "old_rejection": old_rejection,
        "new_estimated_bytes": profile.estimated_array_bytes,
        "below_estimate_rejection": below,
        "interpretation": spec["interpretation"],
        "passed": all(checks.values()),
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source-commit", required=True)
    parser.add_argument("--output-dir", type=Path, required=True)
    args = parser.parse_args()
    if not re.fullmatch(r"[0-9a-f]{40}", args.source_commit):
        parser.error("source commit must be a full published SHA")
    args.output_dir.mkdir(parents=True, exist_ok=False)
    clock = time.perf_counter()
    protocol = json.loads((HERE / "protocol_v1.json").read_text())
    frozen_path = HERE / "frozen_sources.json"
    frozen = json.loads(frozen_path.read_text())

    def source_hashes():
        return {
            name: hashlib.sha256((ROOT / name).read_bytes()).hexdigest()
            for name in frozen["source_sha256"]
        }

    before = source_hashes()
    result = {
        "source_commit": args.source_commit,
        "started_utc": datetime.now(UTC).isoformat(),
        "protocol": protocol,
        "source_hashes_before": before,
        "frozen_manifest_sha256": hashlib.sha256(frozen_path.read_bytes()).hexdigest(),
        "runtime": {
            "python": sys.version,
            "numpy": np.__version__,
            "scipy": scipy.__version__,
            "bytecode_disabled": sys.dont_write_bytecode,
            "thread_environment": {
                name: os.environ[name]
                for name in (
                    "OPENBLAS_NUM_THREADS",
                    "OMP_NUM_THREADS",
                    "MKL_NUM_THREADS",
                )
            },
        },
        "stages": [],
        "passed": False,
    }
    write(args.output_dir / "started.json", result)
    if before != frozen["source_sha256"]:
        write(
            args.output_dir / "failure.json",
            {
                **result,
                "error": "frozen source manifest mismatch",
                "scientific_stages_run": 0,
            },
        )
        return 1

    def emit(name, call):
        try:
            value = call()
        except Exception as error:  # noqa: BLE001 - preserve every unexpected stage failure
            value = {
                "passed": False,
                "exception_type": type(error).__name__,
                "error": str(error),
                "traceback": traceback.format_exc(),
            }
        item = {"name": name, "result": value}
        write(args.output_dir / f"stage_{len(result['stages']):02d}_{name}.json", item)
        result["stages"].append(item)
        temporary = args.output_dir / "summary.partial.json.tmp"
        write(temporary, result)
        temporary.replace(args.output_dir / "summary.partial.json")
        print(json.dumps({"stage": name, "passed": bool(value["passed"])}), flush=True)

    for case in protocol["cases"]:
        emit("case_" + case["name"], lambda case=case: case_check(protocol, case))
    for specification in protocol["domain_checks"]:
        emit(
            "domain_" + specification["name"],
            lambda specification=specification: domain_check(protocol, specification),
        )
    emit("budget", lambda: budget_check(protocol))
    integrity_errors = []
    after = None
    manifest_after = None
    try:
        after = source_hashes()
    except Exception as error:  # noqa: BLE001 - retain the final summary if a source disappears
        integrity_errors.append(
            {
                "phase": "source_hashes_after",
                "exception_type": type(error).__name__,
                "error": str(error),
                "traceback": traceback.format_exc(),
            }
        )
    try:
        manifest_after = hashlib.sha256(frozen_path.read_bytes()).hexdigest()
    except Exception as error:  # noqa: BLE001 - retain the final summary if the manifest disappears
        integrity_errors.append(
            {
                "phase": "frozen_manifest_after",
                "exception_type": type(error).__name__,
                "error": str(error),
                "traceback": traceback.format_exc(),
            }
        )
    manifest_unchanged = manifest_after == result["frozen_manifest_sha256"]
    result.update(
        {
            "source_hashes_after": after,
            "source_unchanged": before == after,
            "manifest_unchanged": manifest_unchanged,
            "frozen_manifest_sha256_after": manifest_after,
            "post_run_integrity_errors": integrity_errors,
            "finished_utc": datetime.now(UTC).isoformat(),
            "body_seconds": time.perf_counter() - clock,
        }
    )
    result["passed"] = (
        not integrity_errors
        and before == after
        and manifest_unchanged
        and all(stage["result"]["passed"] for stage in result["stages"])
    )
    result["interpretation"] = (
        "Small frozen forward-identity/domain/budget panel. No cusp equivalence, continuum accuracy certificate or performance comparison. Existing scientific results were not rerun or replaced."
    )
    write(args.output_dir / "summary.json", result)
    print(
        json.dumps(
            {
                "passed": result["passed"],
                "stages": len(result["stages"]),
                "source_unchanged": result["source_unchanged"],
            }
        ),
        flush=True,
    )
    return 0 if result["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
