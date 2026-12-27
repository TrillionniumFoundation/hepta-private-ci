"""Check retained actual native outputs against the independent Fraction oracle."""

import csv
import hashlib
import json
import statistics

from build_inputs import INVALID, ROOT, oracle


def main():
    evidence = ROOT / "evidence"
    bindings = json.loads((evidence / "artifact_bindings.json").read_text())
    for name, artifact in bindings["inputs"].items():
        assert hashlib.sha256((ROOT / name).read_bytes()).hexdigest() == artifact["sha256"], name
    workload = json.loads((ROOT / "workload.json").read_text())
    observed = json.loads((evidence / "native_observations.json").read_text())
    expected = [oracle(case["arguments"]) for case in workload["cases"]]
    assert all(case["expected"]["values"] == [value]
               for case, value in zip(workload["cases"], expected))
    summaries = {}
    for label in ("baseline", "candidate"):
        run = observed[label]
        rows = run["observations"]
        assert run["complete"] and run["planned_cases"] == run["completed_cases"] == len(expected)
        assert len(rows) == len(expected)
        assert run["artifact_sha256"] == bindings["emission"]["native_artifact"]["sha256"]
        assert all(row["status"] == "returned" and row["values"] == [value] and not row["mismatch"]
                   for row, value in zip(rows, expected))
        timings = [int(row["elapsed_ns"]) for row in rows]
        summaries[label] = {"correct_cases": len(rows), "median_elapsed_ns": statistics.median(timings),
                            "mean_elapsed_ns": statistics.mean(timings),
                            "total_native_ns": run["total_native_ns"], "warmup": run["warmup"],
                            "repetitions": run["repetitions"], "timing_scope": run["timing_scope"]}
    with (evidence / "native_cases.csv").open("w", newline="") as stream:
        writer = csv.writer(stream, lineterminator="\n")
        writer.writerow(["case", "m0", "m1", "v0", "covariance", "v1", "gamma", "expected",
                         "baseline_actual", "candidate_actual", "baseline_elapsed_ns", "candidate_elapsed_ns"])
        for index, (case, wanted) in enumerate(zip(workload["cases"], expected)):
            first = observed["baseline"]["observations"][index]
            second = observed["candidate"]["observations"][index]
            writer.writerow([index, *case["arguments"], wanted, first["values"][0], second["values"][0],
                             first["elapsed_ns"], second["elapsed_ns"]])
    summary = {"schema": "hepta.ndu.grid16.functional-qualification.v1", "cases": len(expected),
               "valid_covariance_cases": sum(x != INVALID for x in expected),
               "invalid_covariance_cases": sum(x == INVALID for x in expected),
               "actual_native_matches_fraction_oracle": True, "baseline_equals_candidate": True,
               "runs": summaries, "planned_workload_complete": bindings["evaluation"]["planned_workload_complete"],
               "report_complete": bindings["evaluation"]["report_complete"],
               "termination_confirmed": bindings["evaluation"]["termination_confirmed"],
               "native_artifact_sha256": bindings["emission"]["native_artifact"]["sha256"],
               "source_sha256": bindings["inputs"]["selector.hia"]["sha256"],
               "core_sha256": bindings["candidate"]["sha256"], "performance_improvement_claimed": False}
    (evidence / "evaluation.json").write_text(json.dumps(summary, indent=2) + "\n")
    print(json.dumps(summary))


if __name__ == "__main__":
    main()
