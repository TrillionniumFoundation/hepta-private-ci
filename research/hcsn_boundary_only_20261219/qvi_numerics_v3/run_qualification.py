"""Published six-source, fresh 512-point joint QVI value/slope qualification.

The verified snapshots preserve their repository-relative layout so the new
solver loads its pinned v2 arithmetic engine. No input generator runs before
every source and protocol byte matches the supplied immutable published commit.
"""

import time

PROGRAM_STARTED = time.perf_counter()

import argparse
from collections import Counter
import datetime
from fractions import Fraction
import hashlib
import importlib.util
import json
import math
from pathlib import Path
import platform
import re
import resource
import subprocess
import sys

import mpmath


HERE = Path(__file__).resolve().parent
REPO = HERE.parents[2]


def write_json(path, value):
    with path.open("x") as stream:
        json.dump(value, stream, indent=2, allow_nan=False)
        stream.write("\n")


def freeze_sources(commit, output, protocol):
    if not re.fullmatch(r"[0-9a-f]{40}", commit):
        raise ValueError("An immutable published 40-character commit is required")
    manifest = []
    for relative in protocol["sources"]:
        path = Path(relative)
        if path.is_absolute() or ".." in path.parts:
            raise ValueError("Only repository-relative source paths are admitted")
        data = (REPO / path).read_bytes()
        published = subprocess.run(["git", "show", commit + ":" + relative], cwd=REPO,
                                   capture_output=True, check=True).stdout
        digest = hashlib.sha256(data).hexdigest()
        if data != published:
            raise RuntimeError("Source differs from published commit: " + relative)
        expected = protocol["pinned_dependencies"].get(relative)
        if expected is not None and digest != expected:
            raise RuntimeError("Pinned v2 dependency changed: " + relative)
        destination = output / "sources" / path
        destination.parent.mkdir(parents=True, exist_ok=True)
        with destination.open("xb") as stream:
            stream.write(data)
        manifest.append({"path": relative, "snapshot": str(destination.relative_to(output)),
                         "bytes": len(data), "sha256": digest})
    if len(manifest) != 6 or len({row["path"] for row in manifest}) != 6:
        raise RuntimeError("Exactly six distinct frozen sources are required")
    record = {"schema": "hcsn.qvi-joint-qualification.source-freeze.v1", "published_commit": commit,
              "frozen_before_input_generation": True, "sources": manifest,
              "python": sys.version, "mpmath": mpmath.__version__, "platform": platform.platform(),
              "started_utc": datetime.datetime.now(datetime.timezone.utc).isoformat()}
    write_json(output / "SOURCE_FREEZE.json", record)
    return record


