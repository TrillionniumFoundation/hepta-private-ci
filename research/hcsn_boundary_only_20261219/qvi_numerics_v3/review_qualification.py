"""Independent exact-rational audit of retained results; no solver or oracle execution."""

import argparse
from collections import Counter, defaultdict
from fractions import Fraction
import hashlib
import json
import math
from pathlib import Path
import shutil
import sys
import time


def read(path):
    return json.loads(path.read_text())


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("raw", type=Path, help="Extracted cloud archive root")
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=False)
    shutil.copyfile(__file__, args.output / "review_source.py")
    started = time.perf_counter()
    raw = args.raw / "output/raw"
    checks = []

    def check(label, value, detail=None):
        checks.append({"label": label, "passed": bool(value), "detail": detail})

    for root in (args.raw, raw):
        inventory = read(root / "FILES.json")
        for entry in inventory:
            relative = Path(entry["path"])
            if relative.is_absolute() or ".." in relative.parts:
                raise ValueError("Invalid inventory path")
            data = (root / relative).read_bytes()
            check("file_identity:" + str(root.relative_to(args.raw)) + ":" + str(relative),
                  len(data) == entry["bytes"] and hashlib.sha256(data).hexdigest() == entry["sha256"])
    freeze = read(raw / "SOURCE_FREEZE.json")
    manifest = read(args.raw / "published_source_manifest.json")
    check("published_source_identity", freeze["published_commit"] == manifest["source_commit"] ==
          "8c3273c1cf8a9f78c328787923abe30bad24d1b5" and len(freeze["sources"]) == 6)
    for row in freeze["sources"]:
        check("source_manifest:" + row["path"], hashlib.sha256((raw / row["snapshot"]).read_bytes()).hexdigest()
              == row["sha256"] == manifest["files"][row["path"]])
    protocol = read(raw / "sources/research/hcsn_boundary_only_20261219/qvi_numerics_v3/QUALIFICATION_PROTOCOL.json")
    points = [json.loads(line) for line in (raw / "POINTS.jsonl").read_text().splitlines()]
    inputs = read(raw / "INPUTS.json")
    summary = read(raw / "SUMMARY.json")
    negative = read(raw / "NEGATIVE_CONTROLS.json")
    check("all_frozen_points_present", len(points) == len(inputs) == protocol["point_count"] == 512)
    check("point_indices_and_original_inputs", all(row["index"] == i and row["input"] == inputs[i]
                                                for i, row in enumerate(points)))
    groups = defaultdict(list)
    ratios, widths, iterations, extra = [], [], 0, 0
    for row in points:
        i, r, o = row["index"], row["result"], row["oracle"]
        key = json.dumps({"physics": row["input"]["physics"], "center": row["input"]["center"]}, sort_keys=True)
        groups[key].append(i)
        check(f"accepted_status:{i}", row["solver_status"] == "accepted" and row["oracle_status"] == "completed")
        for label, value_key, interval_key, oracle_key, error_key, allowance_key, at, rt in [
            ("B", "boundary", "boundary_interval", "boundary_interval", "absolute_error_upper", "requested_error_lower",
             protocol["solver"]["absolute_tolerance"], protocol["solver"]["relative_tolerance"]),
            ("D", "center_derivative", "center_derivative_interval", "derivative_interval", "derivative_absolute_error_upper", "derivative_requested_error_lower",
             protocol["solver"]["derivative_absolute_tolerance"], protocol["solver"]["derivative_relative_tolerance"]),
        ]:
            lo, hi = map(Fraction, r[interval_key])
            ol, oh = map(Fraction, o[oracle_key])
            point = Fraction.from_float(r[value_key])
            error, allowance = Fraction(r[error_key]), Fraction(r[allowance_key])
            budget = Fraction.from_float(at) + abs(point) * Fraction.from_float(rt)
            check(f"{label}_entire_oracle_enclosed:{i}", lo <= ol <= oh <= hi)
            check(f"{label}_point_and_roundoff_budget:{i}", max(abs(point - lo), abs(point - hi)) <= error <= allowance <= budget)
        dl, dh = map(Fraction, r["center_derivative_interval"])
        ratio = Fraction(r["derivative_absolute_error_upper"]) / dl
        ratios.append(ratio)
        widths.append(dh - dl)
        check(f"D_physical_range_and_relative_bound:{i}", 0 < dl <= dh <= 1 and
              ratio <= Fraction(protocol["maximum_rigorous_derivative_relative_error"]))
        blo, bhi = map(Fraction, o["boundary_interval"])
        scale = max(Fraction(1), abs(Fraction(o["point250"]["boundary"])))
        check(f"independent_oracle_resolution:{i}", 0 <= bhi - blo <=
              Fraction(protocol["oracle"]["maximum_boundary_interval_width_per_unit_scale"]) * scale and
              Fraction(o["two_precision_relative_to_unit_scale"]) <=
              Fraction(protocol["oracle"]["maximum_two_precision_point_difference_per_unit_scale"]))
        first, total = r["boundary_first_accepted_iteration"], r["root_iterations"]
        check(f"iteration_accounting:{i}", 0 <= first <= total <= protocol["solver"]["max_iterations"])
        iterations += total
        extra += total - first
        check(f"recorded_result_flags:{i}", r["within_requested_tolerance"] is True and
              r["derivative_within_requested_tolerance"] is True and row["comparison"]["passed"] is True)
    check("distinct_input_count", len(groups) == summary["unique_physical_inputs"])
    check("successful_iteration_totals", iterations == summary["successful_scalar_root_iterations_sum"] and
          extra == summary["extra_iterations_after_boundary_accuracy_sum"])
    check("maximum_relative_error_exact", max(ratios) == Fraction(summary["maximum_rigorous_derivative_relative_error_exact"]))
    check("four_negative_controls_retained", len(negative) == 4 and len({row["input"]["case"] for row in negative}) == 4)
    for row in negative:
        check("negative:" + row["input"]["case"], row["expected_rejection"] is True and
              "unexpected_result" not in row and "unexpected_error" not in row and bool(row["error"]))
    for kind in ("solver", "oracle", "comparison"):
        total = sum(row[kind + "_wall_seconds"] for row in points)
        check("cost_sum:" + kind, math.isclose(total, summary[kind + "_wall_seconds_sum"], rel_tol=1e-14, abs_tol=1e-14))
    check("negative_cost_sum", math.isclose(sum(row["wall_seconds"] for row in negative),
          summary["negative_control_wall_seconds_sum"], rel_tol=1e-14, abs_tol=1e-14))
    check("precision_and_regime_counts", {str(k): v for k, v in Counter(row["result"]["precision_digits"] for row in points).items()}
          == {k: v for k, v in summary["precision_histogram"].items() if v} and
          dict(Counter(row["result"]["regime"] for row in points)) == summary["regime_histogram"])
    check("overall_recorded_pass", summary["overall_passed"] is True and summary["accepted"] == summary["accepted_comparisons_passed"] == 512)
    report = {"schema": "hcsn.qvi-joint-qualification.independent-review.v1",
              "passed": all(row["passed"] for row in checks), "checks_passed": sum(row["passed"] for row in checks),
              "checks_total": len(checks), "point_count": len(points), "unique_inputs": len(groups),
              "duplicate_labeled_inputs": [indices for indices in groups.values() if len(indices) > 1],
              "max_derivative_relative_error_upper_exact": str(max(ratios)),
              "max_derivative_relative_error_upper_display": float(max(ratios)),
              "max_derivative_interval_width_display": float(max(widths)),
              "successful_root_iterations": iterations, "extra_iterations_after_boundary_accuracy": extra,
              "review_seconds_before_persistence": time.perf_counter() - started,
              "new_solver_calls": 0, "new_oracle_calls": 0, "new_physical_inputs": 0,
              "python": sys.version, "checks": checks,
              "scope": "Exact-rational checks of retained arithmetic contracts and original identities. Conditional oracle/Decimal assumptions remain; no independent repeat of exp or a dynamic-gradient theorem."}
    (args.output / "REVIEW.json").write_text(json.dumps(report, indent=2) + "\n")
    print(json.dumps({k: v for k, v in report.items() if k != "checks"}, indent=2))
    return 0 if report["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
