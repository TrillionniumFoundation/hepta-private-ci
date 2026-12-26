"""Retained old-data development or source-frozen stationary BP qualification."""

import time

PROGRAM_STARTED = time.perf_counter()

import argparse
import datetime
from decimal import Decimal
import hashlib
import importlib.util
import json
from pathlib import Path
import platform
import re
import shutil
import subprocess
import sys
import traceback

import numpy as np


HERE = Path(__file__).resolve().parent
REPO = HERE.parents[2]
PREFIX = "research/hcsn_boundary_only_20261219/"
SOURCE_PATHS = [
    PREFIX + "qvi_stationary_bp_v1/" + name
    for name in ("stationary_bp.py", "fraction_review.py", "case_factory.py",
                 "run_validation.py", "DEVELOPMENT_PROTOCOL.json", "QUALIFICATION_PROTOCOL.json")
] + [PREFIX + name for name in ("qvi_numerics_v2/enclosed_network.py",
                               "qvi_numerics_v3/boundary_and_slope.py",
                               "qvi_numerics_v2/enclosed_boundary.py")]
OLD_ARCHIVE = PREFIX + "qvi_numerics_v2/network_evidence/network_enclosure_development_v1.tar.gz"


def write(path, value):
    with Path(path).open("x") as stream:
        json.dump(value, stream, allow_nan=False, separators=(",", ":"))
        stream.write("\n")


