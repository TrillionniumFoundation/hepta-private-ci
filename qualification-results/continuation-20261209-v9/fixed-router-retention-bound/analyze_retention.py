"""Derive exact retention limits from complete, previously consumed predictions."""

import argparse
import collections
import hashlib
import json
import os
from pathlib import Path
import tarfile
import time


Q24 = 1 << 24
FROZEN_THRESHOLD = -541442
ARCHIVE_SHA256 = "87ca4efaa71e1285c924369deea242a02640d13158a6e7f162374f5859e5ac8d"
FINAL_SHA256 = "32a3c60bea10430d9dfda8897de475e582cd693e51970ec9b170de248e8e4e45"
DEVELOPMENT_SHA256 = "968bec466305c5e48353cebaaeaf7b2d771fc7e4c8e187cf438edf590d82b6e3"
FIELDS = ("old_correct", "new_correct", "old_regressions")


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def write(path, value):
    raw = (json.dumps(value, indent=2, sort_keys=True, allow_nan=False) + "\n").encode()
    with path.open("xb") as handle:
        handle.write(raw)
        handle.flush()
        os.fsync(handle.fileno())
    return {"bytes": len(raw), "sha256": digest(raw)}


def contribution(row, predicted):
    actual = row["actual"]
    old = actual < 5
    return (
        int(old and predicted == actual),
        int(not old and predicted == actual),
        int(old and row["parent"] == actual and predicted != actual),
    )


def direct_score(rows, threshold):
    counts = [0, 0, 0]
    for row in rows:
        predicted = row["child"] if row["margin"] > threshold else row["parent"]
        for column, value in enumerate(contribution(row, predicted)):
            counts[column] += value
    return dict(zip(FIELDS, counts, strict=True))


def enumerate_intervals(rows):
    events = collections.defaultdict(list)
    for row in rows:
        if -Q24 < row["margin"] <= Q24:
            events[row["margin"]].append(row)
    starts = [-Q24] + sorted(events)
    current = direct_score(rows, -Q24)
    intervals = []
    for number, lower in enumerate(starts):
        if number:
            for row in events[lower]:
                before = contribution(row, row["child"])
                after = contribution(row, row["parent"])
                for field, old, new in zip(FIELDS, before, after, strict=True):
                    current[field] += new - old
        upper = starts[number + 1] - 1 if number + 1 < len(starts) else Q24
        assert lower <= upper
        assert direct_score(rows, lower) == current
        assert direct_score(rows, upper) == current
        intervals.append({"lower": lower, "upper": upper, **current})
    assert intervals[0]["lower"] == -Q24 and intervals[-1]["upper"] == Q24
    assert all(left["upper"] + 1 == right["lower"] for left, right in zip(intervals, intervals[1:]))
    return intervals


def normalize(raw, expected_sha, expected_rows):
    assert digest(raw) == expected_sha
    value = json.loads(raw)
    assert value["schema"] == "hepta.digits-kernel-router.calibrated-predictions.v1"
    assert value["intervention"] == "intact" and value["variant"] == "full"
    assert value["threshold_q24"] == FROZEN_THRESHOLD
    rows = value["predictions"]
    assert len(rows) == expected_rows and len({row["index"] for row in rows}) == expected_rows
    for row in rows:
        assert all(type(row[field]) is int and 0 <= row[field] < 10
                   for field in ("actual", "parent", "child", "predicted"))
        row["margin"] = int(row["route_margin_q24"])
        assert row["child_selected"] == (row["margin"] > FROZEN_THRESHOLD)
        assert row["predicted"] == (row["child"] if row["child_selected"] else row["parent"])
    return value, rows


