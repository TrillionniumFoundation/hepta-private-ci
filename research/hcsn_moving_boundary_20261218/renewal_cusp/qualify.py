"""Frozen correctness panel for the cusp wrapper; improvement is descriptive."""

import argparse
from datetime import datetime, timezone
import hashlib
import json
import math
import os
from pathlib import Path
import platform
import re
import sys
import time
import traceback

import numpy as np
import scipy

from cusp import renewal_cusp, sqrt_trapezoid_errors
from moving_boundary import first_passage
from renewal_transport import affine_count_moments
from test_cusp import old_flux, two_phase_flux

HERE = Path(__file__).resolve().parent
SOURCES = [
    "cusp.py",
    "test_cusp.py",
    "qualify.py",
    "protocol.json",
    "THEORY_ZH.md",
    "README.md",
    "../renewal_transport.py",
    "../moving_boundary.py",
]


def hashes():
    return {
        name: hashlib.sha256((HERE / name).read_bytes()).hexdigest() for name in SOURCES
    }


def serializable(value):
    if isinstance(value, dict):
        return {key: serializable(item) for key, item in value.items()}
    if isinstance(value, (tuple, list)):
        return [serializable(item) for item in value]
    if isinstance(value, np.ndarray):
        return serializable(value.tolist())
    if isinstance(value, np.generic):
        return serializable(value.item())
    if isinstance(value, float) and not math.isfinite(value):
        return {"nonfinite": str(value)}
    return value


def write(path, record):
    with path.open("x", encoding="utf-8") as stream:
        json.dump(
            serializable(record), stream, indent=2, ensure_ascii=False, allow_nan=False
        )
        stream.write("\n")


def curve(cfg, name, grid, *, no_reset=False):
    intervals, nodes = grid
    times = np.linspace(0, cfg["macro_times"][-1], intervals + 1)
    if any(
        np.min(np.abs(times - knot)) > 64 * np.finfo(float).eps * max(1, times[-1])
        for knot in cfg["macro_times"]
    ):
        raise ValueError("macro knots are not aligned with the declared grid")
    boundary = np.interp(times, cfg["macro_times"], cfg["cases"][name])
    return renewal_cusp(
        times,
        boundary,
        cfg["initial_margin"],
        cfg["reset_margin"],
        cfg["drift"],
        cfg["sigma"],
        times[-1] if no_reset else cfg["refractory"],
        nodes=nodes,
        cutoff=cfg["cutoff"],
        mass_tolerance=cfg["mass_tolerance"],
    )


def sqrt_error_panel(cfg):
    cfg = cfg["sqrt_error_identity"]
    errors = sqrt_trapezoid_errors(max(cfg["steps"]), cfg["dt"])
    rows = []
    for steps in cfg["steps"]:
        times = np.arange(steps + 1) * cfg["dt"]
        reference = 2 * times[-1] ** 1.5 / 3 - np.trapezoid(np.sqrt(times), times)
        difference = abs(errors[steps] - reference)
        rows.append(
            {
                "steps": steps,
                "positive_sum_error": errors[steps],
                "reference": reference,
                "difference": difference,
                "quarter_bound": cfg["dt"] ** 1.5 / 4,
                "passed": bool(
                    difference <= cfg["absolute_tolerance"]
                    and 0 < errors[steps] < cfg["dt"] ** 1.5 / 4
                ),
            }
        )
    return {"records": rows, "passed": all(row["passed"] for row in rows)}


def local_panel(cfg):
    cfg = cfg["local_reference"]
    options = {
        "initial": cfg["initial_margin"],
        "sigma": cfg["sigma"],
        "knot": cfg["knot"],
    }
    cases = []
    for before, after in cfg["drift_pairs"]:
        initial_flux = old_flux(before, **options)
        beta = 2 * math.sqrt(2 / math.pi) * (before - after) / cfg["sigma"]
        rows = []
        for h in cfg["right_time_offsets"]:
            value, error = two_phase_flux(h, before, after, **options)
            coefficient = (value / initial_flux - 1) / math.sqrt(h)
            rows.append(
                {
                    "h": h,
                    "flux": value,
                    "adaptive_error_estimate": error,
                    "coefficient": coefficient,
                    "beta": beta,
                    "coefficient_scaled_absolute_error": abs(coefficient - beta)
                    / (1 + abs(beta)),
                }
            )
        passed = (
            rows[-1]["coefficient_scaled_absolute_error"]
            <= cfg["last_coefficient_scaled_absolute_tolerance"]
        )
        passed = passed and all(
            row["adaptive_error_estimate"] <= cfg["adaptive_error_estimate_tolerance"]
            for row in rows
        )
        cases.append(
            {
                "before": before,
                "after": after,
                "node_flux": initial_flux,
                "records": rows,
                "passed": passed,
            }
        )
    return {
        "cases": cases,
        "passed": all(case["passed"] for case in cases),
        "interpretation": "Independent local flux integral; adaptive estimates and finite offsets are not a rigorous asymptotic error bound.",
    }


