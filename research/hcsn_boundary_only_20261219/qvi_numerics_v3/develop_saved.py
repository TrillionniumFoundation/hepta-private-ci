"""Replay all already exposed v2 inputs as v3 development, never fresh qualification."""

import argparse
from fractions import Fraction
import hashlib
import importlib.util
import json
from pathlib import Path
import shutil
import sys
import time
import traceback


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--previous-points", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=False)
    source = Path(__file__).resolve().parent
    sources = [source / "boundary_and_slope.py", source / "develop_saved.py",
               source.parent / "qvi_numerics_v2/enclosed_boundary.py"]
    identity = {}
    for path in sources:
        relative = path.relative_to(source.parent)
        target = args.output / "source_snapshot" / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(path, target)
        identity[str(relative)] = hashlib.sha256(target.read_bytes()).hexdigest()
    shutil.copyfile(args.previous_points, args.output / "PREVIOUS_POINTS.jsonl")
    identity["previous_points_sha256"] = hashlib.sha256(args.previous_points.read_bytes()).hexdigest()
    (args.output / "IDENTITY.json").write_text(json.dumps(identity, indent=2) + "\n")
    path = args.output / "source_snapshot/qvi_numerics_v3/boundary_and_slope.py"
    spec = importlib.util.spec_from_file_location("slope_development_snapshot", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    points = [json.loads(line) for line in args.previous_points.read_text().splitlines()]
    started = time.perf_counter()
    records = []
    with (args.output / "RESULTS.jsonl").open("w") as output:
        for point in points:
            begin = time.perf_counter()
            record = {"index": point["index"], "input": point["input"]}
            try:
                result = module.boundary_map(point["input"]["physics"], point["input"]["center"])
                record["result"] = result
                checks = {}
                for label, value_key, interval_key, oracle_key, radius_key, allowance_key, at, rt in [
                    ("boundary", "boundary", "boundary_interval", "boundary_interval",
                     "absolute_error_upper", "requested_error_lower", 1e-12, 1e-13),
                    ("derivative", "center_derivative", "center_derivative_interval", "derivative_interval",
                     "derivative_absolute_error_upper", "derivative_requested_error_lower", 1e-30, 1e-10),
                ]:
                    lo, hi = map(Fraction, result[interval_key])
                    olo, ohi = map(Fraction, point["oracle"][oracle_key])
                    v = Fraction.from_float(result[value_key])
                    radius, allowance = Fraction(result[radius_key]), Fraction(result[allowance_key])
                    exact_budget = Fraction.from_float(at) + Fraction.from_float(rt) * abs(v)
                    checks[label + "_oracle_contained"] = lo <= olo <= ohi <= hi
                    checks[label + "_entire_interval_error_accounted"] = max(abs(v - lo), abs(v - hi)) <= radius
                    checks[label + "_reported_error_within_downward_budget"] = radius <= allowance <= exact_budget
                dlo, dhi = map(Fraction, result["center_derivative_interval"])
                relative_bound = Fraction(result["derivative_absolute_error_upper"]) / dlo
                checks["derivative_relative_bound"] = relative_bound <= Fraction.from_float(3e-10)
                checks["derivative_range"] = Fraction(0) < dlo <= dhi <= Fraction(1)
                record.update({"checks": checks, "passed": all(checks.values()),
                               "derivative_relative_error_upper": float(relative_bound),
                               "old_derivative_width": point["comparison"]["returned_derivative_width"]})
            except Exception as error:
                record.update({"passed": False, "exception": type(error).__name__,
                               "message": str(error), "traceback": traceback.format_exc()})
            record["development_seconds"] = time.perf_counter() - begin
            records.append(record)
            output.write(json.dumps(record, sort_keys=True) + "\n")
            output.flush()
    successful = [r for r in records if "result" in r]
    summary = {"scope": "Development replay of all previously exposed qualification v2 inputs; no new qualification input generated",
               "input_count": len(records), "passed_count": sum(r["passed"] for r in records),
               "passed": all(r["passed"] for r in records),
               "science_and_persistence_seconds": time.perf_counter() - started,
               "solver_seconds_sum": sum(r["result"]["wall_seconds"] for r in successful),
               "successful_root_iterations_sum": sum(r["result"]["root_iterations"] for r in successful),
               "extra_iterations_after_boundary_accept_sum": sum(r["result"]["root_iterations"] - r["result"]["boundary_first_accepted_iteration"] for r in successful),
               "max_derivative_relative_error_upper": max((r["derivative_relative_error_upper"] for r in successful), default=None),
               "old_worst_point_473": next((r for r in records if r["index"] == 473), None),
               "failed_indices": [r["index"] for r in records if not r["passed"]],
               "runtime": {"python": sys.version}, "source_identity": identity}
    (args.output / "SUMMARY.json").write_text(json.dumps(summary, indent=2) + "\n")
    print(json.dumps({k: v for k, v in summary.items() if k not in {"old_worst_point_473", "source_identity"}}, indent=2))
    return 0 if summary["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
