"""Cross-read retained public originals; no model, private PT or scientific retry."""
import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path


def inspect(directory, freeze_path):
    load = lambda name: json.loads((directory / name).read_bytes())
    result, freeze = load("RESULT.json"), json.loads(freeze_path.read_bytes())
    version = result["schema"].rsplit(".", 1)[-1]
    if version not in ("v2", "v3"):
        raise ValueError("explicit supported experiment result required")
    paths = sorted(directory.glob("EVENTS.*.jsonl"))
    lines = [line for path in paths for line in path.read_bytes().splitlines()]
    events = [json.loads(line) for line in lines]
    checks = []

    def check(name, condition):
        checks.append(dict(name=name, passed=bool(condition)))

    def rows(phase):
        return [row["payload"] for row in events if row["phase"] == phase]

    check("event_count_matches_result", len(events) == result["evidence"]["event_rows"])
    check("event_segments_match_result", len(paths) == result["evidence"]["event_segments"])
    check("event_indices_contiguous", [row["index"] for row in events] == list(range(len(events))))
    clocks = [row["host_elapsed_seconds"] for row in events]
    check("event_clock_monotone_within_scientific_limit", all(
        0 <= left <= right <= 450 for left, right in zip(clocks, clocks[1:])))
    check("retained_event_rows_within_cap", max(map(len, lines), default=0) + 1 <= 16384)
    pins = {row["relative_path"]: {key: row[key] for key in ("bytes", "sha256")}
            for row in freeze["files"]}
    check("sources_before_after_exact_freeze", load("SOURCE_BEFORE.json") == pins == load("SOURCE_AFTER.json"))
    before, after = load("INPUT_BEFORE.json"), load("INPUT_AFTER.json")
    check("fourteen_inputs_preserved", len(before) == 14 and before == after and
          before["INPUT_MANIFEST.json"]["sha256"] ==
          "c17e123ebb9951eeb019404fb664f20fda1a2b249a90a6d388ffe68f5b29013b")
    begins, finishes = rows("prediction.begin"), rows("prediction.finish")
    key = lambda row: (row["label"], row["generation"])
    check("prediction_entries_completions_bijective", len({key(row) for row in begins}) == len(begins) and
          {key(row) for row in begins} == {key(row) for row in finishes})
    check("all_predictions_completed", all(row["status"] == "SUCCEEDED" for row in finishes))
    check("prediction_count_actual", len(begins) == result["actual_work"]["prediction_attempts"] and
          len(finishes) == result["actual_work"]["prediction_completed"])
    names = ("dense_macs", "block_events", "output_bytes")
    check("prediction_actual_equals_quotes", all(
        [row[name] for name in names] == row["declared_quote"] for row in finishes))
    check("prediction_channel_sums_match_total", all(
        sum(row[name] for row in finishes) == result["actual_work"][name] for name in names))
    check("cumulative_counters_do_not_refund", all(
        left["actual_cumulative"][name] <= right["actual_cumulative"][name]
        for left, right in zip(finishes, finishes[1:]) for name in result["actual_work"]))
    check("last_cumulative_matches_final_total", finishes[-1]["actual_cumulative"] == result["actual_work"])
    check("backward_actual_matches_events", len(rows("model_backward.begin")) ==
          result["actual_work"]["model_backward_attempts"] and len(rows("model_backward.finish")) ==
          result["actual_work"]["model_backward_completed"])
    decisions = {(row["label"], row["trial"]): row for row in rows("optimizer.trial_decision")}
    rollbacks = {(row["label"], row["trial"]): row for row in rows("optimizer.trial_rollback")}
    completions = {row["trial_decisions"]["label"]: row for row in rows("optimizer.update_complete")}
    no_ascent = {row["generation"]: row for row in rows("optimizer.no_ascent_direction")}
    for arm in result["arms"]:
        name = arm["arm"]
        check(name + ".arm_document_matches_result", load("ARM." + name + ".json") == arm)
        for phase in ("initial", "final"):
            for split, record in arm[phase].items():
                check(name + "." + phase + "." + split + ".evaluation_matches",
                      load("EVALUATION." + record["label"] + ".json") == record)
        for step in arm["updates"]:
            label = name + ".update." + str(step["step"])
            if step["status"] == "NO_ASCENT_DIRECTION":
                check(label + ".no_ascent_event", no_ascent.get(step["generation"]) == step)
                continue
            for trial in step["trials"]:
                expected = dict(label=label, **{k: v for k, v in trial.items() if k != "rollback_verified"})
                check(label + ".trial." + str(trial["trial"]) + ".decision_matches",
                      decisions.get((label, trial["trial"])) == expected)
                if not trial["accepted"]:
                    row = rollbacks.get((label, trial["trial"]), {})
                    check(label + ".trial." + str(trial["trial"]) + ".rollback_event",
                          all(row.get(key) is True for key in ("all_parameter_and_buffer_values_restored",
                              "accepted_steps_unchanged", "all_attempt_work_retained")))
            complete = completions.get(label, {})
            check(label + ".completion_reference", "trials" not in complete and
                  complete.get("trial_count") == len(step["trials"]) and
                  complete.get("trial_decisions", {}).get("indices") == [t["trial"] for t in step["trials"]])
    trace = load("IMPLICIT_TRACE.json")
    check("implicit_trace_counts_match", sum(row["phase"] == "forward" for row in trace) ==
          result["implicit_forward_attempts"] and sum(row["phase"] == "backward" for row in trace) ==
          result["implicit_backward_attempts"])
    check("baselines_match_result", load("BASELINES.json") == result["baselines"])
    manifests = [dict(name=p.name, bytes=p.stat().st_size, sha256=hashlib.sha256(p.read_bytes()).hexdigest())
                 for p in sorted(directory.glob("*")) if p.is_file()]
    return dict(schema="hepta.structured-retention-public-original-crosscheck." + version,
        passed=all(row["passed"] for row in checks), check_count=len(checks), checks=checks,
        original_public_files=manifests, event_rows=len(events), event_segments=len(paths),
        maximum_retained_event_line_bytes_including_newline=max(map(len, lines), default=0) + 1,
        phases=dict(Counter(row["phase"] for row in events)), new_model_calls=0, new_training_calls=0,
        private_tensor_reads=0, production_adoption_authorized=False)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--results", type=Path, required=True)
    parser.add_argument("--freeze", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    result = inspect(args.results, args.freeze)
    with args.output.open("x") as stream:
        json.dump(result, stream, indent=2, allow_nan=False)
        stream.write("\n")
    print(json.dumps({key: value for key, value in result.items()
                     if key not in ("checks", "original_public_files")}, indent=2))
