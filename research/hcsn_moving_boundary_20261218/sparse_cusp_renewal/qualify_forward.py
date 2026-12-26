"""Frozen small forward/domain/budget panel for structural cusp cohorts."""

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
from threadpoolctl import threadpool_limits

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from moving_boundary import killed_kernel
from renewal_cusp.cusp import renewal_cusp, sqrt_trapezoid_errors
from renewal_transport import affine_hit_density, renewal_transport

from sparse_cusp_renewal import forward
from sparse_cusp_renewal.forward import SparseCuspProfile, evaluate


def clean(value):
    if isinstance(value, dict):
        return {name: clean(item) for name, item in value.items()}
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


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def failure(error):
    return {
        "passed": False,
        "exception_type": type(error).__name__,
        "error": str(error),
        "traceback": traceback.format_exc(),
    }


def profile_for(protocol, case, **changes):
    kwargs = {
        name: protocol[name]
        for name in ("nodes", "cutoff", "mass_tolerance", "array_budget_bytes")
    }
    kwargs.update(
        {
            "times": protocol["times"],
            "refractory": case["refractory"],
            "macro_indices": protocol["macro_indices"],
        }
    )
    kwargs.update(changes)
    return SparseCuspProfile(**kwargs)


def physical(protocol):
    return [
        protocol[name] for name in ("initial_margin", "reset_margin", "drift", "sigma")
    ]


def unit_reference(tape, macro_index):
    """Replay one bare atom independently of every beta and renewal intensity."""
    profile = tape.profile
    n, m = len(profile.times) - 1, profile.nodes
    release = macro_index + profile.delay_steps
    density, flux = np.zeros((n + 1, m)), np.zeros(n + 1)
    rates = np.repeat(tape.macro_rates, np.diff(profile.macro_indices))
    for index in range(release, n):
        rate = rates[index]
        if index == release:
            flux[index + 1] = affine_hit_density(
                tape.reset_margin, rate, tape.sigma, profile.dt
            )
            density[index + 1] = killed_kernel(
                tape.reset_margin, profile.grid, rate, tape.sigma, profile.dt
            )
        else:
            mass = density[index] * profile.weights
            flux[index + 1] = mass @ affine_hit_density(
                profile.grid, rate, tape.sigma, profile.dt
            )
            kernel = killed_kernel(
                profile.grid[:, None],
                profile.grid[None, :],
                rate,
                tape.sigma,
                profile.dt,
            )
            density[index + 1] = mass @ kernel
    return density, flux


