"""Summarize every retained attempt; exact rational accuracy/MSE gate comparisons."""

import argparse
from fractions import Fraction
import json
from pathlib import Path
import statistics

from run_supplement import ARMS, HERE, read, save_once, sha, sources, verify_bindings, verify_original


def accuracy(score):
    if not 0 <= score["correct"] <= score["rows"] or score["rows"] <= 0:
        raise RuntimeError("Invalid native classification counts")
    return Fraction(score["correct"], score["rows"])


def mse_difference(left, right):
    baseline = Fraction(int(left["squared_error_q48"]), left["rows"])
    candidate = Fraction(int(right["squared_error_q48"]), right["rows"])
    if baseline == 0:
        return Fraction(0) if candidate == 0 else None
    return abs(candidate - baseline) / baseline


def verify_attempt(out, row, frozen):
    directory = out / row["directory"]
    if read(directory / "child-cost.json") != row or row["binary_sha256"] != frozen["binary_sha256"]:
        raise RuntimeError("Child ledger/ELF identity differs")
    names = {"stdout.log": "stdout.log_sha256", "stderr.log": "stderr.log_sha256",
             "result.json": "result_sha256", "artifact.json": "artifact_sha256"}
    for name, key in names.items():
        path = directory / name
        if path.exists() != (key in row) or (path.exists() and sha(path) != row[key]):
            raise RuntimeError(f"Retained child bytes changed: {path}")
    if "result_sha256" in row and "result_parse_error" not in row:
        result = read(directory / "result.json")
        if result.get("qualified", False) != row.get("qualified", False) or result.get("head_digest") != row.get("head_digest"):
            raise RuntimeError("Native result differs from its child record")
        if row["exit_code"] == 0 and row.get("qualified"):
            original_data = next(entry for entry in read(HERE / "PROTOCOL.json")["original_input_files"] if entry["path"] == "frozen_rows.json")
            expected_artifact = row["input_artifact_sha256"] if row["mode"] == "eval" else row.get("artifact_sha256")
            if result.get("source_digest") != original_data["sha256"] or result.get("artifact_digest") != expected_artifact:
                raise RuntimeError("Successful child has inconsistent input or artifact identity")


def cost(rows):
    cpu = [row["cpu_seconds"] for row in rows]
    wall = [row["wall_ns"] / 1e9 for row in rows]
    return {"attempts": len(rows), "failed_attempts": sum(row["exit_code"] != 0 for row in rows),
        "missing_cpu_receipts": sum(value is None for value in cpu),
        "sum_recorded_child_cpu_seconds": sum(value for value in cpu if value is not None),
        "sum_complete_child_wall_seconds": sum(wall)}


