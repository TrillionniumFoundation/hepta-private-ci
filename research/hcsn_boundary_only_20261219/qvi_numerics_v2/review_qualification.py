"""Exact-rational arithmetic audit of the already completed Colab v2 artifact.

No solver, oracle, random generator, optimizer or cloud API is invoked. The
original 512 inputs and all controls remain intact. Oracle correctness remains
conditional on its documented interval arithmetic contract and frozen source.
"""

import argparse
from collections import Counter
from fractions import Fraction
import hashlib
import json
import math
from pathlib import Path
import platform
import subprocess
import sys
import tarfile
import time


EXPECTED_ARCHIVE = "40cd1abbd9550ee323be41b4d8b4925fbe6b47db3368492b81a7699ec260471c"
EXPECTED_COMMIT = "33f2b4e4fd60d743b1edbbc80e9ffa00056f7f1b"


def sha(data):
    return hashlib.sha256(data).hexdigest()


def write_json(path, value):
    with path.open("x") as stream:
        json.dump(value, stream, indent=2, allow_nan=False)
        stream.write("\n")


def records(directory):
    return {str(p.relative_to(directory)): p.read_bytes()
            for p in sorted(directory.rglob("*")) if p.is_file()}


def identity(data):
    return [{"path": k, "bytes": len(v), "sha256": sha(v)} for k, v in sorted(data.items())]