def case_check(protocol, case):
    profile = profile_for(protocol, case)
    tape = evaluate(profile, case["theta"], *physical(protocol))
    spec = protocol["comparison"]
    old_kwargs = {
        name: protocol[name] for name in ("nodes", "cutoff", "mass_tolerance")
    }
    old_args = (profile.times, tape.boundary, *physical(protocol), case["refractory"])
    old = renewal_cusp(*old_args, **old_kwargs)
    parent = renewal_transport(*old_args, **old_kwargs)
    intervals = len(profile.times) - 1
    expected_active = np.array(
        [
            j
            for j in protocol["macro_indices"][1:-1]
            if j + profile.delay_steps < intervals
        ],
        dtype=int,
    )
    structural = set(protocol["macro_indices"][1:-1])
    nonstructural = [j for j in range(intervals + 1) if j not in structural]
    value_atol, value_rtol = (
        spec["old_cusp_j_and_count_atol"],
        spec["old_cusp_j_and_count_rtol"],
    )
    checks = {
        "diagnostic_boundary_matches_fixed_macro_interpolation": bool(
            np.allclose(
                tape.boundary,
                np.interp(
                    np.arange(intervals + 1), protocol["macro_indices"], case["theta"]
                ),
                atol=spec["macro_arithmetic_atol"],
                rtol=0,
            )
        ),
        "complete_intensity_matches_old_cusp": bool(
            np.allclose(
                tape.intensity, old["event_intensity"], atol=value_atol, rtol=value_rtol
            )
        ),
        "corrected_count_matches_old_cusp": bool(
            np.isclose(
                tape.mean_count, old["mean_count"], atol=value_atol, rtol=value_rtol
            )
        ),
        "active_nodes_are_structural_not_beta_selected": np.array_equal(
            profile.active_macro_indices, expected_active
        ),
        "rho_shape_keeps_every_reachable_structural_node": tape.rho.shape
        == (len(expected_active), intervals + 1, profile.nodes),
        "off_structure_beta_exact_zero": bool(np.all(tape.beta[nonstructural] == 0)),
        "initial_state_zero": bool(
            np.all(tape.base_density[0] == 0) and tape.intensity[0] == 0
        ),
        "mean_count_uses_corrected_weights": bool(
            np.isclose(
                tape.mean_count,
                tape.count_weights @ tape.intensity,
                atol=value_atol,
                rtol=value_rtol,
            )
        ),
        "positive_count_weights": bool(np.all(tape.count_weights > 0)),
        "positive_reinjection_gate_reported": tape.diagnostics[
            "minimum_reinjection_weight"
        ]
        > 0,
    }
    units = []
    repeated_rates = np.repeat(tape.macro_rates, np.diff(profile.macro_indices))
    for row, macro_index in enumerate(expected_active):
        reference_density, reference_flux = unit_reference(tape, int(macro_index))
        release = int(macro_index) + profile.delay_steps
        stored_flux = np.zeros(intervals + 1)
        for index in range(release, intervals):
            stored_flux[index + 1] = (
                affine_hit_density(
                    tape.reset_margin, repeated_rates[index], tape.sigma, profile.dt
                )
                if index == release
                else (tape.rho[row, index] * profile.weights)
                @ affine_hit_density(
                    profile.grid, repeated_rates[index], tape.sigma, profile.dt
                )
            )
        old_flux = parent["reset_first_hit_density"][release]
        unit_checks = {
            "zero_through_release_instant": bool(
                np.all(tape.rho[row, : release + 1] == 0)
            ),
            "bare_atom_birth_nonzero": bool(tape.rho[row, release + 1].max() > 0),
            "complete_density_matches_independent_recurrence": bool(
                np.allclose(
                    tape.rho[row],
                    reference_density,
                    atol=spec["unit_density_atol"],
                    rtol=spec["unit_density_rtol"],
                )
            ),
            "complete_flux_matches_independent_recurrence": bool(
                np.allclose(
                    stored_flux,
                    reference_flux,
                    atol=spec["unit_flux_atol"],
                    rtol=spec["unit_flux_rtol"],
                )
            ),
            "complete_flux_matches_old_reset_table": bool(
                np.allclose(
                    stored_flux,
                    old_flux,
                    atol=spec["unit_flux_atol"],
                    rtol=spec["unit_flux_rtol"],
                )
            ),
            "finite_nonnegative_unit_density": bool(
                np.isfinite(tape.rho[row]).all() and np.all(tape.rho[row] >= 0)
            ),
        }
        units.append(
            {
                "macro_index": int(macro_index),
                "release_index": release,
                "beta": tape.beta[macro_index],
                "coefficient_beta_times_J": tape.beta[macro_index]
                * tape.intensity[macro_index],
                "stored_flux": stored_flux,
                "independent_flux": reference_flux,
                "old_reset_table_flux": old_flux,
                "stored_grid_mass_by_time": tape.rho[row] @ profile.weights,
                "maximum_density_difference": float(
                    np.max(abs(tape.rho[row] - reference_density))
                ),
                "maximum_old_flux_difference": float(
                    np.max(abs(stored_flux - old_flux))
                ),
                "checks": unit_checks,
                "passed": all(unit_checks.values()),
            }
        )
    checks["all_unit_cohorts_pass"] = all(item["passed"] for item in units)
    if case["name"] == "flat_zero_beta":
        checks["flat_beta_exact_zero"] = bool(np.all(tape.beta == 0))
        checks["zero_coefficient_does_not_delete_unit_density"] = bool(
            len(expected_active) == 2 and all(np.max(row) > 0 for row in tape.rho)
        )
    if case["name"] == "hump_signed_beta":
        checks["both_beta_signs_retained"] = bool(
            np.any(tape.beta < 0) and np.any(tape.beta > 0)
        )
        checks["late_count_correction_retained"] = bool(
            tape.beta[6] != 0
            and tape.count_weights[6] != profile.dt
            and 6 not in profile.active_macro_indices
        )
    arrays = {
        name: getattr(tape, name)
        for name in (
            "theta",
            "boundary",
            "macro_rates",
            "beta",
            "E",
            "count_weights",
            "base_density",
            "rho",
            "intensity",
        )
    }
    checks["tape_arrays_read_only"] = all(
        not array.flags.writeable for array in arrays.values()
    )
    checks["profile_arrays_read_only"] = all(
        not getattr(profile, name).flags.writeable
        for name in (
            "times",
            "grid",
            "weights",
            "macro_indices",
            "macro_durations",
            "active_macro_indices",
        )
    )
    named_bytes = {name: array.nbytes for name, array in arrays.items()}
    named_bytes.update(
        {
            "profile_" + name: getattr(profile, name).nbytes
            for name in (
                "times",
                "grid",
                "weights",
                "macro_indices",
                "macro_durations",
                "active_macro_indices",
            )
        }
    )
    checks["named_tape_arrays_within_declared_budget"] = (
        sum(named_bytes.values()) <= profile.estimated_array_bytes
    )
    old_rates = tape.drift - np.diff(tape.boundary) / profile.dt
    macro_rates_reference = (
        tape.drift - np.diff(np.asarray(case["theta"])) / profile.macro_durations
    )
    checks["macro_rates_from_endpoint_slopes"] = bool(
        np.allclose(
            tape.macro_rates,
            macro_rates_reference,
            atol=spec["macro_arithmetic_atol"],
            rtol=0,
        )
    )
    return {
        "case": case,
        "new_intensity": tape.intensity,
        "old_cusp_intensity": old["event_intensity"],
        "new_count": tape.mean_count,
        "old_cusp_count": old["mean_count"],
        "maximum_intensity_difference": float(
            np.max(abs(tape.intensity - old["event_intensity"]))
        ),
        "count_difference": tape.mean_count - old["mean_count"],
        "macro_repeated_rates": repeated_rates,
        "old_fine_difference_rates": old_rates,
        "maximum_rate_graph_difference": float(np.max(abs(repeated_rates - old_rates))),
        "new_beta": tape.beta,
        "old_fine_difference_beta": old["diagnostics"]["beta"],
        "count_weights": tape.count_weights,
        "unit_cohorts": units,
        "named_array_bytes": named_bytes,
        "estimated_array_bytes": profile.estimated_array_bytes,
        "diagnostics": tape.diagnostics,
        "checks": checks,
        "passed": all(checks.values()),
    }


