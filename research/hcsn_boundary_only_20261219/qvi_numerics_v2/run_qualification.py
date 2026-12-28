"""Run the published 512-point QVI enclosure protocol with complete originals.

Input generation starts only after all four files match the supplied immutable
Git commit. The outer process preserves interpreter startup, logs and failures.
"""

import time

PROGRAM_STARTED = time.perf_counter()

import argparse
import datetime
from decimal import Decimal
from fractions import Fraction
import hashlib
import importlib.util
import json
import math
from pathlib import Path
import platform
import random
import re
import resource
import subprocess
import sys

import mpmath

solver = None
independent = None


HERE = Path(__file__).resolve().parent
REPO = HERE.parents[2]


def write_json(path, value):
    with path.open("x") as stream:
        json.dump(value, stream, indent=2, allow_nan=False)
        stream.write("\n")


def freeze_sources(commit, output, protocol):
    if not re.fullmatch(r"[0-9a-f]{40}", commit):
        raise ValueError("An immutable 40-character published commit is required")
    snapshots = output / "sources"
    snapshots.mkdir()
    manifest = []
    for name in protocol["sources"]:
        source = HERE / name
        path = str(source.relative_to(REPO))
        published = subprocess.run(["git", "show", commit + ":" + path], cwd=REPO,
                                   check=True, capture_output=True).stdout
        data = source.read_bytes()
        if data != published:
            raise RuntimeError("Local source differs from published commit: " + name)
        digest = hashlib.sha256(data).hexdigest()
        if name == "enclosed_boundary.py" and digest != protocol["solver_source_sha256"]:
            raise RuntimeError("Solver does not match the frozen protocol")
        (snapshots / name).write_bytes(data)
        manifest.append({"path": path, "snapshot": "sources/" + name,
                         "sha256": digest, "bytes": len(data)})
    record = {"schema": "hcsn.qvi-enclosure-qualification.source-freeze.v1", "published_commit": commit,
              "frozen_before_input_generation": True, "sources": manifest,
              "python": sys.version, "mpmath": mpmath.__version__, "platform": platform.platform(),
              "started_utc": datetime.datetime.now(datetime.timezone.utc).isoformat()}
    write_json(output / "SOURCE_FREEZE.json", record)
    return record


def configurations(protocol):
    settings = []
    for epsilon in protocol["anchor_epsilon_levels"]:
        for mu in protocol["anchor_drift_values"]:
            p = {"drift": mu, "diffusion": .7, "discount": .9,
                 "refractory": -math.log1p(-epsilon) / .9,
                 "reset_level": .35, "reward_slope": 1.3, "event_cost": .15}
            settings.append({"kind": "fixed_anchor", "epsilon_requested": epsilon, "physics": p})
    rng = random.Random(protocol["seed"])
    ranges = protocol["seeded_log10_ranges"]

    def logarithmic(name):
        return 10. ** rng.uniform(*ranges[name])

    for index in range(protocol["seeded_configurations"]):
        epsilon = logarithmic("epsilon_requested")
        sign = protocol["drift_sign_cycle"][index % len(protocol["drift_sign_cycle"])]
        mu = 0. if sign == 0 else sign * logarithmic("nonzero_drift_magnitude")
        sigma, rho = logarithmic("diffusion"), logarithmic("discount")
        slope, cost = logarithmic("reward_slope"), logarithmic("event_cost")
        H = rng.uniform(*protocol["seeded_reset_range"])
        p = {"drift": mu, "diffusion": sigma, "discount": rho,
             "refractory": -math.log1p(-epsilon) / rho,
             "reset_level": H, "reward_slope": slope, "event_cost": cost}
        settings.append({"kind": "seeded_logrange", "epsilon_requested": epsilon, "physics": p})
    if len(settings) != protocol["physical_configurations"]:
        raise RuntimeError("Frozen configuration count disagrees with the generator")
    return [{"configuration_index": i, **item} for i, item in enumerate(settings)]


def bounds(text):
    return tuple(Fraction(Decimal(value)) for value in text)