def load_snapshot(label, path):
    spec = importlib.util.spec_from_file_location(label, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def compare(result, oracle, protocol, base):
    comparison = base.compare(result, oracle, protocol)
    lo, hi = map(Fraction, result["center_derivative_interval"])
    point = Fraction.from_float(result["center_derivative"])
    radius = Fraction(result["derivative_absolute_error_upper"])
    allowance_lower = Fraction(result["derivative_requested_error_lower"])
    allowance = (Fraction.from_float(protocol["solver"]["derivative_absolute_tolerance"])
                 + abs(point)*Fraction.from_float(protocol["solver"]["derivative_relative_tolerance"]))
    relative_error_upper = radius / lo if lo > 0 else None
    comparison["checks"].update({
        "returned_derivative_error_accounted": max(abs(lo-point), abs(hi-point)) <= radius <= allowance_lower <= allowance,
        "rigorous_derivative_relative_error": relative_error_upper is not None and
            relative_error_upper <= Fraction(protocol["maximum_rigorous_derivative_relative_error"]),
        "both_accuracy_flags": result["within_requested_tolerance"] is True and result["derivative_within_requested_tolerance"] is True,
        "refinement_counter_consistency": 0 <= result["boundary_first_accepted_iteration"] <= result["root_iterations"],
    })
    accepted = all(comparison["checks"].values())
    comparison.update({"passed": accepted,
                       "returned_derivative_point_accuracy_qualified": accepted,
                       "derivative_midpoint_accuracy_claimed": accepted,
                       "derivative_point_error_upper_exact": str(radius),
                       "derivative_relative_error_upper_exact": str(relative_error_upper) if relative_error_upper is not None else None,
                       "derivative_relative_error_upper": float(relative_error_upper) if relative_error_upper is not None else None,
                       "derivative_precision_scope": "Ideal stationary center derivative at exact binary64 inputs; no network or dynamic-adjoint accuracy claim"})
    return comparison


def controls(protocol, base):
    cases = base.controls(protocol)
    physical = {"drift": .1, "diffusion": .5, "discount": .8, "refractory": .4,
                "reset_level": 1., "reward_slope": 1.2, "event_cost": .15}
    cases.append({"case": "unattainable_positive_gap_derivative_tolerance", "physics": physical, "center": .2,
                  "options": {**protocol["solver"], "derivative_absolute_tolerance": math.ulp(0.),
                              "derivative_relative_tolerance": 0.}})
    return cases


def worker(args):
    output = Path(args.output).resolve()
    output.mkdir(parents=True, exist_ok=False)
    protocol = json.loads((HERE / "QUALIFICATION_PROTOCOL.json").read_text())
    freeze = freeze_sources(args.published_commit, output, protocol)
    protocol_path = output / "sources" / str((HERE / "QUALIFICATION_PROTOCOL.json").relative_to(REPO))
    if protocol != json.loads(protocol_path.read_text()):
        raise RuntimeError("Protocol changed during source capture")
    if mpmath.__version__ != protocol["oracle"]["mpmath_version"]:
        raise RuntimeError("Pinned mpmath version differs")
    sys.dont_write_bytecode = True
    solver = load_snapshot("_joint_qualified_solver", output / "sources" / protocol["solver_module"])
    independent = load_snapshot("_joint_qualified_oracle", output / "sources" / protocol["oracle_module"])
    base = load_snapshot("_joint_qualified_v2_functions", output / "sources" / protocol["generator_module"])
    before = time.perf_counter()
    configurations = base.configurations(protocol)
    inputs = []
    for config in configurations:
        for center in independent.centers(config["physics"]):
            inputs.append({"index": len(inputs), **config, **center})
    if len(inputs) != protocol["point_count"]:
        raise RuntimeError("Generated physical count disagrees with frozen protocol")
    construction_seconds = time.perf_counter()-before
    write_json(output / "INPUTS.json", inputs)
    records, options = [], protocol["solver"]
    scientific_started = time.perf_counter()
    with (output / "POINTS.jsonl").open("x") as stream:
        for item in inputs:
            clock = time.perf_counter()
            record = {"index": item["index"], "input": item}
            before = time.perf_counter()
            try:
                record["oracle"] = independent.enclose(item["physics"], item["center"])
                record["oracle_status"] = "completed"
            except Exception as error:
                record.update({"oracle_status": "error", "oracle_error": type(error).__name__ + ": " + str(error)})
            record["oracle_wall_seconds"] = time.perf_counter()-before
            before = time.perf_counter()
            try:
                record["result"] = solver.boundary_map(item["physics"], item["center"], **options)
                record["solver_status"] = "accepted"
            except solver.PrecisionUnavailable as error:
                record.update({"solver_status": "rejected", "solver_error": type(error).__name__ + ": " + str(error)})
            except Exception as error:
                record.update({"solver_status": "unexpected_error", "solver_error": type(error).__name__ + ": " + str(error)})
            record["solver_wall_seconds"] = time.perf_counter()-before
            before = time.perf_counter()
            if record["solver_status"] == "accepted" and record["oracle_status"] == "completed":
                try:
                    record["comparison"] = compare(record["result"], record["oracle"], protocol, base)
                except Exception as error:
                    record["comparison"] = {"passed": False, "error": type(error).__name__ + ": " + str(error)}
            record["comparison_wall_seconds"] = time.perf_counter()-before
            record["point_wall_before_persistence_seconds"] = time.perf_counter()-clock
            records.append(record)
            stream.write(json.dumps(record, allow_nan=False) + "\n")
            stream.flush()
    scientific_seconds = time.perf_counter()-scientific_started
    negative = []
    for item in controls(protocol, base):
        before = time.perf_counter()
        record = {"input": item, "expected_rejection": False}
        try:
            record["unexpected_result"] = solver.boundary_map(item["physics"], item["center"], **item["options"])
        except solver.PrecisionUnavailable as error:
            record.update({"expected_rejection": True, "error": str(error)})
        except Exception as error:
            record["unexpected_error"] = type(error).__name__ + ": " + str(error)
        record["wall_seconds"] = time.perf_counter()-before
        negative.append(record)
    write_json(output / "NEGATIVE_CONTROLS.json", negative)
    unchanged = all(hashlib.sha256((REPO / row["path"]).read_bytes()).hexdigest() == row["sha256"]
                    and hashlib.sha256((output / row["snapshot"]).read_bytes()).hexdigest() == row["sha256"]
                    for row in freeze["sources"])
    accepted = [r for r in records if r["solver_status"] == "accepted"]
    passed = [r for r in accepted if r.get("comparison", {}).get("passed", False)]
    unique = {json.dumps({"physics": r["physics"], "center": r["center"]}, sort_keys=True) for r in inputs}
    ratios = [Fraction(r["comparison"]["derivative_relative_error_upper_exact"]) for r in passed]
    derivative_errors = [Fraction(r["result"]["derivative_absolute_error_upper"]) for r in accepted]
    summary = {"schema": "hcsn.qvi-joint-qualification.results.v1", "published_commit": args.published_commit,
               "physical_configurations": len(configurations), "physical_point_count": len(records),
               "unique_physical_inputs": len(unique), "seed": protocol["seed"],
               "accepted": len(accepted), "accepted_comparisons_passed": len(passed),
               "solver_rejections": [r["index"] for r in records if r["solver_status"] == "rejected"],
               "solver_errors": [r["index"] for r in records if r["solver_status"] == "unexpected_error"],
               "oracle_errors": [r["index"] for r in records if r["oracle_status"] != "completed"],
               "comparison_failures": [r["index"] for r in accepted if not r.get("comparison", {}).get("passed", False)],
               "all_negative_controls_rejected": len(negative) == 4 and all(r["expected_rejection"] for r in negative),
               "sources_unchanged": unchanged, "full_coverage": len(accepted) == protocol["point_count"],
               "accepted_result_correctness": len(passed) == len(accepted),
               "solver_wall_seconds_sum": sum(r["solver_wall_seconds"] for r in records),
               "oracle_wall_seconds_sum": sum(r["oracle_wall_seconds"] for r in records),
               "comparison_wall_seconds_sum": sum(r["comparison_wall_seconds"] for r in records),
               "input_construction_wall_seconds": construction_seconds, "scientific_loop_wall_seconds": scientific_seconds,
               "negative_control_wall_seconds_sum": sum(r["wall_seconds"] for r in negative),
               "precision_histogram": {str(p): sum(r["result"]["precision_digits"] == p for r in accepted) for p in options["precisions"]},
               "regime_histogram": dict(Counter(r["result"]["regime"] for r in accepted)),
               "successful_scalar_root_iterations_sum": sum(r["result"]["root_iterations"] for r in accepted),
               "extra_iterations_after_boundary_accuracy_sum": sum(r["result"]["root_iterations"]-r["result"]["boundary_first_accepted_iteration"] for r in accepted),
               "maximum_derivative_error_upper_exact": str(max(derivative_errors)) if derivative_errors else None,
               "maximum_derivative_error_upper_display": float(max(derivative_errors)) if derivative_errors else None,
               "maximum_rigorous_derivative_relative_error_exact": str(max(ratios)) if ratios else None,
               "maximum_rigorous_derivative_relative_error": float(max(ratios)) if ratios else None,
               "worker_wall_before_summary_seconds": time.perf_counter()-PROGRAM_STARTED,
               "peak_rss": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
               "peak_rss_unit": "KiB on Linux; bytes on macOS", "scope": protocol["purpose"],
               "failed_call_iteration_note": "Original exception paths retain all times and reasons but do not expose partial internal iteration counts"}
    summary["overall_passed"] = (summary["full_coverage"] and summary["accepted_result_correctness"]
                                  and not summary["oracle_errors"] and not summary["solver_errors"]
                                  and summary["all_negative_controls_rejected"] and unchanged)
    write_json(output / "SUMMARY.json", summary)
    write_json(output / "FILES.json", [{"path": str(p.relative_to(output)), "bytes": p.stat().st_size,
                                       "sha256": hashlib.sha256(p.read_bytes()).hexdigest()}
                                      for p in sorted(output.rglob("*")) if p.is_file()])
    print(json.dumps(summary), flush=True)
    return 0 if summary["overall_passed"] else 1


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--published-commit", required=True)
    parser.add_argument("--output", required=True)
    parser.add_argument("--worker", action="store_true", help=argparse.SUPPRESS)
    args = parser.parse_args()
    if args.worker:
        return worker(args)
    output = Path(args.output).resolve()
    output.mkdir(parents=True, exist_ok=False)
    command = [sys.executable, str(Path(__file__).resolve()), "--worker", "--published-commit",
               args.published_commit, "--output", str(output / "raw")]
    before = time.perf_counter()
    with (output / "stdout.txt").open("xb") as out, (output / "stderr.txt").open("xb") as err:
        completed = subprocess.run(command, cwd=REPO, stdout=out, stderr=err, check=False)
    receipt = {"schema": "hcsn.qvi-joint-qualification.execution.v1", "returncode": completed.returncode,
               "published_commit": args.published_commit, "process_wall_seconds": time.perf_counter()-before,
               "controller_wall_before_receipt_seconds": time.perf_counter()-PROGRAM_STARTED,
               "python": sys.version, "platform": platform.platform(),
               "command": [Path(command[0]).name, "run_qualification.py", "--worker", "--published-commit", args.published_commit, "--output", "raw"]}
    write_json(output / "EXECUTION.json", receipt)
    print(json.dumps(receipt), flush=True)
    return completed.returncode


if __name__ == "__main__":
    raise SystemExit(main())