def arithmetic_controls():
    rows = [
        {"actual": 0, "parent": 0, "child": 5, "margin": 0},
        {"actual": 5, "parent": 0, "child": 5, "margin": 1},
    ]
    intervals = enumerate_intervals(rows)
    assert intervals == [
        {"lower": -Q24, "upper": -1, "old_correct": 0, "new_correct": 1, "old_regressions": 1},
        {"lower": 0, "upper": 0, "old_correct": 1, "new_correct": 1, "old_regressions": 0},
        {"lower": 1, "upper": Q24, "old_correct": 1, "new_correct": 0, "old_regressions": 0},
    ]
    tied = [dict(row, margin=-7) for row in rows]
    assert len(enumerate_intervals(tied)) == 2
    below = [dict(rows[0], margin=-Q24)]
    above = [dict(rows[0], margin=Q24 + 1)]
    assert enumerate_intervals(below)[0]["old_regressions"] == 0
    assert enumerate_intervals(above)[0]["old_regressions"] == 1
    return {"cases": 4, "one_integer_interval": True, "equal_margin_group": True,
            "lower_endpoint_equality": True, "above_upper_endpoint": True}


def analyze(name, rows, minimum_new_correct, output):
    begin, cpu = time.monotonic_ns(), time.process_time_ns()
    intervals = enumerate_intervals(rows)
    original = direct_score(rows, FROZEN_THRESHOLD)
    parent_new_correct = sum(row["actual"] >= 5 and row["parent"] == row["actual"] for row in rows)
    assert parent_new_correct == 0
    harmful = [row for row in rows if row["actual"] < 5
               and row["parent"] == row["actual"] and row["child"] != row["actual"]]
    harmful_maximum = max((row["margin"] for row in harmful), default=-Q24)
    retention_threshold = max(-Q24, harmful_maximum)
    retained_intervals = [item for item in intervals if item["old_regressions"] == 0]
    sufficient_new = [item for item in intervals if item["new_correct"] >= minimum_new_correct]
    retention_score = None
    if retention_threshold <= Q24:
        retention_score = direct_score(rows, retention_threshold)
        assert retention_score["old_regressions"] == 0
        assert retention_score["new_correct"] == max(item["new_correct"] for item in retained_intervals)
    else:
        assert not retained_intervals
    attribution = []
    for row in rows:
        parent_ok = row["parent"] == row["actual"]
        child_ok = row["child"] == row["actual"]
        selected_child = row["child_selected"]
        attribution.append({
            "index": row["index"], "actual": row["actual"],
            "parent": row["parent"], "child": row["child"],
            "margin_q24": row["margin"], "predicted": row["predicted"],
            "old": row["actual"] < 5, "selected_child": selected_child,
            "parent_correct": parent_ok, "child_correct": child_ok,
            "both_wrong": not parent_ok and not child_ok,
            "wrong_child_over_correct_parent": parent_ok and not child_ok and selected_child,
            "correct_child_withheld": child_ok and not parent_ok and not selected_child,
            "correct_child_repaired_parent": child_ok and not parent_ok and selected_child,
        })
    attribution_totals = {}
    for population, old in (("old", True), ("new", False)):
        selected = [row for row in attribution if row["old"] == old]
        attribution_totals[population] = {
            "rows": len(selected),
            **{field: sum(row[field] for row in selected) for field in (
                "parent_correct", "child_correct", "both_wrong",
                "wrong_child_over_correct_parent", "correct_child_withheld",
                "correct_child_repaired_parent", "selected_child",
            )},
        }
        assert (sum(row["predicted"] != row["actual"] for row in selected)
                == sum(attribution_totals[population][field] for field in (
                    "both_wrong", "wrong_child_over_correct_parent", "correct_child_withheld")))
    artifacts = {
        "intervals": write(output / (name + "-ALL-INTERVALS.json"), intervals),
        "harmful_old_rows": write(output / (name + "-HARMFUL-OLD-ROWS.json"), harmful),
        "complete_attribution": write(output / (name + "-ALL-ROW-ATTRIBUTION.json"), attribution),
    }
    return {
        "rows": len(rows), "original_threshold_q24": FROZEN_THRESHOLD,
        "original_score": original, "constant_decision_intervals": len(intervals),
        "integer_thresholds_covered": sum(item["upper"] - item["lower"] + 1 for item in intervals),
        "harmful_old_rows_count": len(harmful), "maximum_harmful_margin_q24": harmful_maximum,
        "zero_regression_feasible": bool(retained_intervals),
        "smallest_zero_regression_threshold_q24": retention_threshold if retained_intervals else None,
        "maximum_new_correct_at_zero_regression": retention_score["new_correct"] if retention_score else None,
        "original_required_new_correct": minimum_new_correct,
        "minimum_regressions_at_original_new_target": min(
            (item["old_regressions"] for item in sufficient_new), default=None),
        "original_joint_gate_feasible_for_any_permitted_threshold": any(
            item["old_regressions"] == 0 and item["new_correct"] >= minimum_new_correct
            for item in intervals),
        "fixed_threshold_attribution": attribution_totals, "artifacts": artifacts,
        "wall_ns": time.monotonic_ns() - begin, "cpu_ns": time.process_time_ns() - cpu,
    }


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("source", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    begin, cpu = time.monotonic_ns(), time.process_time_ns()
    args.output.mkdir(mode=0o700)
    controls = arithmetic_controls()
    archive = args.source / "calibrated-final-e6dac557-20261201-fadf.tar.gz"
    archive_raw = archive.read_bytes()
    assert digest(archive_raw) == ARCHIVE_SHA256
    with tarfile.open(archive, "r:gz") as bundle:
        raw = bundle.extractfile("final-attempt-v1/final/evaluations/final-intact/RESULT.json").read()
        original = json.load(bundle.extractfile("final-attempt-v1/final/RESULT.json"))
        assert original["final_pool_consumed"] and not original["primary_gate_passed"]
        assert original["candidate"] == "1/full" and original["threshold_q24"] == FROZEN_THRESHOLD
        assert original["primary"] == {
            "eligible": False, "new_correct": 1564, "new_rows": 1902,
            "old_correct": 1773, "old_regressions": 61, "old_rows": 1921,
        }
    final_value, final_rows = normalize(raw, FINAL_SHA256, 3823)
    development_path = args.source / "development/evaluations/development-intact/RESULT.json"
    development_value, development_rows = normalize(development_path.read_bytes(), DEVELOPMENT_SHA256, 160)
    for field in ("parent_sha256", "child_sha256", "router_sha256", "encoder_sha256", "training_input_digest"):
        assert final_value[field] == development_value[field]
    development = analyze("development", development_rows, 48, args.output)
    final = analyze("consumed-final", final_rows, 1522, args.output)
    assert final["original_score"] == {key: original["primary"][key] for key in FIELDS}
    result = {
        "schema": "hepta.fixed-router-retention-bound-review.v1",
        "source_commit": "7b19b2269f57776d464d0f5364dd601a2765ba2b",
        "native_source_commit": "30d4f13e517ffad9e72efd46b8f63c6517e74250",
        "original_archive_sha256": ARCHIVE_SHA256,
        "complete_final_predictions_sha256": FINAL_SHA256,
        "complete_development_predictions_sha256": DEVELOPMENT_SHA256,
        "source_sha256": digest(Path(__file__).read_bytes()),
        "plan_sha256": digest(Path(__file__).with_name("PLAN.md").read_bytes()),
        "arithmetic_controls": controls,
        "development": development, "consumed_final": final,
        "new_model_forwards": 0, "new_fits": 0, "new_native_effect_calls": 0,
        "new_independent_task_samples": 0, "adoption": False,
        "wall_ns_before_result": time.monotonic_ns() - begin,
        "cpu_ns_before_result": time.process_time_ns() - cpu,
    }
    write(args.output / "RESULT.json", result)
    print(json.dumps(result, sort_keys=True, allow_nan=False))


if __name__ == "__main__":
    main()