def rejected(call, expected, fragment=None):
    try:
        call()
    except Exception as error:  # noqa: BLE001 - record actual rejection rather than discard it
        return {
            "expected_exception": expected.__name__,
            "actual_exception": type(error).__name__,
            "message": str(error),
            "passed": isinstance(error, expected)
            and (fragment is None or fragment in str(error)),
        }
    return {
        "expected_exception": expected.__name__,
        "actual_exception": None,
        "passed": False,
    }


class TrainableConfiguration:
    requires_grad = True


def domain_check(protocol, name):
    case = protocol["cases"][0]
    profile = profile_for(protocol, case)
    theta, params = np.array(case["theta"]), physical(protocol)
    if name == "macro_start":
        return rejected(
            lambda: profile_for(protocol, case, macro_indices=[1, 2, 4, 6, 8]),
            ValueError,
        )
    if name == "macro_end":
        return rejected(
            lambda: profile_for(protocol, case, macro_indices=[0, 2, 4, 6, 7]),
            ValueError,
        )
    if name == "macro_duplicate":
        return rejected(
            lambda: profile_for(protocol, case, macro_indices=[0, 2, 2, 6, 8]),
            ValueError,
        )
    if name == "macro_fractional":
        return rejected(
            lambda: profile_for(protocol, case, macro_indices=[0, 2.5, 4, 6, 8]),
            ValueError,
        )
    if name == "trainable_macro":
        return rejected(
            lambda: profile_for(protocol, case, macro_indices=TrainableConfiguration()),
            ValueError,
        )
    if name == "trainable_times":
        return rejected(
            lambda: profile_for(protocol, case, times=TrainableConfiguration()),
            ValueError,
        )
    if name == "nonuniform_times":
        times = np.array(protocol["times"])
        times[1] += 0.001
        return rejected(lambda: profile_for(protocol, case, times=times), ValueError)
    if name == "unaligned_refractory":
        return rejected(
            lambda: profile_for(protocol, case, refractory=0.15), ValueError
        )
    if name == "theta_shape":
        return rejected(lambda: evaluate(profile, theta[:-1], *params), ValueError)
    if name == "theta_nonfinite":
        theta[1] = np.nan
        return rejected(lambda: evaluate(profile, theta, *params), ValueError)
    if name in {"initial_nonpositive", "reset_nonpositive", "sigma_nonpositive"}:
        params[
            {"initial_nonpositive": 0, "reset_nonpositive": 1, "sigma_nonpositive": 3}[
                name
            ]
        ] = 0.0
        return rejected(lambda: evaluate(profile, theta, *params), ValueError)
    if name in {"negative_early_weight", "negative_late_count"}:
        n, dt, delay = len(profile.times) - 1, profile.dt, profile.delay_steps
        errors = sqrt_trapezoid_errors(n, dt)
        gamma = 2 * math.sqrt(2 / math.pi)
        if name == "negative_early_weight":
            j = 2
            target = -2 * dt / errors[n - delay - j]
            theta[1] += -target * params[3] * profile.macro_durations[0] / (2 * gamma)
            fragment = None
        else:
            j = 6
            target = -2 * dt / errors[n - j]
            theta[-1] += target * params[3] * profile.macro_durations[-1] / gamma
            fragment = "count"
        rates = params[2] - np.diff(theta) / profile.macro_durations
        beta = np.zeros(n + 1)
        beta[profile.macro_indices[1:-1]] = gamma * np.diff(-rates) / params[3]
        count = dt + beta * errors[::-1]
        count[[0, -1]] = dt / 2
        upper = n - delay
        final = dt + beta[:upper] * errors[upper - np.arange(upper)]
        result = rejected(
            lambda: evaluate(profile, theta, *params), ArithmeticError, fragment
        )
        result.update(
            {
                "theta": theta,
                "computed_beta": beta,
                "target_beta": target,
                "minimum_reinjection_weight": float(final.min()),
                "minimum_count_weight": float(count.min()),
            }
        )
        expected = (
            final.min() < 0
            if name == "negative_early_weight"
            else count[6] < 0 and np.all(beta[profile.active_macro_indices] == 0)
        )
        result["constructed_domain_violation"] = bool(expected)
        result["passed"] = result["passed"] and bool(expected)
        return result
    raise ValueError("unknown frozen domain check: " + name)