def summary(args):
    out = args.out
    protocol = read(HERE / "PROTOCOL.json")
    verify_original(args.original, protocol)
    verify_bindings(out)
    frozen = read(out / "NATIVE_SOURCE.json")
    selection = read(out / "SELECTION.json")
    if (frozen["protocol_sha256"] != sha(HERE / "PROTOCOL.json")
            or selection["binary_sha256"] != frozen["binary_sha256"] or sources() != frozen["sources"]):
        raise RuntimeError("Protocol or selected ELF identity differs")
    attempts = [json.loads(line) for line in (out / "ALL_ATTEMPTS.jsonl").read_text().splitlines()]
    if len({row["directory"] for row in attempts}) != len(attempts):
        raise RuntimeError("Duplicate attempt; no retries are part of this protocol")
    for row in attempts:
        verify_attempt(out, row, frozen)
    qualified_attempts = read(out / "QUALIFICATION.json")
    if attempts[:len(qualified_attempts)] != qualified_attempts:
        raise RuntimeError("Qualification is not the exact prefix of the attempts ledger")
    by_directory = {row["directory"]: row for row in attempts}
    for mode in ARMS:
        if selection["entries"][mode] != by_directory[f"qualification/{mode}"]:
            raise RuntimeError("Frozen selection differs from its actual child")
    def successful(directory):
        row = by_directory.get(directory)
        return bool(row and row["exit_code"] == 0 and row.get("qualified"))
    parent_path = out / "qualification/parent-evaluation/result.json"
    parent = read(parent_path) if successful("qualification/parent-evaluation") else None
    qualification = {}
    evaluation = {}
    for mode in ARMS:
        fit = out / "qualification" / mode / "result.json"
        scored = out / "qualification" / f"{mode}-evaluation" / "result.json"
        qualification[mode] = read(fit) if successful(f"qualification/{mode}") else None
        evaluation[mode] = read(scored) if successful(f"qualification/{mode}-evaluation") else None
        if evaluation[mode] is not None:
            if (evaluation[mode]["head_digest"] != selection["entries"][mode]["head_digest"]
                    or evaluation[mode]["artifact_digest"] != selection["entries"][mode]["artifact_sha256"]):
                raise RuntimeError("Evaluation did not consume the selected candidate")
    gates = {}
    for mode in ARMS:
        fit, score = qualification[mode], evaluation[mode]
        gates[mode] = {"qualified": bool(fit and fit.get("qualified")),
                       "heldout_at_least_80_percent": bool(score and "heldout" in score and accuracy(score["heldout"]) >= Fraction(4, 5)),
                       "retention_drop_at_most_5pp": bool(parent and score and "retention" in score and "retention" in parent and accuracy(parent["retention"]) - accuracy(score["retention"]) <= Fraction(1, 20))}
    pairs = {}
    for mode in ["cg", "pcg"]:
        pair = {"ridge_qualified": all(gates["ridge"].values()), "iterative_qualified": all(gates[mode].values())}
        for split in ["heldout", "retention"]:
            left, right = evaluation["ridge"], evaluation[mode]
            if left and right and split in left and split in right:
                difference = mse_difference(left[split], right[split])
                pair[f"{split}_accuracy_within_1pp"] = abs(accuracy(left[split]) - accuracy(right[split])) <= Fraction(1, 100)
                pair[f"{split}_mse_within_1_percent"] = difference is not None and difference <= Fraction(1, 100)
            else:
                pair[f"{split}_accuracy_within_1pp"] = False
                pair[f"{split}_mse_within_1_percent"] = False
        pairs[mode] = pair
    report = {"schema": "hepta.public-digits.krylov-supplement.report.v1", "supplemental_not_blind": True,
        "protocol_sha256": frozen["protocol_sha256"], "binary_sha256": frozen["binary_sha256"],
        "own_quality_gates": gates, "pair_quality_gates": pairs,
        "quality_metrics": {mode: {split: {key: value for key, value in score[split].items() if key != "predictions"}
            for split in ["heldout", "retention"] if split in score} for mode, score in evaluation.items() if score},
        "all_attempts": cost(attempts),
        "cost_by_kind": {kind: cost([row for row in attempts if row["kind"] == kind]) for kind in sorted({row["kind"] for row in attempts})},
        "qualification_fit_stage_nanos": {mode: fit["stage_nanos"] for mode, fit in qualification.items() if fit},
        "qualification_algorithm": {mode: {key: value for key, value in fit["algorithm"].items() if key != "attempts"}
            for mode, fit in qualification.items() if fit},
        "quality_matched_local_cost_comparison_allowed": {"cg": False, "pcg": False},
        "timing_policy": "Nested stage_nanos are explanatory; never sum fit/search/checkpoint inclusive times with their inner stages. Complete-child CPU/wall includes all subprocess work and failures, excluding Python orchestration/hashing/journaling outside the child. RHS iteration counts are completed updates, not exact matvec operation counts; partial failed updates remain in child/fit cost. An attempt's cumulative_stage_nanos precedes its own journal write and is not the final total."}
    measurement_path = out / "MEASUREMENTS.json"
    completion_path = out / "MEASUREMENT_COMPLETE.json"
    report["measurement_complete"] = completion_path.exists()
    if measurement_path.exists() and completion_path.exists():
        completion = read(completion_path)
        if completion != {"measurements_sha256": sha(measurement_path), "sources_unchanged": True,
                "binary_unchanged": True, "original_inputs_unchanged": True}:
            raise RuntimeError("Measurement final identity checks did not succeed")
        measured = read(measurement_path)
        if attempts[len(qualified_attempts):] != measured:
            raise RuntimeError("Measurement is not the exact remaining attempts ledger")
        orders = protocol["timing"]["fixed_orders"]
        expected = [(group, position, mode) for group, order in enumerate(orders, 1) for position, mode in enumerate(order, 1)]
        if [(row["group"], row["position"], row["mode"]) for row in measured] != expected:
            raise RuntimeError("Measurement schedule differs; no success-only filtering is permitted")
        report["cost_by_arm_including_failures"] = {}
        stable = {}
        for mode in ARMS:
            rows = [row for row in measured if row["mode"] == mode]
            cpu, wall = [row["cpu_seconds"] for row in rows], [row["wall_ns"] / 1e9 for row in rows]
            report["cost_by_arm_including_failures"][mode] = {"children": len(rows), "failures": sum(row["exit_code"] != 0 for row in rows),
                "cpu_median_seconds": statistics.median(cpu) if None not in cpu else None,
                "cpu_range_seconds": [min(cpu), max(cpu)] if None not in cpu else None,
                "wall_median_seconds": statistics.median(wall), "wall_range_seconds": [min(wall), max(wall)]}
            stable[mode] = True
            for row in rows:
                path = out / row["directory"] / "result.json"
                result = read(path) if path.exists() and "result_parse_error" not in row else None
                expected_score = evaluation[mode]
                selected = selection["entries"][mode]
                same_candidate = (row.get("artifact_sha256") == selected.get("artifact_sha256")
                    and row.get("head_digest") == selected.get("head_digest") and row.get("head_digest") is not None)
                if row["matches_selection"] != same_candidate:
                    raise RuntimeError("Measurement selection match differs from actual identities")
                valid = row["exit_code"] == 0 and row.get("qualified") and same_candidate
                valid = valid and result is not None and expected_score is not None and all(split in result and split in expected_score and result[split] == expected_score[split] for split in ["heldout", "retention"])
                stable[mode] = bool(stable[mode] and valid)
        report["all_measured_candidates_reproduce_qualification"] = stable
        report["paired_complete_child_ratios_iterative_over_ridge"] = {}
        report["paired_ratio_medians"] = {}
        for mode in ["cg", "pcg"]:
            ratios = []
            for group in range(1, 8):
                rows = {row["mode"]: row for row in measured if row["group"] == group}
                ratios.append({"group": group,
                    "cpu": rows[mode]["cpu_seconds"] / rows["ridge"]["cpu_seconds"] if rows[mode]["cpu_seconds"] is not None and rows["ridge"]["cpu_seconds"] else None,
                    "wall": rows[mode]["wall_ns"] / rows["ridge"]["wall_ns"] if rows["ridge"]["wall_ns"] else None})
            report["paired_complete_child_ratios_iterative_over_ridge"][mode] = ratios
            report["paired_ratio_medians"][mode] = {key: statistics.median(row[key] for row in ratios)
                if all(row[key] is not None for row in ratios) else None for key in ["cpu", "wall"]}
            report["quality_matched_local_cost_comparison_allowed"][mode] = all(pairs[mode].values()) and stable[mode] and stable["ridge"]
    original = args.original
    prep = read(original / "preparation-measurement/child-cost.json")
    parent_cost = read(original / "qualification/parent/child-cost.json")
    report["historical_common_cost_accounting"] = {"data_preparation_cpu_seconds": prep["cpu_seconds"],
        "parent_construction_cpu_seconds": parent_cost["cpu_seconds"],
        "common_wall_seconds": (prep["wall_ns"] + parent_cost["wall_ns"]) / 1e9,
        "policy": "Old frozen measurements, separately labeled historical accounting; not new quiet-window measurements. No required ridge-reference cost for CG/PCG."}
    report["limits"] = protocol["limits"]
    save_once(out / "RESULTS.json", report)
    print(json.dumps({"own_quality_gates": gates, "pair_quality_gates": pairs,
        "quality_matched_local_cost_comparison_allowed": report.get("quality_matched_local_cost_comparison_allowed")}, indent=2))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--original", type=Path, required=True)
    summary(parser.parse_args())
