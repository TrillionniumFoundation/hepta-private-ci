"""Frozen small qualification for margin inversion and protected head edits.

Publish this runner and protocol first. Each stage writes an immutable receipt;
timings describe this shared host and do not support a training-speed claim.
"""

import argparse
from dataclasses import asdict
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

import mpmath as mp
import numpy as np
import scipy

from margin_edit import FixedPathMarginCurve, minimum_norm_edit
from test_margin_edit import affine_reference

HERE = Path(__file__).resolve().parent
SOURCE_FILES = [
    "margin_edit.py",
    "test_margin_edit.py",
    "qualify.py",
    "protocol.json",
    "THEORY_ZH.md",
    "README.md",
    "../smooth_risk.py",
    "../moving_boundary.py",
]


def source_hashes():
    return {
        name: hashlib.sha256((HERE / name).read_bytes()).hexdigest()
        for name in SOURCE_FILES
    }


def json_value(value):
    if isinstance(value, dict):
        return {str(key): json_value(item) for key, item in value.items()}
    if isinstance(value, (tuple, list)):
        return [json_value(item) for item in value]
    if isinstance(value, np.ndarray):
        return json_value(value.tolist())
    if isinstance(value, np.generic):
        return json_value(value.item())
    if isinstance(value, float) and not math.isfinite(value):
        return {"nonfinite": str(value)}
    return value


def write_json(path, value):
    with path.open("x", encoding="utf-8") as stream:
        json.dump(
            json_value(value), stream, indent=2, ensure_ascii=False, allow_nan=False
        )
        stream.write("\n")


def root_options(protocol):
    return {
        key: protocol[key]
        for key in (
            "margin_bounds",
            "probability_tolerance",
            "margin_xtol",
            "max_iterations",
        )
    }


def new_curve(protocol, times, boundary, profile):
    return FixedPathMarginCurve(
        times,
        boundary,
        protocol["drift"],
        protocol["sigma"],
        discount=protocol["discount"],
        cutoff=protocol["cutoff"],
        **profile,
    )


def setup_record(curve):
    return {
        "profile": asdict(curve.profile),
        "identity": curve.profile_identity,
        "normalization": asdict(curve.normalization),
        "construction_seconds": curve.construction_seconds,
        "normalization_constructions": 1,
    }


def cost_record(roots, *, edit_candidates=(), coarse_checks=0, reference_checks=0):
    return {
        "root_solves": len(roots),
        "function_requests": sum(row["function_requests"] for row in roots),
        "actual_channel_evaluations_inside_roots": sum(
            row["channel_evaluations"] for row in roots
        ),
        "root_iterations": sum(row["iterations"] for row in roots),
        "root_seconds": sum(row["seconds"] for row in roots),
        "separate_coarse_validation_evaluations": coarse_checks,
        "separate_reference_validation_evaluations": reference_checks,
        "svd_calls": sum(row["svd_calls"] for row in edit_candidates),
        "svd_seconds": sum(row["seconds"] for row in edit_candidates),
    }


def qualify_curve(name, protocol, output):
    boundary = protocol["curves"][name]
    coarse = new_curve(
        protocol, protocol["times"], boundary, protocol["coarse_profile"]
    )
    reference = new_curve(
        protocol, protocol["times"], boundary, protocol["reference_profile"]
    )
    weights, feature = np.array(protocol["weights"]), np.array(protocol["feature"])
    original = asdict(coarse.evaluate(float(feature @ weights)))
    roots, edits, records = [], [], []
    coarse_checks, reference_checks = 1, 0
    for index, target in enumerate(protocol["targets"]):
        record = {"target": target, "passed": False}
        try:
            root = coarse.solve(target, **root_options(protocol))
            roots.append(root)
            record["root"] = root
            if root["accepted"]:
                edit = minimum_norm_edit(
                    weights,
                    feature,
                    root["margin"],
                    protected_rows=protocol["protected_rows"],
                    constraint_tolerance=protocol["constraint_tolerance"],
                    maximum_update_norm=protocol["maximum_update_norm"],
                )
                edits.append(edit)
                record["edit"] = edit
                if edit["accepted"]:
                    margin = float(feature @ edit["proposed_weights"])
                    coarse_checks += 1
                    actual = asdict(coarse.evaluate(margin))
                    reference_checks += 1
                    fine = asdict(reference.evaluate(margin))
                    record.update(
                        actual_margin=margin, actual_risk=actual, refined_risk=fine
                    )
                    record["checks"] = {
                        "actual_risk": abs(actual["value"] - target)
                        <= protocol["probability_tolerance"],
                        "refined_risk": abs(fine["value"] - target)
                        <= protocol["refined_probability_tolerance"],
                        "edit_residual": edit["maximum_edit_residual"]
                        <= protocol["constraint_tolerance"],
                        "protected_residual": edit["maximum_protection_residual"]
                        <= protocol["constraint_tolerance"],
                        "weights_unchanged": bool(
                            np.array_equal(weights, protocol["weights"])
                        ),
                        "candidate_readonly": not edit[
                            "proposed_weights"
                        ].flags.writeable,
                    }
                    record["passed"] = all(record["checks"].values())
        except Exception as failure:
            record.update(
                error_type=type(failure).__name__,
                error=str(failure),
                traceback=traceback.format_exc(),
            )
        write_json(output / f"curve_{name}_target_{index}.json", record)
        records.append(record)
    margins = [
        row["root"]["margin"] for row in records if row.get("root", {}).get("accepted")
    ]
    ordered = len(margins) == len(protocol["targets"]) and all(
        a > b for a, b in zip(margins, margins[1:])
    )
    return {
        "curve": name,
        "setups": {
            "coarse": setup_record(coarse),
            "reference": setup_record(reference),
        },
        "original_risk": original,
        "records": records,
        "strict_root_order_on_targets": ordered,
        "costs": cost_record(
            roots,
            edit_candidates=edits,
            coarse_checks=coarse_checks,
            reference_checks=reference_checks,
        ),
        "passed": ordered and all(row["passed"] for row in records),
    }


