"""Reproduce the native comparison from saved actual outputs and frozen inputs."""

import csv
import hashlib
import json
import statistics

from build_inputs import ROOT, oracle


def main():
    evidence = ROOT / "evidence"
    frozen = json.loads((evidence / "artifact_bindings.json").read_text())
    binding = json.loads((evidence / "comparison_bindings.json").read_text())
    assert hashlib.sha256((ROOT / "workload.json").read_bytes()).hexdigest() == frozen["inputs"]["workload.json"]["sha256"]
    assert hashlib.sha256((ROOT / "selector_closed.hia").read_bytes()).hexdigest() == binding["source"]["sha256"]
    workload = json.loads((ROOT / "workload.json").read_text())["cases"]
    wanted = [oracle(case["arguments"]) for case in workload]
    observed = json.loads((evidence / "comparison_native_observations.json").read_text())
    summaries = {}
    for label in ("baseline", "candidate"):
        run = observed[label]
        expected_sha = (binding["baseline_native"]["sha256"] if label == "baseline" else
                        binding["emission"]["native_artifact"]["sha256"])
        assert run["artifact_sha256"] == expected_sha
        assert run["complete"] and run["planned_cases"] == run["completed_cases"] == len(wanted)
        assert len(run["observations"]) == len(wanted)
        assert all(row["status"] == "returned" and row["values"] == [expected] and not row["mismatch"]
                   for row, expected in zip(run["observations"], wanted))
        timings = [int(row["elapsed_ns"]) for row in run["observations"]]
        summaries[label] = {"correct_cases": len(wanted), "median_elapsed_ns": statistics.median(timings),
                            "mean_elapsed_ns": statistics.mean(timings), "total_native_ns": run["total_native_ns"],
                            "warmup": run["warmup"], "repetitions": run["repetitions"]}
    with (evidence / "comparison_cases.csv").open("w", newline="") as stream:
        writer = csv.writer(stream, lineterminator="\n")
        writer.writerow(["case", "expected", "baseline_actual", "candidate_actual", "baseline_ns", "candidate_ns"])
        for index, value in enumerate(wanted):
            first = observed["baseline"]["observations"][index]
            second = observed["candidate"]["observations"][index]
            writer.writerow([index, value, first["values"][0], second["values"][0], first["elapsed_ns"], second["elapsed_ns"]])
    builds = json.loads((evidence / "build_sizes.json").read_text())
    assert builds["baseline"]["native_artifact"] == binding["baseline_native"]
    assert builds["candidate"]["native_artifact"] == binding["emission"]["native_artifact"]
    baseline_bytes = builds["baseline"]["artifact_bytes"]
    candidate_bytes = builds["candidate"]["artifact_bytes"]
    result = {"schema": "hepta.ndu.grid16.closed-form-comparison.v1", "cases": len(wanted),
              "actual_native_matches_fraction_oracle": True, "same_frozen_context": binding["context"] == frozen["context"],
              "runs": summaries, "baseline_artifact_bytes": baseline_bytes, "candidate_artifact_bytes": candidate_bytes,
              "artifact_size_reduction_fraction": 1 - candidate_bytes / baseline_bytes,
              "baseline_machine_text_bytes": builds["baseline"]["machine_text_bytes"],
              "candidate_machine_text_bytes": builds["candidate"]["machine_text_bytes"],
              "observed_median_ratio_baseline_over_candidate": summaries["baseline"]["median_elapsed_ns"] / summaries["candidate"]["median_elapsed_ns"],
              "timing_scope": observed["candidate"]["timing_scope"],
              "timing_limitations": "One ordered pass, zero warmup, one call per case; includes FFI. Not an end-to-end model benchmark.",
              "evaluation_outcome": binding["evaluation"]["outcome"], "source_sha256": binding["source"]["sha256"],
              "native_artifact_sha256": binding["emission"]["native_artifact"]["sha256"]}
    (evidence / "comparison.json").write_text(json.dumps(result, indent=2) + "\n")
    print(json.dumps(result))


if __name__ == "__main__":
    main()