def path_panel(cfg, name, output):
    records, values = {}, {}
    for intervals, nodes in cfg["grids"]:
        key = f"{intervals}_{nodes}"
        started = time.perf_counter()
        row = {"intervals": intervals, "nodes": nodes, "passed": False}
        try:
            result = curve(cfg, name, [intervals, nodes])
            values[key] = result
            row.update(result=result, passed=True)
        except Exception as error:
            row.update(
                error_type=type(error).__name__,
                error=str(error),
                traceback=traceback.format_exc(),
            )
        row["diagnostic_seconds"] = time.perf_counter() - started
        records[key] = row
        write(output / f"{name}_grid_{key}.json", row)
        print(
            json.dumps({"case": name, "grid": key, "passed": row["passed"]}), flush=True
        )
    comparisons, checks = {}, {}
    try:
        temporal = [values[f"{n}_{m}"] for n, m in cfg["time_comparison_grids"]]
        for field in ("mean_count", "uncorrected_mean_count"):
            changes = [b[field] - a[field] for a, b in zip(temporal, temporal[1:])]
            ratio = abs(changes[0] / changes[1]) if changes[1] != 0 else None
            comparisons[field] = {
                "signed_time_changes": changes,
                "change_ratio": ratio,
                "observed_log2_ratio": math.log2(ratio)
                if ratio is not None and ratio > 0
                else None,
            }
        checks["corrected_finest_time_count_change"] = (
            abs(comparisons["mean_count"]["signed_time_changes"][-1])
            <= cfg["finest_time_count_change_absolute_tolerance"]
        )
        left, right = [values[f"{n}_{m}"] for n, m in cfg["space_comparison_grids"]]
        count_change = abs(right["mean_count"] - left["mean_count"])
        flux_change = float(
            np.max(np.abs(right["event_intensity"] - left["event_intensity"]))
        )
        comparisons["spatial"] = {
            "corrected_count_change": count_change,
            "corrected_max_intensity_change": flux_change,
            "baseline_count_change": abs(
                right["uncorrected_mean_count"] - left["uncorrected_mean_count"]
            ),
        }
        checks["space_count_change"] = (
            count_change <= cfg["space_count_change_absolute_tolerance"]
        )
        checks["space_intensity_change"] = (
            flux_change <= cfg["space_intensity_change_absolute_tolerance"]
        )
        comparisons["finest_change_improvement_ratio"] = (
            abs(
                comparisons["mean_count"]["signed_time_changes"][-1]
                / comparisons["uncorrected_mean_count"]["signed_time_changes"][-1]
            )
            if comparisons["uncorrected_mean_count"]["signed_time_changes"][-1] != 0
            else None
        )
        if name == "flat":
            reference = affine_count_moments(
                cfg["initial_margin"],
                cfg["reset_margin"],
                cfg["drift"],
                cfg["sigma"],
                cfg["macro_times"][-1],
                cfg["refractory"],
            )
            comparisons["independent_affine_count"] = {
                "reference": reference,
                "corrected_error": right["mean_count"] - reference["mean_count"],
                "baseline_error": right["uncorrected_mean_count"]
                - reference["mean_count"],
            }
            checks["affine_count_reference"] = (
                abs(comparisons["independent_affine_count"]["corrected_error"])
                <= cfg["affine_count_absolute_tolerance"]
            )
    except Exception as error:
        comparisons["error"] = {"type": type(error).__name__, "message": str(error)}
        checks["required_grid_comparisons_available"] = False
    no_reset = {"passed": False}
    try:
        result = curve(cfg, name, cfg["no_reset_grid"], no_reset=True)
        cdf = first_passage(
            cfg["macro_times"],
            cfg["cases"][name],
            cfg["initial_margin"] + cfg["cases"][name][0],
            cfg["drift"],
            cfg["sigma"],
            nodes=cfg["macro_cdf_reference_nodes"],
            cutoff=cfg["cutoff"],
        )
        error, baseline_error = (
            result["mean_count"] - cdf.hit_probability,
            result["uncorrected_mean_count"] - cdf.hit_probability,
        )
        no_reset.update(
            result=result,
            macro_cdf=cdf.hit_probability,
            corrected_signed_error=error,
            baseline_signed_error=baseline_error,
            absolute_error_ratio=abs(error / baseline_error)
            if baseline_error != 0
            else None,
            passed=abs(error) <= cfg["no_reset_cdf_absolute_tolerance"],
            reference_scope="Separate macro-segment CDF time calculation; shares spatial killed-kernel implementation.",
        )
    except Exception as error:
        no_reset.update(
            error_type=type(error).__name__,
            error=str(error),
            traceback=traceback.format_exc(),
        )
    write(output / f"{name}_no_reset.json", no_reset)
    return {
        "case": name,
        "grids": records,
        "comparisons": comparisons,
        "checks": checks,
        "no_reset": no_reset,
        "passed": all(row["passed"] for row in records.values())
        and all(checks.values())
        and no_reset["passed"],
        "improvement_scope": "Signed errors, ratios and log2 ratios are observations only, not universal gates or a convergence-order proof.",
    }


