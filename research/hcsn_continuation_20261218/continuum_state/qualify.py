"""Frozen observation-only state qualification; no call to the old flux solver."""

import time

ENTRY_STARTED = time.perf_counter()

import argparse
import hashlib
import json
import math
from pathlib import Path
import platform
import sys
import traceback


def sha256(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def frozen_inputs(protocol_path):
    if protocol_path.parent != Path(__file__).resolve().parent:
        raise ValueError("protocol must belong to the executing source directory")
    protocol = json.loads(protocol_path.read_text())
    if protocol["status"] != "frozen":
        raise ValueError("a published frozen protocol is required")
    directory = protocol_path.parent
    manifest_path = directory / protocol["source_manifest"]
    manifest = json.loads(manifest_path.read_text())
    entry = [r for r in manifest["files"]
             if (directory/r["path"]).resolve() == Path(__file__).resolve()]
    if len(entry) != 1:
        raise ValueError("the executing entry point must be manifest-bound exactly once")
    actual = [r for r in manifest["files"] if (directory/r["path"]).resolve() == protocol_path.resolve()]
    if (len(actual) != 1 or actual[0]["bytes"] != protocol_path.stat().st_size
            or actual[0]["sha256"] != sha256(protocol_path)):
        raise ValueError("the actual protocol argument is not manifest-bound")
    sources = []
    for row in manifest["files"]:
        path = directory / row["path"]
        observed = {"path": row["path"], "bytes": path.stat().st_size, "sha256": sha256(path)}
        if observed != row:
            raise ValueError("frozen source differs: " + row["path"])
        sources.append(observed)
    origin = {}
    for name, row in protocol["origin"].items():
        path = directory / row["path"]
        observed = {"path": row["path"], "bytes": path.stat().st_size, "sha256": sha256(path)}
        if observed != row:
            raise ValueError("retained origin input differs: " + row["path"])
        origin[name] = observed
    return protocol, {"protocol_sha256": sha256(protocol_path),
                      "manifest_sha256": sha256(manifest_path), "sources": sources,
                      "origin": origin}


def safe_json(value):
    if isinstance(value, float) and not math.isfinite(value):
        return None
    if isinstance(value, dict):
        return {str(k): safe_json(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [safe_json(v) for v in value]
    return value


def atomic_json(path, value):
    temporary = path.with_suffix(path.suffix + ".tmp")
    temporary.write_text(json.dumps(safe_json(value), indent=2, ensure_ascii=False, allow_nan=False) + "\n")
    temporary.replace(path)


def run(protocol_path, output):
    protocol, identity = frozen_inputs(protocol_path)
    output.mkdir(parents=True, exist_ok=False)
    import numpy as np
    import scipy
    import mpmath as mp
    from threadpoolctl import threadpool_info, threadpool_limits

    sys.path.insert(0, str(protocol_path.parent.parent))
    from continuum_state import observables, reference

    origin = json.loads((protocol_path.parent/protocol["origin"]["summary"]["path"]).read_text())
    if (origin.get("complete") is not True or origin.get("passed") is not True
            or len(origin["records"]) != protocol["origin_requirements"]["records"]
            or origin["source_before"] != origin["source_after"]
            or origin["raw_arrays"]["sha256"] != protocol["origin"]["arrays"]["sha256"]
            or origin["source_manifest_sha256"] != protocol["origin"]["manifest"]["sha256"]
            or origin["protocol_sha256"] != protocol["origin"]["protocol"]["sha256"]):
        raise ValueError("origin result is not the bound complete qualification")
    rows = {row["prefix"]: row for row in origin["records"] if row["kind"] == "grid"}
    raw = {}
    report = {"schema": "hcsn.continuum-state.results.v1", **identity, "records": [],
              "complete": False, "passed": False, "failure": None,
              "environment": {"python": platform.python_version(), "numpy": np.__version__,
                              "scipy": scipy.__version__, "mpmath": mp.__version__},
              "origin_solver_imported_or_run": False, "scientific_retries": 0,
              "scope": protocol["claim"], "source_array_key_map": {}}

    def persist():
        temporary = output/"arrays.npz.tmp"
        with temporary.open("wb") as stream:
            np.savez_compressed(stream, **raw)
        temporary.replace(output/"arrays.npz")
        report["raw_arrays"] = {"name": "arrays.npz", "bytes": (output/"arrays.npz").stat().st_size,
                                "sha256": sha256(output/"arrays.npz"), "arrays": len(raw)}
        report["elapsed_seconds_through_array_save"] = time.perf_counter()-ENTRY_STARTED
        atomic_json(output/"summary.json", report)

    def compare(actual, expected, atol, rtol):
        actual, expected = np.asarray(actual), np.asarray(expected)
        difference = np.abs(actual-expected)
        tolerance = atol+rtol*np.abs(expected)
        finite = bool(np.isfinite(actual).all() and np.isfinite(expected).all())
        return {"maximum_absolute_error": float(difference.max()),
                "maximum_scaled_error": float((difference/tolerance).max()),
                "finite": finite, "passed": bool(finite and np.all(difference <= tolerance))}

    def start(kind, prefix, parameters):
        record = {"kind": kind, "prefix": prefix, "parameters": parameters,
                  "status": "running", "passed": False}
        report["records"].append(record)
        persist()
        return record

    def finish(record):
        record["status"] = "complete"
        record["passed"] = bool(all(row["passed"] for row in record["checks"].values()))
        persist()

    def reference_record(index, parameters):
        record = start("reference", f"reference_d{index}", parameters)
        exact = reference.bundle(parameters, protocol["reference"]["digits"])
        record["reference"] = exact
        with mp.workdps(protocol["reference"]["digits"]):
            absolute = mp.mpf(protocol["reference"]["absolute_tolerance_decimal"])
            relative = mp.mpf(protocol["reference"]["relative_tolerance_decimal"])
            checks = {}
            for name, difference in exact["convolution_minus_closed"].items():
                tolerance = absolute+relative*abs(mp.mpf(exact["closed"][name]))
                checks[name] = {"absolute_error_decimal": str(abs(mp.mpf(difference))),
                                "passed": bool(abs(mp.mpf(difference)) <= tolerance)}
            checks["mass_balance"] = {
                "absolute_error_decimal": str(abs(mp.mpf(exact["mass_balance_minus_one"]))),
                "passed": bool(abs(mp.mpf(exact["mass_balance_minus_one"])) <= absolute+relative)}
        record["checks"] = checks
        finish(record)
        return exact

    def grid_record(index, steps, parameters, exact, retained):
        prefix = f"grid_d{index}_n{steps}"
        previous = rows[prefix]
        if (previous["parameters"] != parameters or previous["steps"] != steps
                or previous["passed"] is not True):
            raise ValueError("selected origin grid identity differs")
        record = start("grid", prefix, parameters)
        record["steps"] = steps
        record["origin_record_prefix"] = prefix
        suffixes = ["flux", "count", "reference_flux", "reference_count",
                    "reference_flux_time_derivative", "times"]
        sources = {}
        for suffix in suffixes:
            key = prefix+"_"+suffix
            sources[suffix] = retained[key].copy()
            destination = prefix+"_source_"+suffix
            raw[destination] = sources[suffix]
            report["source_array_key_map"][destination] = key
        _, reset, _, _, refractory, horizon = parameters
        if (sources["flux"].shape != (steps+1,) or sources["flux"].dtype != np.float64
                or not np.array_equal(sources["times"], np.arange(steps+1)*horizon/steps)):
            raise ValueError("retained flux shape, dtype or time grid differs")
        values, arrays = observables.observe(parameters, sources["flux"])
        raw.update({prefix+"_"+name: value for name, value in arrays.items()})
        h = horizon/steps
        endpoint = steps-round(refractory/h)
        probes = np.array([0, len(arrays["release_ages"])//2, len(arrays["release_ages"])-1])
        probe_decimal = reference.probes(parameters, arrays["release_ages"][probes],
                                         protocol["reference"]["digits"])
        probe_reference = np.array([[float(x) for x in row] for row in probe_decimal])
        raw[prefix+"_probe_indices"] = probes
        raw[prefix+"_probe_reference"] = probe_reference
        initial_reference = np.array([float(x) for x in exact["initial_active_density_moment2"]])
        raw[prefix+"_initial_reference"] = initial_reference
        expected = {k: float(v) for k, v in exact["closed"].items()}
        errors = {"active": values["active_mass"]-expected["active_mass"],
                  "density": values["reset_density"]-expected["reset_density"],
                  "weak_active": values["weak_active_mass"]-expected["active_mass"],
                  "weak_second": values["weak_second_moment"]-expected["second_moment"],
                  "weak_total": values["weak_total_mass"]-1}
        observed = {
            "active_over_h": errors["active"]/h,
            "density_over_sqrt_h": errors["density"]/np.sqrt(h),
            "weak_active_over_h2": errors["weak_active"]/h**2,
            "weak_second_over_h2": errors["weak_second"]/h**2,
            "weak_total_over_h2": errors["weak_total"]/h**2,
        }
        ordinary = (protocol["ordinary_arithmetic_atol"], protocol["ordinary_arithmetic_rtol"])
        checks = {
            "finite_nonnegative_kernels": {"passed": bool(
                np.isfinite(arrays["kernel_active_density_moment2"]).all()
                and np.all(arrays["kernel_active_density_moment2"] >= 0)
                and np.isfinite(arrays["kernel_moments_0_1_2"]).all()
                and np.all(arrays["kernel_moments_0_1_2"] >= 0))},
            "finite_nonnegative_observations": {"passed": bool(
                all(math.isfinite(x) and x >= 0 for x in values.values()))},
            "kernel_probes": compare(arrays["kernel_active_density_moment2"][probes],
                probe_reference, protocol["reference"]["kernel_probe_atol"],
                protocol["reference"]["kernel_probe_rtol"]),
            "initial_kernel": compare(arrays["initial_active_density_moment2"],
                initial_reference, protocol["reference"]["kernel_probe_atol"],
                protocol["reference"]["kernel_probe_rtol"]),
            "queue_matches_saved_count_difference": compare(values["refractory_trapezoid"],
                sources["count"][-1]-sources["count"][endpoint], *ordinary),
            "saved_exact_refractory_mass": compare(
                sources["reference_count"][-1]-sources["reference_count"][endpoint],
                expected["refractory_mass"], *ordinary),
            "saved_exact_endpoint_flux": compare(sources["reference_flux"][endpoint],
                float(exact["flux_length"]), *ordinary),
            "saved_exact_endpoint_derivatives": compare(
                sources["reference_flux_time_derivative"][[endpoint, steps]],
                [float(exact["flux_derivative_length"]), float(exact["flux_derivative_horizon"])],
                *ordinary),
        }
        record.update({"h": h, "delay": steps-endpoint, "values": values,
                       "errors": errors, "observed_coefficients": observed,
                       "reference_coefficients": {k: float(v) for k, v in exact["leading"].items()},
                       "kernel_probe_reference_decimal": probe_decimal, "checks": checks})
        finish(record)
        return record

    def asymptotic_record(index, parameters, grid_records):
        record = start("asymptotic", f"asymptotic_d{index}", parameters)
        settings = protocol["asymptotic_checks"]
        fine = next(r for r in grid_records if r["steps"] == settings["grid"])
        checks = {}
        for name, expected in fine["reference_coefficients"].items():
            group = "weak" if name.startswith("weak_") else "leading"
            checks[name] = compare(fine["observed_coefficients"][name], expected,
                settings[group+"_coefficient_atol"], settings[group+"_coefficient_rtol"])
        refinement = []
        for coarse, fine_row in zip(grid_records[:-1], grid_records[1:]):
            metrics = {}
            for name in coarse["errors"]:
                left, right = abs(coarse["errors"][name]), abs(fine_row["errors"][name])
                ratio = left/right if right > 0 else None
                order = math.log2(ratio) if ratio is not None and ratio > 0 else None
                metrics[name] = {"coarse_absolute_error": left, "fine_absolute_error": right,
                                 "ratio": ratio, "order": order}
            refinement.append({"coarse_steps": coarse["steps"], "fine_steps": fine_row["steps"],
                               "metrics": metrics})
        record.update({"finest_grid": fine["prefix"], "checks": checks,
                       "refinement_diagnostics": refinement})
        finish(record)

    with threadpool_limits(limits=1):
        report["threadpools"] = threadpool_info()
        blas = [p for p in report["threadpools"] if p["user_api"] == "blas"]
        if not blas or any(p["num_threads"] != 1 for p in blas):
            raise RuntimeError("recorded single-thread BLAS required")
        try:
            with np.load(protocol_path.parent/protocol["origin"]["arrays"]["path"], allow_pickle=False) as retained:
                x0, reset, sigma, refractory, horizon = protocol["parameters_without_drift"]
                for index, drift in enumerate(protocol["drifts"]):
                    parameters = [x0, reset, drift, sigma, refractory, horizon]
                    exact = reference_record(index, parameters)
                    grid_records = [grid_record(index, steps, parameters, exact, retained)
                                    for steps in protocol["grids"]]
                    asymptotic_record(index, parameters, grid_records)
        except Exception as error:
            report["failure"] = {"type": type(error).__name__, "message": str(error),
                                 "traceback": traceback.format_exc()}
            if report["records"] and report["records"][-1]["status"] == "running":
                report["records"][-1].update({"status": "failed", "passed": False})
        try:
            _, after = frozen_inputs(protocol_path)
            report["sources_and_origin_unchanged"] = after == identity
        except Exception as error:
            report["sources_and_origin_unchanged"] = False
            report["identity_failure"] = {"type": type(error).__name__, "message": str(error)}
        counts = {name: sum(r["kind"] == name for r in report["records"])
                  for name in ("reference", "grid", "asymptotic")}
        report["record_counts"] = counts
        report["complete"] = (report["failure"] is None
                              and all(counts[name] == protocol["expected_records"][name] for name in counts)
                              and len(report["records"]) == protocol["expected_records"]["total"])
        report["passed"] = bool(report["complete"] and report["sources_and_origin_unchanged"]
                                and all(r["passed"] for r in report["records"]))
        report["origin_solver_imported_or_run"] = any(
            name == "continuum_time" or name.startswith("continuum_time.") for name in sys.modules)
        report["passed"] = report["passed"] and not report["origin_solver_imported_or_run"]
        persist()
    print(json.dumps({"output": str(output), "complete": report["complete"],
                      "passed": report["passed"], "records": len(report["records"])}))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--protocol", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    run(args.protocol.resolve(), args.output.resolve())