def budget_and_copy_check(protocol):
    case = protocol["cases"][0]
    times, macros = np.array(protocol["times"]), np.array(protocol["macro_indices"])
    profile = profile_for(protocol, case, times=times, macro_indices=macros)
    estimate = profile.estimated_array_bytes
    with patch.object(
        forward,
        "quadrature_grid",
        side_effect=AssertionError("grid allocated before budget rejection"),
    ) as mocked:
        below = rejected(
            lambda: profile_for(protocol, case, array_budget_bytes=estimate - 1),
            MemoryError,
        )
        grid_calls = mocked.call_count
    exact = profile_for(protocol, case, array_budget_bytes=estimate)
    saved_times, saved_macros = profile.times.copy(), profile.macro_indices.copy()
    times[1], macros[1] = 0.11, 1
    theta = np.array(case["theta"])
    tape = evaluate(profile, theta, *physical(protocol))
    saved_theta = tape.theta.copy()
    theta[1] += 1
    checks = {
        "estimate_matches_published_formula": estimate
        == protocol["budget"]["reference_estimate_bytes"],
        "below_budget_rejected": below["passed"],
        "below_budget_grid_calls_zero": grid_calls == 0,
        "exact_declared_budget_accepts": exact.estimated_array_bytes
        == exact.array_budget_bytes,
        "fixed_times_copied": np.array_equal(profile.times, saved_times),
        "macro_indices_copied": np.array_equal(profile.macro_indices, saved_macros),
        "theta_copied": np.array_equal(tape.theta, saved_theta),
    }
    return {
        "declared_estimate_bytes": estimate,
        "below_budget_rejection": below,
        "grid_calls_on_rejection": grid_calls,
        "checks": checks,
        "passed": all(checks.values()),
    }