def domain_panel(cfg):
    cases = []
    for name in cfg["domain_checks"]:
        row = {"case": name, "passed": False}
        try:
            if name == "positive_actual_weights_despite_sufficient_ratio_4_5":
                dt, sigma = 0.25, 0.3
                after = 4.5 * sigma / (math.sqrt(dt) * 2 * math.sqrt(2 / math.pi))
                result = renewal_cusp(
                    [0, dt, 2 * dt],
                    [0, 0, -after * dt],
                    0.17,
                    0.13,
                    0,
                    sigma,
                    dt,
                    nodes=192,
                )
                diag = result["diagnostics"]
                row.update(
                    result=result,
                    passed=not diag["sufficient_positive_weight_condition"]
                    and diag["minimum_count_weight"] > 0
                    and diag["minimum_reinjection_weight"] > 0,
                )
            else:
                if name == "negative_count_weights_without_reinjection":
                    times, boundary, delay = [0, 0.25, 0.5], [0, 0.3, -0.3], 1.0
                elif name == "negative_weights_with_reinjection":
                    times, boundary, delay = (
                        [0, 0.25, 0.5, 0.75, 1],
                        [0, 0.3, -0.3, -0.3, -0.3],
                        0.25,
                    )
                else:
                    raise ValueError("unknown frozen domain case")
                try:
                    row["unexpected_result"] = renewal_cusp(
                        times, boundary, 0.17, 0.13, 0, 0.1, delay, nodes=192
                    )
                except ArithmeticError as error:
                    row.update(
                        error_type=type(error).__name__,
                        error=str(error),
                        passed="negative cusp-corrected" in str(error),
                    )
        except Exception as error:
            row.update(
                error_type=type(error).__name__,
                error=str(error),
                traceback=traceback.format_exc(),
            )
        cases.append(row)
    return {"cases": cases, "passed": all(row["passed"] for row in cases)}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source-commit", required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    if not re.fullmatch(r"[0-9a-f]{40}", args.source_commit):
        parser.error("source commit must be a full published SHA")
    cfg = json.loads((HERE / "protocol.json").read_text())
    args.output.mkdir(parents=True, exist_ok=False)
    before, started = hashes(), time.perf_counter()
    identity = {
        "declared_published_source_commit": args.source_commit,
        "started_utc": datetime.now(timezone.utc).isoformat(),
        "protocol": cfg,
        "source_hashes_before": before,
        "environment": {
            "python": sys.version,
            "platform": platform.platform(),
            "numpy": np.__version__,
            "scipy": scipy.__version__,
            "threads": {
                key: os.environ.get(key)
                for key in (
                    "OPENBLAS_NUM_THREADS",
                    "OMP_NUM_THREADS",
                    "MKL_NUM_THREADS",
                )
            },
        },
        "timing_scope": "Shared-host correctness work after imports; no speed comparison.",
    }
    write(args.output / "started.json", identity)
    stages = {}

    def stage(name, function):
        timer = time.perf_counter()
        try:
            result = function()
        except Exception as error:
            result = {
                "passed": False,
                "error_type": type(error).__name__,
                "error": str(error),
                "traceback": traceback.format_exc(),
            }
        result["diagnostic_seconds"] = time.perf_counter() - timer
        write(args.output / f"{name}.json", result)
        stages[name] = result
        print(json.dumps({"stage": name, "passed": result["passed"]}), flush=True)

    stage("sqrt_error", lambda: sqrt_error_panel(cfg))
    stage("local_asymptotics", lambda: local_panel(cfg))
    stage("domain", lambda: domain_panel(cfg))
    for name in cfg["cases"]:
        stage(f"path_{name}", lambda name=name: path_panel(cfg, name, args.output))
    after = hashes()
    result = {
        **identity,
        "finished_utc": datetime.now(timezone.utc).isoformat(),
        "body_seconds_after_imports": time.perf_counter() - started,
        "stages": stages,
        "source_hashes_after": after,
        "source_unchanged": before == after,
        "passed": before == after
        and len(stages) == 6
        and all(row["passed"] for row in stages.values()),
        "development_status": "The original 6/7 development attempt remains unchanged and is not relabeled as passing.",
        "interpretation": cfg["interpretation"],
    }
    write(args.output / "summary.json", result)
    print(
        json.dumps(
            {
                "passed": result["passed"],
                "source_unchanged": result["source_unchanged"],
                "seconds": result["body_seconds_after_imports"],
            }
        ),
        flush=True,
    )
    return 0 if result["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