def compare(result, oracle, protocol):
    blo, bhi = bounds(result["boundary_interval"])
    olo, ohi = bounds(oracle["boundary_interval"])
    dlo, dhi = bounds(result["center_derivative_interval"])
    odlo, odhi = bounds(oracle["derivative_interval"])
    point = Fraction(result["boundary"])
    radius = Fraction(Decimal(result["absolute_error_upper"]))
    lower_allowance = Fraction(Decimal(result["requested_error_lower"]))
    allowance = Fraction(protocol["solver"]["absolute_tolerance"]) + Fraction(protocol["solver"]["relative_tolerance"]) * abs(point)
    oracle_point = Fraction(Decimal(oracle["point250"]["boundary"]))
    scale = max(Fraction(1), abs(oracle_point))
    width_limit = Fraction(Decimal(protocol["oracle"]["maximum_boundary_interval_width_per_unit_scale"])) * scale
    difference_limit = Fraction(Decimal(protocol["oracle"]["maximum_two_precision_point_difference_per_unit_scale"]))
    checks = {
        "returned_point_error_accounted": max(abs(blo - point), abs(bhi - point)) <= radius <= lower_allowance <= allowance,
        "oracle_boundary_enclosure_contained": blo <= olo <= ohi <= bhi,
        "oracle_derivative_enclosure_contained": dlo <= odlo <= odhi <= dhi,
        "oracle_boundary_width_qualified": 0 <= ohi - olo <= width_limit,
        "point160_and_point250_agree": Fraction(Decimal(oracle["two_precision_relative_to_unit_scale"])) <= difference_limit,
        "derivative_physical_range": 0 < dlo <= dhi <= 1,
    }
    return {"checks": checks, "passed": all(checks.values()),
            "boundary_intervals_overlap": max(blo, olo) <= min(bhi, ohi),
            "derivative_intervals_overlap": max(dlo, odlo) <= min(dhi, odhi),
            "returned_boundary_width": float(bhi - blo),
            "oracle_boundary_width": float(ohi - olo),
            "returned_derivative_width": float(dhi - dlo),
            "oracle_derivative_width": float(odhi - odlo),
            "derivative_midpoint_accuracy_claimed": False}


def controls(protocol):
    base = {"drift": .1, "diffusion": .5, "discount": .8, "refractory": .4,
            "reset_level": 1., "reward_slope": 1.2, "event_cost": .15}
    common = {**protocol["solver"], "precisions": tuple(protocol["solver"]["precisions"])}
    return [
        {"case": "boundary_beyond_binary64", "physics": {**base, "drift": sys.float_info.max,
          "discount": 1., "refractory": 10.}, "center": -sys.float_info.max, "options": common},
        {"case": "unattainable_absolute_tolerance", "physics": base, "center": .2,
         "options": {**common, "absolute_tolerance": math.ulp(0.), "relative_tolerance": 0.}},
        {"case": "insufficient_geometry_precision", "physics": {**base, "refractory": 1e-300},
         "center": .2, "options": {**common, "precisions": (24,)}}
    ]