def invariance_check(protocol):
    spec = protocol["invariances"]
    case = next(item for item in protocol["cases"] if item["name"] == spec["case"])
    profile = profile_for(protocol, case)
    theta, params = np.array(case["theta"]), physical(protocol)
    base = evaluate(profile, theta, *params)
    shift = evaluate(profile, theta + spec["boundary_translation"], *params)
    velocity = spec["boundary_velocity_and_drift_shift"]
    changed = params.copy()
    changed[2] += velocity
    compensated = evaluate(
        profile, theta + velocity * profile.times[profile.macro_indices], *changed
    )
    records = {}
    for name, tape in (
        ("boundary_translation", shift),
        ("velocity_compensation", compensated),
    ):
        old, new = (
            np.r_[base.intensity, base.mean_count],
            np.r_[tape.intensity, tape.mean_count],
        )
        records[name] = {
            "base": old,
            "transformed": new,
            "maximum_difference": float(np.max(abs(old - new))),
            "passed": bool(np.allclose(old, new, atol=spec["atol"], rtol=spec["rtol"])),
        }
    return {
        "records": records,
        "passed": all(item["passed"] for item in records.values()),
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
    manifest_path = HERE / "forward_frozen_sources.json"
    result = {
        "source_commit": args.source_commit,
        "started_utc": datetime.now(UTC).isoformat(),
        "stages": [],
        "errors": [],
        "passed": False,
        "performance_claim": False,
        "runtime": {
            "python": sys.version,
            "numpy": np.__version__,
            "scipy": scipy.__version__,
            "bytecode_disabled": sys.dont_write_bytecode,
        },
    }
    write(args.output_dir / "started.json", result)

    def partial():
        temporary = args.output_dir / "summary.partial.json.tmp"
        write(temporary, result)
        temporary.replace(args.output_dir / "summary.partial.json")

    def emit(name, call):
        try:
            value = call()
        except Exception as error:  # noqa: BLE001 - all stages and failures are evidence
            value = failure(error)
        item = {"name": name, "result": value}
        result["stages"].append(item)
        write(args.output_dir / f"stage_{len(result['stages']):02d}_{name}.json", item)
        partial()
        print(json.dumps({"stage": name, "passed": bool(value["passed"])}), flush=True)

    frozen, before, manifest_before = None, None, None
    expected_stages = None
    try:
        frozen = json.loads(manifest_path.read_text())
        manifest_before = digest(manifest_path)
        before = {name: digest(ROOT / name) for name in frozen["source_sha256"]}
        result.update(
            {"source_hashes_before": before, "manifest_sha256_before": manifest_before}
        )
        if before != frozen["source_sha256"]:
            raise ValueError("frozen source manifest mismatch")
        protocol = json.loads((HERE / "forward_protocol_v1.json").read_text())
        result["protocol"] = protocol
        domains = [
            "macro_start",
            "macro_end",
            "macro_duplicate",
            "macro_fractional",
            "trainable_macro",
            "trainable_times",
            "nonuniform_times",
            "unaligned_refractory",
            "theta_shape",
            "theta_nonfinite",
            "initial_nonpositive",
            "reset_nonpositive",
            "sigma_nonpositive",
            "negative_early_weight",
            "negative_late_count",
        ]
        expected_stages = len(protocol["cases"]) + len(domains) + 2
        with threadpool_limits(limits=1):
            for case in protocol["cases"]:
                emit(
                    "case_" + case["name"], lambda case=case: case_check(protocol, case)
                )
            emit("invariances", lambda: invariance_check(protocol))
            for name in domains:
                emit("domain_" + name, lambda name=name: domain_check(protocol, name))
            emit("budget_and_copy", lambda: budget_and_copy_check(protocol))
    except Exception as error:  # noqa: BLE001 - setup failures still receive a final summary
        result["errors"].append(failure(error))
    after, manifest_after, integrity_errors = None, None, []
    if frozen is not None:
        try:
            after = {name: digest(ROOT / name) for name in frozen["source_sha256"]}
        except Exception as error:  # noqa: BLE001 - retain missing-source failures
            integrity_errors.append({"phase": "source_hashes_after", **failure(error)})
    try:
        manifest_after = digest(manifest_path)
    except Exception as error:  # noqa: BLE001 - retain missing-manifest failures
        integrity_errors.append({"phase": "manifest_after", **failure(error)})
    result.update(
        {
            "source_hashes_after": after,
            "source_unchanged": before is not None and before == after,
            "manifest_sha256_after": manifest_after,
            "manifest_unchanged": manifest_before is not None
            and manifest_before == manifest_after,
            "post_run_integrity_errors": integrity_errors,
            "expected_stages": expected_stages,
            "finished_utc": datetime.now(UTC).isoformat(),
            "body_seconds": time.perf_counter() - clock,
        }
    )
    result["passed"] = bool(
        not result["errors"]
        and not integrity_errors
        and result["source_unchanged"]
        and result["manifest_unchanged"]
        and expected_stages is not None
        and len(result["stages"]) == expected_stages
        and all(item["result"]["passed"] for item in result["stages"])
    )
    partial()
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