def load(label, path):
    spec = importlib.util.spec_from_file_location(label, path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[label] = module
    spec.loader.exec_module(module)
    return module


def source_freeze(args):
    files = {path: hashlib.sha256((REPO / path).read_bytes()).hexdigest() for path in SOURCE_PATHS}
    manifest = None
    if args.mode == "qualification":
        if args.source_manifest is None:
            raise ValueError("Qualification requires the exact published source manifest")
        manifest = json.loads(args.source_manifest.read_text())
        commit = manifest.get("source_commit", "")
        if not re.fullmatch("[0-9a-f]{40}", commit) or manifest.get("files") != files:
            raise ValueError("Published source manifest does not match all nine exact files")
        for path in SOURCE_PATHS:
            published = subprocess.run(["git", "show", commit + ":" + path], cwd=REPO,
                                       capture_output=True, check=True, timeout=30).stdout
            if published != (REPO / path).read_bytes():
                raise ValueError("Working source differs from actual published Git object: " + path)
    elif args.source_manifest is not None:
        raise ValueError("Development must not be described as published fresh qualification")
    args.output.mkdir(parents=True, exist_ok=False)
    snapshot = args.output / "source_snapshot"
    identities = []
    for path in SOURCE_PATHS:
        dest = snapshot / path
        dest.parent.mkdir(parents=True, exist_ok=True)
        data = (REPO / path).read_bytes()
        if hashlib.sha256(data).hexdigest() != files[path]:
            raise RuntimeError("Source changed while freezing: " + path)
        with dest.open("xb") as stream:
            stream.write(data)
        identities.append({"path": path, "sha256": files[path], "bytes": len(data)})
    if args.mode == "development":
        dest = snapshot / OLD_ARCHIVE
        dest.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(REPO / OLD_ARCHIVE, dest)
    record = {"schema": "hcsn.stationary-bp.source-freeze.v1", "mode": args.mode,
              "source_manifest": manifest, "sources": identities,
              "source_snapshot_before_input_generation": True,
              "runtime": {"python": sys.version, "numpy": np.__version__, "platform": platform.platform()},
              "started_utc": datetime.datetime.now(datetime.timezone.utc).isoformat(),
              "setup_and_source_verification_seconds": time.perf_counter() - PROGRAM_STARTED}
    write(args.output / "SOURCE_FREEZE.json", record)
    return snapshot, record


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--mode", choices=("development", "qualification"), required=True)
    parser.add_argument("--source-manifest", type=Path)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    args.output = args.output.resolve()
    snapshot, freeze = source_freeze(args)
    scientific_path = snapshot / PREFIX / "qvi_stationary_bp_v1"
    sys.dont_write_bytecode = True
    solver = load("stationary_bp", scientific_path / "stationary_bp.py")
    checker = load("_stationary_bp_fraction_review", scientific_path / "fraction_review.py")
    factory = load("_stationary_bp_case_factory", scientific_path / "case_factory.py")
    protocol_name = "DEVELOPMENT_PROTOCOL.json" if args.mode == "development" else "QUALIFICATION_PROTOCOL.json"
    protocol = json.loads((scientific_path / protocol_name).read_text())
    cases, generation, old_member = (factory.development() if args.mode == "development"
                                     else factory.qualification(protocol))
    if old_member is not None:
        with (args.output / "ORIGINAL_OLD_REPLAY_RAW.json").open("xb") as stream:
            stream.write(old_member)
    write(args.output / "INPUTS.json", {"mode": args.mode, "protocol": protocol,
                                       "generation": generation, "cases": cases})
    results = []
    science_started = time.perf_counter()
    with (args.output / "RESULTS.jsonl").open("x") as stream:
        for index, case in enumerate(cases):
            started = time.perf_counter()
            record = {"index": index, "case": case, "completed": False, "passed": False}
            try:
                before = time.perf_counter()
                result = solver.certify(**case["request"])
                record["solver_seconds"] = time.perf_counter() - before
                record["result"] = result
                before = time.perf_counter()
                review = checker.review(result)
                record["fraction_review_seconds"] = time.perf_counter() - before
                record["review"] = review
                record["completed"] = True
                record["decision_matches_protocol"] = result["accepted"] == case["expected_accepted"]
                record["passed"] = record["decision_matches_protocol"] and review["all_passed"]
            except Exception as error:
                record["exception"] = {"type": type(error).__name__, "message": str(error),
                                       "traceback": traceback.format_exc()}
            record["case_wall_before_persistence_seconds"] = time.perf_counter() - started
            stream.write(json.dumps(record, allow_nan=False, separators=(",", ":")) + "\n")
            stream.flush()
            results.append(record)
    science_seconds = time.perf_counter() - science_started
    unchanged = all(hashlib.sha256((REPO / row["path"]).read_bytes()).hexdigest() == row["sha256"]
                    and hashlib.sha256((snapshot / row["path"]).read_bytes()).hexdigest() == row["sha256"]
                    for row in freeze["sources"])
    completed = [row for row in results if row["completed"]]
    accepted = [row for row in completed if row["result"]["accepted"]]
    expected_count = protocol["expected_cases"] if args.mode == "development" else protocol["expected_total_cases"]
    checks = [value for row in completed for value in row["review"]["checks"].values()]
    counters = {}
    for row in completed:
        for group, source in (("stationary_derivative", row["result"]["counts"]),
                              ("stationary_boundary", row["result"]["boundary_validation"]["counts"])):
            for key, value in source.items():
                counters[group + "." + key] = counters.get(group + "." + key, 0) + value
    bounds = {name: str(max((Decimal(row["result"]["best_enclosure"][name]) for row in accepted),
                            default=Decimal(0)))
              for name in ("fixed_point_error_upper", "diagonal_error_upper", "jacobian_error_upper",
                           "maximum_budget_ratio_upper")}
    for name in ("jvp", "vjp"):
        bounds[name + "_error_upper"] = str(max((Decimal(row["result"]["best_enclosure"][name]["error_upper"])
                                                 for row in accepted), default=Decimal(0)))
    summary = {"schema": "hcsn.stationary-bp.validation-results.v1", "mode": args.mode,
               "source_manifest": freeze["source_manifest"], "case_count": len(results),
               "expected_case_count": expected_count, "completed_count": len(completed),
               "accepted_count": len(accepted), "expected_rejected_count": sum(not row["expected_accepted"] for row in cases),
               "passed_case_count": sum(row["passed"] for row in results), "source_unchanged": unchanged,
               "fraction_checks_count": len(checks), "fraction_checks_passed": sum(checks),
               "immediate_cycle_exact_oracle_cases": sum(row["review"]["linear_oracle_used"] for row in completed),
               "maximum_accepted_bounds": bounds, "counters": counters,
               "failed_cases": [row["case"]["label"] for row in results if not row["passed"]],
               "solver_seconds_sum": sum(row.get("solver_seconds", 0.) for row in results),
               "fraction_review_seconds_sum": sum(row.get("fraction_review_seconds", 0.) for row in results),
               "science_and_case_persistence_seconds": science_seconds,
               "workflow_seconds_before_summary": time.perf_counter() - PROGRAM_STARTED,
               "construction": generation,
               "scope": "Exact binary64 inputs; stationary eta Jacobian/JVP/VJP, declared norm and Decimal arithmetic basis; not dynamic or arbitrary loss BP",
               "passed": len(results) == expected_count and all(row["passed"] for row in results) and unchanged}
    write(args.output / "SUMMARY.json", summary)
    inventory = [{"path": str(path.relative_to(args.output)), "bytes": path.stat().st_size,
                  "sha256": hashlib.sha256(path.read_bytes()).hexdigest()}
                 for path in sorted(args.output.rglob("*")) if path.is_file()]
    write(args.output / "FILES.json", inventory)
    print(json.dumps({key: value for key, value in summary.items()
                      if key not in {"source_manifest", "construction", "counters"}}, allow_nan=False))
    return 0 if summary["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
