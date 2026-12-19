"""Exactly six finer grids for the retained v1 time-refinement failures."""

import argparse
from datetime import datetime, timezone
import hashlib
import json
import math
import os
from pathlib import Path
import re
import sys
import time
import traceback

import numpy as np

HERE = Path(__file__).resolve().parent
NEW_SOURCES = ["qualify_refinement_v2.py", "refinement_protocol_v2.json"]


def hashes(names):
    return {
        name: hashlib.sha256((HERE / name).read_bytes()).hexdigest() for name in names
    }


def clean(value):
    if isinstance(value, dict):
        return {key: clean(item) for key, item in value.items()}
    if isinstance(value, (tuple, list)):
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
        json.dump(clean(value), stream, indent=2, ensure_ascii=False, allow_nan=False)
        stream.write("\n")


def matched_json(relative, expected):
    raw = (HERE / relative).read_bytes()
    if hashlib.sha256(raw).hexdigest() != expected:
        raise ValueError(f"reused artifact checksum mismatch: {relative}")
    return json.loads(raw)


def preflight(protocol):
    provenance = protocol["prior"]
    prior = matched_json(provenance["summary_path"], provenance["summary_sha256"])
    expected = provenance["operator_source_hashes"]
    if (
        hashes(expected) != expected
        or prior["source_hashes_before"] != expected
        or prior["source_hashes_after"] != expected
        or not prior["source_unchanged"]
        or prior["declared_published_source_commit"] != provenance["source_commit"]
        or prior["passed"] is not False
    ):
        raise ValueError("the retained v1 source/failure identity is inconsistent")
    for name in provenance["reused_successful_stages"]:
        if not prior["stages"][name]["passed"]:
            raise ValueError(f"cannot reuse failed v1 stage: {name}")
    anchors = {}
    for name, reference in provenance["anchors"].items():
        stage = prior["stages"][f"path_{name}"]
        failed = [key for key, value in stage["checks"].items() if not value]
        if (
            failed != [provenance["required_v1_failed_check"]]
            or not stage["no_reset"]["passed"]
        ):
            raise ValueError(f"unexpected v1 qualification state: {name}")
        row = matched_json(reference["path"], reference["sha256"])
        if not row["passed"] or row != stage["grids"]["256_384"]:
            raise ValueError(f"anchor is not the original passing grid: {name}")
        anchors[name] = row["result"]
    if set(anchors) != set(prior["protocol"]["cases"]):
        raise ValueError("every original path must have exactly one retained anchor")
    return prior, anchors


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source-commit", required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    if not re.fullmatch(r"[0-9a-f]{40}", args.source_commit):
        parser.error("source commit must be a full published SHA")
    protocol = json.loads((HERE / "refinement_protocol_v2.json").read_text())
    args.output.mkdir(parents=True, exist_ok=False)
    started, before = time.perf_counter(), hashes(NEW_SOURCES)
    identity = {
        "source_commit": args.source_commit,
        "started_utc": datetime.now(timezone.utc).isoformat(),
        "protocol": protocol,
        "refinement_source_hashes_before": before,
        "environment": {
            "python": sys.version,
            "numpy": np.__version__,
            "threads": {
                key: os.environ.get(key)
                for key in (
                    "OPENBLAS_NUM_THREADS",
                    "OMP_NUM_THREADS",
                    "MKL_NUM_THREADS",
                )
            },
        },
        "scope": "Six new repeated-event grids only; earlier references are hash-checked reuse, not reruns. No speed comparison.",
    }
    write(args.output / "started.json", identity)
    try:
        prior, anchors = preflight(protocol)
    except Exception as error:
        failure = {
            **identity,
            "passed": False,
            "phase": "preflight",
            "error_type": type(error).__name__,
            "error": str(error),
            "traceback": traceback.format_exc(),
            "new_grids_run": 0,
        }
        write(args.output / "failure.json", failure)
        print(
            json.dumps({"phase": "preflight", "passed": False, "error": str(error)}),
            flush=True,
        )
        return 1
    # Import the unchanged v1 path adapter only after its source hash is checked.
    from qualify import curve

    cases = {}
    for name in prior["protocol"]["cases"]:
        rows, values = {}, {}
        for intervals, nodes in protocol["new_grids"]:
            key = f"{intervals}_{nodes}"
            timer = time.perf_counter()
            row = {"intervals": intervals, "nodes": nodes, "passed": False}
            try:
                value = curve(prior["protocol"], name, [intervals, nodes])
                values[key] = value
                row.update(result=value, passed=True)
            except Exception as error:
                row.update(
                    error_type=type(error).__name__,
                    error=str(error),
                    traceback=traceback.format_exc(),
                )
            row["diagnostic_seconds"] = time.perf_counter() - timer
            rows[key] = row
            write(args.output / f"{name}_grid_{key}.json", row)
            print(
                json.dumps({"case": name, "grid": key, "passed": row["passed"]}),
                flush=True,
            )
        checks, comparison = {}, {}
        try:
            fine = values[
                f"{protocol['time_fine_grid'][0]}_{protocol['time_fine_grid'][1]}"
            ]
            coarse_space, fine_space = [
                values[f"{n}_{m}"] for n, m in protocol["space_comparison_grids"]
            ]
            dt = fine["mean_count"] - anchors[name]["mean_count"]
            baseline_dt = (
                fine["uncorrected_mean_count"] - anchors[name]["uncorrected_mean_count"]
            )
            ds = fine_space["mean_count"] - coarse_space["mean_count"]
            dflux = float(
                np.max(
                    np.abs(
                        fine_space["event_intensity"] - coarse_space["event_intensity"]
                    )
                )
            )
            comparison = {
                "anchor_mean_count": anchors[name]["mean_count"],
                "time_count_signed_change": dt,
                "baseline_time_count_signed_change": baseline_dt,
                "time_change_ratio_corrected_over_baseline": abs(dt / baseline_dt)
                if baseline_dt != 0
                else None,
                "space_count_signed_change": ds,
                "space_max_intensity_change": dflux,
                "baseline_space_count_signed_change": fine_space[
                    "uncorrected_mean_count"
                ]
                - coarse_space["uncorrected_mean_count"],
            }
            accept = protocol["acceptance"]
            checks = {
                "time_count_change": abs(dt) <= accept["time_count_change_absolute"],
                "space_count_change": abs(ds) <= accept["space_count_change_absolute"],
                "space_intensity_change": dflux
                <= accept["space_intensity_change_absolute"],
            }
            if name == "flat":
                reference = prior["stages"]["path_flat"]["comparisons"][
                    "independent_affine_count"
                ]["reference"]["mean_count"]
                comparison["reused_affine_reference"] = reference
                comparison["affine_reference_signed_error"] = (
                    fine_space["mean_count"] - reference
                )
                checks["affine_count_reference"] = (
                    abs(comparison["affine_reference_signed_error"])
                    <= accept["flat_affine_count_absolute"]
                )
        except Exception as error:
            comparison["error"] = {"type": type(error).__name__, "message": str(error)}
            checks["comparisons_available"] = False
        result = {
            "case": name,
            "anchor": protocol["prior"]["anchors"][name],
            "new_grids": rows,
            "comparisons": comparison,
            "checks": checks,
            "passed": all(row["passed"] for row in rows.values())
            and all(checks.values()),
            "v1_time_failure_retained": True,
            "reused_no_reset_reference_passed": True,
        }
        write(args.output / f"path_{name}.json", result)
        cases[name] = result
    after = hashes(NEW_SOURCES)
    operator_after = hashes(protocol["prior"]["operator_source_hashes"])
    reused_input_checks = {
        protocol["prior"]["summary_path"]: protocol["prior"]["summary_sha256"]
    }
    reused_input_checks.update(
        {item["path"]: item["sha256"] for item in protocol["prior"]["anchors"].values()}
    )
    prior_inputs_unchanged = hashes(reused_input_checks) == reused_input_checks
    unchanged = (
        before == after
        and operator_after == protocol["prior"]["operator_source_hashes"]
        and prior_inputs_unchanged
    )
    result = {
        **identity,
        "finished_utc": datetime.now(timezone.utc).isoformat(),
        "body_seconds": time.perf_counter() - started,
        "cases": cases,
        "refinement_source_hashes_after": after,
        "operator_source_hashes_after": operator_after,
        "reused_inputs_unchanged": prior_inputs_unchanged,
        "source_unchanged": unchanged,
        "new_grids_run": sum(len(case["new_grids"]) for case in cases.values()),
        "reused_successful_stages": protocol["prior"]["reused_successful_stages"],
        "passed": unchanged
        and len(cases) == len(protocol["prior"]["anchors"])
        and all(case["passed"] for case in cases.values()),
        "interpretation": protocol["interpretation"],
    }
    write(args.output / "summary.json", result)
    print(
        json.dumps(
            {
                "passed": result["passed"],
                "source_unchanged": unchanged,
                "new_grids": result["new_grids_run"],
            }
        ),
        flush=True,
    )
    return 0 if result["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