def worker(args):
    global solver, independent
    output = Path(args.output).resolve()
    output.mkdir(parents=True, exist_ok=False)
    protocol = json.loads((HERE / "QUALIFICATION_PROTOCOL.json").read_text())
    freeze = freeze_sources(args.published_commit, output, protocol)
    if protocol != json.loads((output / "sources/QUALIFICATION_PROTOCOL.json").read_text()):
        raise RuntimeError("Protocol changed while source snapshots were captured")
    def load_snapshot(label, filename):
        spec = importlib.util.spec_from_file_location(label, output / "sources" / filename)
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        return module
    solver = load_snapshot("_qualification_frozen_solver", "enclosed_boundary.py")
    independent = load_snapshot("_qualification_frozen_oracle", "qualification_oracle.py")
    if mpmath.__version__ != protocol["oracle"]["mpmath_version"]:
        raise RuntimeError("Observed mpmath version differs from the frozen protocol")
    construction_started = time.perf_counter()
    configs = configurations(protocol)
    inputs = []
    for config in configs:
        for center in independent.centers(config["physics"]):
            inputs.append({"index": len(inputs), **config, **center})
    if len(inputs) != protocol["point_count"]:
        raise RuntimeError("Frozen physical point count disagrees with generated inputs")
    input_seconds = time.perf_counter() - construction_started
    write_json(output / "INPUTS.json", inputs)
    records = []
    scientific_started = time.perf_counter()
    options = {**protocol["solver"], "precisions": tuple(protocol["solver"]["precisions"])}
    with (output / "POINTS.jsonl").open("x") as stream:
        for item in inputs:
            point_started = time.perf_counter()
            record = {"index": item["index"], "input": item}
            before = time.perf_counter()
            try:
                record["oracle"] = independent.enclose(item["physics"], item["center"])
                record["oracle_status"] = "completed"
            except Exception as error:
                record.update({"oracle_status": "failed", "oracle_error": type(error).__name__ + ": " + str(error)})
            record["oracle_wall_seconds"] = time.perf_counter() - before
            before = time.perf_counter()
            try:
                record["result"] = solver.boundary_map(item["physics"], item["center"], **options)
                record["solver_status"] = "accepted"
            except solver.PrecisionUnavailable as error:
                record.update({"solver_status": "rejected", "solver_error": str(error)})
            except Exception as error:
                record.update({"solver_status": "unexpected_error", "solver_error": type(error).__name__ + ": " + str(error)})
            record["solver_wall_seconds"] = time.perf_counter() - before
            before = time.perf_counter()
            if record["solver_status"] == "accepted" and record["oracle_status"] == "completed":
                try:
                    record["comparison"] = compare(record["result"], record["oracle"], protocol)
                except Exception as error:
                    record["comparison"] = {"passed": False, "unexpected_error": type(error).__name__ + ": " + str(error)}
            record["comparison_wall_seconds"] = time.perf_counter() - before
            record["point_wall_before_persistence_seconds"] = time.perf_counter() - point_started
            stream.write(json.dumps(record, allow_nan=False) + "\n")
            stream.flush()
            records.append(record)
            if (item["index"] + 1) % 64 == 0:
                print(json.dumps({"completed": item["index"] + 1, "total": len(inputs)}), flush=True)
    science_seconds = time.perf_counter() - scientific_started
    negative = []
    for item in controls(protocol):
        before = time.perf_counter()
        record = {"input": item}
        try:
            record["unexpected_return"] = solver.boundary_map(item["physics"], item["center"], **item["options"])
            record["expected_rejection"] = False
        except solver.PrecisionUnavailable as error:
            record.update({"expected_rejection": True, "error": str(error)})
        except Exception as error:
            record.update({"expected_rejection": False, "unexpected_error": type(error).__name__ + ": " + str(error)})
        record["wall_seconds"] = time.perf_counter() - before
        negative.append(record)
    write_json(output / "NEGATIVE_CONTROLS.json", negative)
    unchanged = all(hashlib.sha256((REPO / item["path"]).read_bytes()).hexdigest() == item["sha256"]
                    for item in freeze["sources"])
    accepted = [r for r in records if r["solver_status"] == "accepted"]
    passed = [r for r in accepted if r.get("comparison", {}).get("passed", False)]
    unique_inputs = {json.dumps(r["input"]["physics"], sort_keys=True) + r["input"]["center_hex"] for r in records}
    summary = {"schema": "hcsn.qvi-enclosure-qualification.results.v1", "published_commit": args.published_commit,
               "physical_configurations": len(configs), "physical_point_count": len(records),
               "unique_physical_inputs": len(unique_inputs), "seed": protocol["seed"],
               "accepted": len(accepted), "accepted_comparisons_passed": len(passed),
               "solver_rejections": [r["index"] for r in records if r["solver_status"] == "rejected"],
               "solver_errors": [r["index"] for r in records if r["solver_status"] == "unexpected_error"],
               "oracle_errors": [r["index"] for r in records if r["oracle_status"] != "completed"],
               "comparison_failures": [r["index"] for r in accepted if not r.get("comparison", {}).get("passed", False)],
               "all_negative_controls_rejected": all(r["expected_rejection"] for r in negative),
               "sources_unchanged": unchanged, "full_coverage": len(accepted) == protocol["point_count"],
               "accepted_result_correctness": len(passed) == len(accepted),
               "solver_wall_seconds_sum": sum(r["solver_wall_seconds"] for r in records),
               "oracle_wall_seconds_sum": sum(r["oracle_wall_seconds"] for r in records),
               "comparison_wall_seconds_sum": sum(r["comparison_wall_seconds"] for r in records),
               "input_construction_wall_seconds": input_seconds, "scientific_loop_wall_seconds": science_seconds,
               "negative_control_wall_seconds_sum": sum(r["wall_seconds"] for r in negative),
               "precision_histogram": {str(p): sum(r["result"]["precision_digits"] == p for r in accepted) for p in protocol["solver"]["precisions"]},
               "regime_histogram": {s: sum(r["result"]["regime"] == s for r in accepted) for s in ("positive_gap", "immediate_cycle", "seam_enclosed")},
               "maximum_recorded_derivative_width": max((r.get("comparison", {}).get("returned_derivative_width", 0.) for r in accepted), default=0.),
               "worker_wall_before_summary_seconds": time.perf_counter() - PROGRAM_STARTED,
               "peak_rss": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
               "peak_rss_unit": "KiB on Linux; bytes on macOS",
               "scope": protocol["purpose"]}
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
    with (output / "stdout.txt").open("xb") as stdout, (output / "stderr.txt").open("xb") as stderr:
        completed = subprocess.run(command, cwd=REPO, stdout=stdout, stderr=stderr, check=False)
    receipt = {"schema": "hcsn.qvi-enclosure-qualification.execution.v1", "returncode": completed.returncode,
               "published_commit": args.published_commit, "process_wall_seconds": time.perf_counter() - before,
               "controller_wall_before_receipt_seconds": time.perf_counter() - PROGRAM_STARTED,
               "python": sys.version, "platform": platform.platform(),
               "command": [Path(command[0]).name, "run_qualification.py", "--worker", "--published-commit", args.published_commit, "--output", "raw"]}
    write_json(output / "EXECUTION.json", receipt)
    print(json.dumps(receipt), flush=True)
    return completed.returncode


if __name__ == "__main__":
    raise SystemExit(main())