def qualify_affine(curve, protocol):
    records = []
    with mp.workdps(protocol["reference_decimal_digits"]):
        for margin in protocol["affine_reference_margins"]:
            exact = affine_reference(
                margin,
                protocol["drift"],
                protocol["sigma"],
                protocol["times"][-1],
                protocol["discount"],
            )
            target = float(exact)
            root = curve.solve(target, **root_options(protocol))
            error = None if root["margin"] is None else abs(root["margin"] - margin)
            records.append(
                {
                    "known_margin": margin,
                    "reference_risk_decimal": mp.nstr(exact, 100),
                    "target_float": target,
                    "root": root,
                    "margin_error": error,
                    "passed": root["accepted"]
                    and error <= protocol["affine_margin_tolerance"],
                }
            )
    return {
        "reference": "Independent mpmath affine F/G and entrance slopes; inputs are the same binary64 values.",
        "decimal_digits": protocol["reference_decimal_digits"],
        "records": records,
        "costs": cost_record([row["root"] for row in records]),
        "passed": all(row["passed"] for row in records),
    }


def qualify_contact(curve, protocol):
    records, roots = [], []
    options = root_options(protocol)
    options["probability_tolerance"] = protocol["near_contact_probability_tolerance"]
    for deficit in protocol["near_contact_deficits"]:
        target = 1 - deficit
        step = protocol["target_difference_fraction"] * deficit
        center, lower, upper = [
            curve.solve(p, **options) for p in (target, target - step, target + step)
        ]
        roots.extend((center, lower, upper))
        accepted = all(row["accepted"] for row in (center, lower, upper))
        derivative = (
            (upper["margin"] - lower["margin"]) / (2 * step) if accepted else None
        )
        relative = (
            abs(derivative / center["contact_asymptotic_inverse_sensitivity"] - 1)
            if accepted
            else None
        )
        records.append(
            {
                "deficit": deficit,
                "probability_step": step,
                "center": center,
                "lower_target": lower,
                "upper_target": upper,
                "inverse_finite_difference": derivative,
                "asymptotic_relative_error": relative,
                "passed": accepted and derivative < 0,
            }
        )
    conditions = [
        abs(row["inverse_finite_difference"]) for row in records if row["passed"]
    ]
    increasing = len(conditions) == len(records) and all(
        a < b for a, b in zip(conditions, conditions[1:])
    )
    last_error = records[-1]["asymptotic_relative_error"]
    limit_agreement = (
        last_error is not None
        and last_error <= protocol["last_contact_condition_relative_tolerance"]
    )
    return {
        "records": records,
        "increasing_sensitivity_magnitude": increasing,
        "last_condition_limit_agreement": limit_agreement,
        "costs": cost_record(roots),
        "interpretation": "A local conditioning diagnostic, not uniform finite-grid invertibility or an error certificate.",
        "passed": increasing
        and limit_agreement
        and all(row["passed"] for row in records),
    }