def interval(value):
    lo, hi = map(Fraction, value)
    if lo > hi:
        raise ValueError("Unordered interval in raw artifact")
    return lo, hi


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--original-directory", required=True, type=Path)
    parser.add_argument("--archive", required=True, type=Path)
    parser.add_argument("--repo", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    started = time.perf_counter()
    args.output.mkdir(parents=True, exist_ok=False)
    (args.output / "review_source.py").write_bytes(Path(__file__).read_bytes())
    raw_bytes = records(args.original_directory)
    archive_bytes = args.archive.read_bytes()
    checks, points = [], []

    def check(name, result, **details):
        checks.append({"name": name, "passed": bool(result), **details})

    def get(name):
        return json.loads(raw_bytes[name])

    check("archive_identity", sha(archive_bytes) == EXPECTED_ARCHIVE and len(archive_bytes) == 1016938)
    with tarfile.open(args.archive, "r:gz") as archive:
        members = archive.getmembers()
        files = [m for m in members if m.isfile()]
        check("archive_regular_files_and_directories_only", all(m.isfile() or m.isdir() for m in members))
        check("archive_unique_file_members", len(files) == len({m.name for m in files}))
        check("archive_file_membership", {m.name for m in files} == set(raw_bytes))
        for member in files:
            check("archive_bytes:" + member.name, archive.extractfile(member).read() == raw_bytes[member.name])
    check("outer_manifest", sorted(get("FILES.json"), key=lambda x: x["path"]) ==
          identity({k: v for k, v in raw_bytes.items() if k != "FILES.json"}))
    raw = {k.removeprefix("output/raw/"): v for k, v in raw_bytes.items() if k.startswith("output/raw/")}
    check("inner_manifest", sorted(json.loads(raw["FILES.json"]), key=lambda x: x["path"]) ==
          identity({k: v for k, v in raw.items() if k != "FILES.json"}))
    freeze, summary = json.loads(raw["SOURCE_FREEZE.json"]), json.loads(raw["SUMMARY.json"])
    protocol = json.loads(raw["sources/QUALIFICATION_PROTOCOL.json"])
    published = get("published_source_manifest.json")
    controller, execution = get("controller_receipt.json"), get("output/EXECUTION.json")
    capsule = get("capsule_identity.json")
    check("capsule_bytes_identity", sha(raw_bytes["source_objects.pack"]) == capsule["sha256"])
    check("capsule_commit_in_inventory", EXPECTED_COMMIT in capsule["objects"])
    check("freeze_commit", freeze["published_commit"] == summary["published_commit"] == EXPECTED_COMMIT)
    check("controller_commit_and_exit", controller["source_commit"] == execution["published_commit"] == EXPECTED_COMMIT
          and controller["science_exit_code"] == execution["returncode"] == 0)
    check("source_frozen_before_generation_record", freeze["frozen_before_input_generation"] is True)
    check("mpmath_version_record", freeze["mpmath"] == protocol["oracle"]["mpmath_version"] == "1.3.0")
    check("four_source_snapshots", len(freeze["sources"]) == 4)
    check("published_manifest_matches_freeze", published == {"source_commit": EXPECTED_COMMIT,
          "files": {source["path"]: source["sha256"] for source in freeze["sources"]}})
    for source in freeze["sources"]:
        data = raw[source["snapshot"]]
        committed = subprocess.run(["git", "show", EXPECTED_COMMIT + ":" + source["path"]],
                                   cwd=args.repo, capture_output=True, check=True).stdout
        check("published_snapshot:" + source["path"], data == committed and sha(data) == source["sha256"]
              and len(data) == source["bytes"])
    check("summary_hash_in_controller", sha(raw["SUMMARY.json"]) == controller["summary_sha256"])
    check("sources_unchanged_record", summary["sources_unchanged"] and controller["sources_unchanged"])
    if not all(c["passed"] for c in checks):
        write_json(args.output / "IDENTITY_FAILURE.json", {"checks": checks})
        raise ValueError("Original identity checks failed")
    inputs = json.loads(raw["INPUTS.json"])
    entries = [json.loads(line) for line in raw["POINTS.jsonl"].splitlines()]
    negative = json.loads(raw["NEGATIVE_CONTROLS.json"])
    check("complete_input_and_result_order", len(inputs) == len(entries) == protocol["point_count"] == 512
          and [r["index"] for r in entries] == list(range(512))
          and [r["input"] for r in entries] == inputs)
    configurations = {}
    for item in inputs:
        configurations.setdefault(item["configuration_index"], []).append(item)
    check("all_64_configurations", sorted(configurations) == list(range(64)))
    for index, items in configurations.items():
        check("case_coverage:" + str(index), [x["case"] for x in items] == protocol["center_cases"]
              and all(x["physics"] == items[0]["physics"] and x["kind"] == items[0]["kind"] for x in items))
        check("seam_neighbor_inputs:" + str(index), items[1]["center"] == math.nextafter(items[0]["center"], -math.inf)
              and items[2]["center"] == math.nextafter(items[0]["center"], math.inf))
    check("fixed_and_seeded_configuration_counts", sum(items[0]["kind"] == "fixed_anchor" for items in configurations.values()) == 16
          and sum(items[0]["kind"] == "seeded_logrange" for items in configurations.values()) == 48)
    unique = {json.dumps({"physics": x["physics"], "center": x["center"]}, sort_keys=True) for x in inputs}
    check("unique_inputs_record", len(unique) == summary["unique_physical_inputs"])
    widths, iteration_count = [], 0
    for entry in entries:
        i, item = entry["index"], entry["input"]
        check("accepted_with_oracle:" + str(i), entry["solver_status"] == "accepted" and entry["oracle_status"] == "completed")
        check("binary64_center_identity:" + str(i), item["center"].hex() == item["center_hex"])
        result, oracle = entry["result"], entry["oracle"]
        lo, hi = interval(result["boundary_interval"])
        olo, ohi = interval(oracle["boundary_interval"])
        dlo, dhi = interval(result["center_derivative_interval"])
        odlo, odhi = interval(oracle["derivative_interval"])
        point = Fraction.from_float(result["boundary"])
        actual_allowed = Fraction.from_float(protocol["solver"]["absolute_tolerance"]) + abs(point)*Fraction.from_float(protocol["solver"]["relative_tolerance"])
        radius, allowed = Fraction(result["absolute_error_upper"]), Fraction(result["requested_error_lower"])
        point250 = Fraction(oracle["point250"]["boundary"])
        scale = max(Fraction(1), abs(point250))
        bwidth = hi - lo
        dwidth = dhi - dlo
        point_difference = abs(Fraction(oracle["point160"]["boundary"]) - point250)
        independent = {
            "returned_point_error_accounted": max(abs(lo-point), abs(hi-point)) <= radius <= allowed <= actual_allowed,
            "oracle_boundary_enclosure_contained": lo <= olo <= ohi <= hi,
            "oracle_derivative_enclosure_contained": dlo <= odlo <= odhi <= dhi,
            "oracle_boundary_width_qualified": 0 <= ohi-olo <= Fraction(protocol["oracle"]["maximum_boundary_interval_width_per_unit_scale"])*scale,
            "point160_and_point250_agree": point_difference <= Fraction(protocol["oracle"]["maximum_two_precision_point_difference_per_unit_scale"])*scale,
            "derivative_physical_range": 0 < dlo <= dhi <= 1,
        }
        check("exact_rational_comparison:" + str(i), all(independent.values()), results=independent)
        check("recorded_comparison_flags:" + str(i), entry["comparison"]["checks"] == independent and entry["comparison"]["passed"] is True)
        check("recorded_widths:" + str(i), entry["comparison"]["returned_boundary_width"] == float(bwidth)
              and entry["comparison"]["returned_derivative_width"] == float(dwidth)
              and entry["comparison"]["oracle_boundary_width"] == float(ohi-olo)
              and entry["comparison"]["oracle_derivative_width"] == float(odhi-odlo))
        check("not_a_midpoint_gradient_gate:" + str(i), entry["comparison"]["derivative_midpoint_accuracy_claimed"] is False)
        zlo, zhi = interval(result["root_interval"])
        ilo, ihi = interval(result["initial_root_interval"])
        llo, lhi = interval(result["lambda_interval"])
        elo, ehi = interval(result["epsilon_interval"])
        check("positive_geometry_and_nested_root:" + str(i), 0 < llo <= lhi and 0 < elo <= ehi <= 1 and ilo <= zlo <= zhi <= ihi)
        quotients = [z/lam for z in (zlo, zhi) for lam in (llo, lhi)]
        reset = Fraction.from_float(item["physics"]["reset_level"])
        check("boundary_interval_from_root_and_lambda:" + str(i), lo <= reset-max(quotients) and hi >= reset-min(quotients))
        check("precision_attempt_record:" + str(i), result["precision_digits"] == 64
              and result["attempts"] == [{"precision": 64, "accepted": True}]
              and 0 <= result["root_iterations"] <= protocol["solver"]["max_iterations"])
        check("point_timings:" + str(i), 0 <= result["wall_seconds"] <= entry["solver_wall_seconds"]
              and 0 <= sum(entry[k] for k in ("solver_wall_seconds", "oracle_wall_seconds", "comparison_wall_seconds"))
              <= entry["point_wall_before_persistence_seconds"])
        iteration_count += result["root_iterations"]
        widths.append((dwidth, i))
        midpoint = (dlo+dhi)/2
        midpoint_error_lower = max(Fraction(0), odlo-midpoint, midpoint-odhi)
        midpoint_error_float_lower = float(midpoint_error_lower)
        if Fraction.from_float(midpoint_error_float_lower) > midpoint_error_lower:
            midpoint_error_float_lower = math.nextafter(midpoint_error_float_lower, -math.inf)
        points.append({"index": i, "configuration_index": item["configuration_index"], "case": item["case"],
                       "comparison_passed": all(independent.values()),
                       "derivative_width_exact_fraction": str(dwidth), "derivative_width": float(dwidth),
                       "hypothetical_derivative_midpoint_error_lower_bound_exact": str(midpoint_error_lower),
                       "hypothetical_derivative_midpoint_error_lower_bound": midpoint_error_float_lower,
                       "hypothetical_derivative_midpoint_accuracy_is_not_qualified": True})
    regime = Counter(r["result"]["regime"] for r in entries)
    precision = Counter(str(r["result"]["precision_digits"]) for r in entries)
    check("regime_histogram", {k: regime[k] for k in summary["regime_histogram"]} == summary["regime_histogram"])
    check("precision_histogram", {k: precision[k] for k in summary["precision_histogram"]} == summary["precision_histogram"])
    check("maximum_derivative_width", float(max(widths)[0]) == summary["maximum_recorded_derivative_width"])
    for key in ("solver", "oracle", "comparison"):
        check("summed_" + key + "_time", sum(r[key+"_wall_seconds"] for r in entries) == summary[key+"_wall_seconds_sum"])
    check("negative_control_count_and_order", [r["input"]["case"] for r in negative] ==
          ["boundary_beyond_binary64", "unattainable_absolute_tolerance", "insufficient_geometry_precision"])
    check("negative_control_expected_rejections", len(negative) == 3 and all(r["expected_rejection"] is True and "error" in r and "result" not in r for r in negative))
    check("negative_control_total_time", sum(r["wall_seconds"] for r in negative) == summary["negative_control_wall_seconds_sum"])
    check("full_timing_nesting", summary["input_construction_wall_seconds"] + summary["scientific_loop_wall_seconds"] +
          summary["negative_control_wall_seconds_sum"] <= summary["worker_wall_before_summary_seconds"] <=
          execution["process_wall_seconds"] <= controller["science_subprocess_seconds"] <= controller["wall_before_archive_seconds"])
    check("no_discarded_errors", all(summary[k] == [] for k in ("solver_rejections", "solver_errors", "oracle_errors", "comparison_failures")))
    check("summary_gates", summary["accepted"] == summary["accepted_comparisons_passed"] == summary["physical_point_count"] == 512
          and all(summary[k] is True for k in ("full_coverage", "accepted_result_correctness", "overall_passed", "all_negative_controls_rejected")))
    check("original_bytes_unchanged", raw_bytes == records(args.original_directory) and sha(args.archive.read_bytes()) == EXPECTED_ARCHIVE)
    report = {"schema": "hcsn.qvi-enclosure-qualification.raw-review.v1", "passed": all(c["passed"] for c in checks),
              "checks": checks, "check_count": len(checks), "point_reviews": points,
              "source_commit": EXPECTED_COMMIT, "original_archive_sha256": EXPECTED_ARCHIVE,
              "original_archive_bytes": len(archive_bytes), "review_source_sha256": sha(Path(__file__).read_bytes()),
              "accepted_physical_points": len(entries), "negative_controls_retained": len(negative),
              "successful_scalar_root_iterations_sum": iteration_count,
              "failed_control_internal_iterations": "Not recorded by the original solver failure path; not reconstructed or invented",
              "maximum_derivative_width": float(max(widths)[0]), "widest_derivative_point_index": max(widths)[1],
              "derivative_width_counts_over_threshold": {label: sum(w > Fraction(label) for w, _ in widths)
                                                       for label in ("1e-12", "1e-6", "0.01", "0.1", "0.5")},
              "regime_histogram": dict(regime), "precision_histogram": dict(precision),
              "recorded_timings": {"worker": summary["worker_wall_before_summary_seconds"],
                                   "worker_process": execution["process_wall_seconds"],
                                   "science_subprocess": controller["science_subprocess_seconds"],
                                   "controller_before_archive": controller["wall_before_archive_seconds"]},
              "scope": "Exact Fraction audit of all saved endpoints, errors, comparisons, inputs, identities and counters. No numerical qualification point or oracle result regenerated.",
              "critical_limit": "Boundary-error coverage passed; derivative containment passed but widths can approach one. No accurate BP gradient or derivative-midpoint qualification is established by v2.",
              "trust_basis": "Source-level interval arithmetic proof and Python Decimal/mpmath iv contracts, including mpmath iv experimental status. Raw arithmetic audit does not independently reprove transcendental enclosures or authenticate the cloud provider.",
              "review_environment": {"python": sys.version, "platform": platform.platform()},
              "review_wall_seconds_before_report": time.perf_counter()-started}
    write_json(args.output / "ROOT_QUALIFICATION_REVIEW.json", report)
    write_json(args.output / "REVIEW_FILES.json", identity(records(args.output)))
    print(json.dumps({"passed": report["passed"], "checks": len(checks), "points": len(entries),
                      "max_derivative_width": report["maximum_derivative_width"],
                      "review_wall_seconds": time.perf_counter()-started}), flush=True)
    return 0 if report["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