def qualify_constraints(curve, protocol):
    weights = protocol["weights"]
    shared = protocol["shared_consistent"]
    consistent = minimum_norm_edit(
        weights,
        shared["features"],
        shared["target_margins"],
        protected_rows=shared["protected_rows"],
        constraint_tolerance=protocol["constraint_tolerance"],
    )
    expected_error = float(
        np.max(np.abs(consistent["delta"] - shared["expected_delta"]))
    )
    failures, roots, edits = [], [], [consistent]
    for name in protocol["expected_failures"]:
        row = {"case": name, "passed": False}
        try:
            if name in ("target_zero", "target_one"):
                try:
                    row["unexpected_return"] = curve.solve(
                        0 if name == "target_zero" else 1
                    )
                except ValueError as failure:
                    row.update(
                        error_type=type(failure).__name__,
                        error=str(failure),
                        passed=True,
                    )
            elif name in ("unbracketed_target", "root_budget"):
                options = root_options(protocol)
                if name == "unbracketed_target":
                    options["margin_bounds"] = (0, 0.02)
                    receipt = curve.solve(0.5, **options)
                else:
                    options["max_iterations"] = 1
                    receipt = curve.solve(0.37, **options)
                roots.append(receipt)
                row.update(
                    receipt=receipt,
                    passed=not receipt["accepted"] and bool(receipt["error"]),
                )
            else:
                arguments = {
                    "duplicate_feature_conflict": (
                        [[1, 1, 0], [1, 1, 0]],
                        [0.3, 0.5],
                        {},
                    ),
                    "fully_protected": (
                        protocol["feature"],
                        0.4,
                        {"protected_rows": np.eye(3)},
                    ),
                    "update_budget": (
                        protocol["feature"],
                        0.4,
                        {"maximum_update_norm": 0.001},
                    ),
                    "zero_feature": ([0, 0, 0], 0.1, {}),
                }
                features, targets, extra = arguments[name]
                receipt = minimum_norm_edit(
                    weights,
                    features,
                    targets,
                    constraint_tolerance=protocol["constraint_tolerance"],
                    **extra,
                )
                edits.append(receipt)
                row.update(
                    receipt=receipt,
                    passed=not receipt["accepted"] and bool(receipt["error"]),
                )
        except Exception as failure:
            row.update(
                error_type=type(failure).__name__,
                error=str(failure),
                traceback=traceback.format_exc(),
            )
        failures.append(row)
    return {
        "consistent": consistent,
        "expected_delta_error": expected_error,
        "expected_failures": failures,
        "costs": cost_record(roots, edit_candidates=edits),
        "passed": consistent["accepted"]
        and expected_error <= protocol["constraint_tolerance"]
        and all(row["passed"] for row in failures),
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source-commit", required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    if not re.fullmatch(r"[0-9a-f]{40}", args.source_commit):
        parser.error("--source-commit must be the full published source commit")
    protocol = json.loads((HERE / "protocol.json").read_text())
    before = source_hashes()
    args.output.mkdir(parents=True, exist_ok=False)
    started = time.perf_counter()
    identity = {
        "started_utc": datetime.now(timezone.utc).isoformat(),
        "declared_published_source_commit": args.source_commit,
        "source_hashes_before": before,
        "protocol": protocol,
        "environment": {
            "python": sys.version,
            "platform": platform.platform(),
            "numpy": np.__version__,
            "scipy": scipy.__version__,
            "mpmath": mp.__version__,
            "logical_cpus": os.cpu_count(),
            "threads": {
                key: os.environ.get(key)
                for key in (
                    "OPENBLAS_NUM_THREADS",
                    "OMP_NUM_THREADS",
                    "MKL_NUM_THREADS",
                )
            },
        },
        "timing_scope": "Body and stage times start after imports; shared-host diagnostic timing only.",
    }
    write_json(args.output / "started.json", identity)
    stages = {}

    def stage(name, operation):
        timer = time.perf_counter()
        try:
            result = operation()
        except Exception as failure:
            result = {
                "passed": False,
                "error_type": type(failure).__name__,
                "error": str(failure),
                "traceback": traceback.format_exc(),
            }
        result["stage_seconds"] = time.perf_counter() - timer
        write_json(args.output / f"{name}.json", result)
        stages[name] = result
        print(
            json.dumps(
                {
                    "stage": name,
                    "passed": result["passed"],
                    "seconds": result["stage_seconds"],
                }
            ),
            flush=True,
        )

    for name in protocol["curves"]:
        stage(
            f"curve_{name}",
            lambda name=name: qualify_curve(name, protocol, args.output),
        )
    try:
        affine = new_curve(
            protocol, [0, protocol["times"][-1]], [0, 0], protocol["coarse_profile"]
        )
        write_json(args.output / "affine_setup.json", setup_record(affine))
        stage("affine_reference", lambda: qualify_affine(affine, protocol))
        stage("near_contact", lambda: qualify_contact(affine, protocol))
        stage(
            "shared_constraints_and_failures",
            lambda: qualify_constraints(affine, protocol),
        )
    except Exception as failure:
        stages["affine_setup"] = {
            "passed": False,
            "error_type": type(failure).__name__,
            "error": str(failure),
            "traceback": traceback.format_exc(),
        }
        write_json(args.output / "affine_setup_failure.json", stages["affine_setup"])
    after = source_hashes()
    summary = {
        **identity,
        "finished_utc": datetime.now(timezone.utc).isoformat(),
        "body_seconds_after_imports": time.perf_counter() - started,
        "source_hashes_after": after,
        "source_unchanged": before == after,
        "stages": stages,
        "passed": before == after
        and len(stages) == 6
        and all(row["passed"] for row in stages.values()),
    }
    write_json(args.output / "summary.json", summary)
    print(
        json.dumps(
            {
                "passed": summary["passed"],
                "source_unchanged": summary["source_unchanged"],
                "body_seconds": summary["body_seconds_after_imports"],
            }
        ),
        flush=True,
    )
    return 0 if summary["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
