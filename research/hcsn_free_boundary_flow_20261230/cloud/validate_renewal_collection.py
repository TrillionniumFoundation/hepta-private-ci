"""Verify collected renewal evidence without importing scientific libraries."""

import hashlib
import json
import math
from pathlib import Path


def main():
    root = Path(__file__).resolve().parents[3]
    folder = Path(__file__).resolve().parent / "colab_renewal"
    source = root / "tools/hcsn/renewal_boundary_20261230"
    load = lambda name: json.loads((folder / name).read_text())
    receipt = load("RECEIPT.json")
    manifest = load("source_manifest.json")
    result = load("renewal.json")
    summary = load("result_summary.json")
    environment = load("environment.json")
    stdout = load("qualification.stdout.txt")
    protocol = json.loads((source / "PROTOCOL.json").read_text())
    plan = json.loads((folder.parents[1] / "RENEWAL_EXECUTION_PLAN.v1.json").read_text())
    errors = []

    def check(name, condition):
        if not condition:
            errors.append(name)

    expected = {"renewal.json", "source_manifest.json", "environment.json",
                "result_summary.json", "qualification.stdout.txt", "qualification.stderr.txt"}
    check("six_artifact_names", {row["name"] for row in receipt["outputs"]} == expected)
    check("six_artifact_records", len(receipt["outputs"]) == 6)
    for row in receipt["outputs"]:
        raw = (folder / row["name"]).read_bytes()
        check("artifact_identity:" + row["name"],
              len(raw) == row["bytes"] and hashlib.sha256(raw).hexdigest() == row["sha256"])
    check("no_missing_artifact", receipt["missing_expected_artifacts"] == [])
    check("nine_source_files", len(manifest) == 9)
    expected_sources = set(protocol["source_sha256"]) | {"PROTOCOL.json"}
    check("exact_source_names", {Path(p).name for p in manifest} == expected_sources)
    for path, row in manifest.items():
        raw = (root / path).read_bytes()
        check("source_identity:" + path,
              len(raw) == row["bytes"] and hashlib.sha256(raw).hexdigest() == row["sha256"])
        check("result_source_identity:" + path,
              result["source_sha256"][Path(path).name] == row["sha256"])
    for name, digest in protocol["source_sha256"].items():
        check("protocol_source_pin:" + name,
              hashlib.sha256((source / name).read_bytes()).hexdigest() == digest)
    check("protocol_frozen", protocol["frozen"] is True)
    check("actual_protocol_exact", result["protocol"] == protocol)
    check("plan_protocol_pin", hashlib.sha256((source / "PROTOCOL.json").read_bytes()).hexdigest()
          == plan["protocol_sha256"])
    check("plan_archive_pin", summary["archive_sha256"] == plan["archive_sha256"])
    check("plan_task_pin", receipt["source_task_sha256"] == plan["task_sha256"]
          and receipt["source_bytes"] == plan["task_bytes"])
    check("preexecution_publication", receipt["protocol_publication_commit"]
          == "4f3ffc2cadbdf1bd1a89c76308dbbc1c4539c48d")
    actual = result["environment"]
    check("preflight_python_matches_loaded", environment["python"] == actual["python"])
    check("preflight_platform_matches_loaded", environment["platform"] == actual["platform"])
    for name, version in environment["installed_distribution_versions"].items():
        check("preflight_package_matches_loaded:" + name, actual[name] == version)
    check("cpu_float64_one_thread", actual["device"] == "cpu" and actual["dtype"] == "float64"
          and actual["torch_threads"] == 1)
    check("successful_child", summary["returncode"] == 0 and summary["timed_out"] is False
          and summary["all_succeeded"] is True and summary["result_exists"] is True)
    for stream in ("stdout", "stderr"):
        check("driver_stream_pin:" + stream,
              hashlib.sha256((folder / ("qualification." + stream + ".txt")).read_bytes()).hexdigest()
              == summary[stream + "_sha256"])
    check("collected_success", receipt["state"] == "COLLECTED"
          and receipt["outcome"]["compute_succeeded"] is True)
    check("owned_runtime_released", receipt["release"]["phase"] == "released"
          and receipt["release"]["owned_runtime"] is True
          and receipt["release"]["owned_kernel"] is True)
    check("one_submission", receipt["actual_submissions"] == 1)
    check("568_complete_passing_checks", result["checks"] == len(result["check_records"])
          == protocol["expected_total_checks"] == 568
          and all(row["passed"] for row in result["check_records"])
          and result["all_passed"] is True and result["failures"] == [])
    check("stdout_matches_result", stdout["checks"] == result["checks"]
          and stdout["all_passed"] == result["all_passed"]
          and stdout["failure_count"] == len(result["failures"])
          and stdout["execution_counts"] == result["execution_counts"])
    check("declared_cases_complete", [row["name"] for row in result["cases"]] == protocol["case_names"])
    check("declared_mp_complete", [row["name"] for row in result["high_precision"]]
          == protocol["high_precision_cases"])
    check("declared_inverse_complete", [row["name"] for row in result["inverse_controls"]]
          == protocol["inverse_names"])
    rejected = len(result["rejections"]) + len(result["boundary_controls"]["rejections"])
    check("33_declared_rejections", rejected == 33)
    counts = result["execution_counts"]
    for name, value in protocol["expected_execution_counts"].items():
        check("predeclared_entry_count:" + name, counts[name] == value)
    inverse_calls = sum(row["result"]["forward_evaluations"] for row in result["inverse_controls"])
    check("total_forward_attempts", counts["torch_renewal_calls"] == 50 + inverse_calls)
    check("total_forward_completions", counts["torch_renewal_completed"] == 27 + inverse_calls)
    check("normal_tail_attempts", counts["torch_log_ndtr_calls"] == counts["torch_renewal_completed"])
    check("normal_tail_completions", counts["torch_log_ndtr_completed"] == counts["torch_renewal_completed"])
    check("inverse_forward_trace_count", all(row["result"]["forward_evaluations"]
          == len(row["result"]["evaluations"]) for row in result["inverse_controls"]))
    check("inverse_no_BP", all(row["actual_backward_delta"] == 0
          and row["result"]["backward_calls"] == 0 for row in result["inverse_controls"]))
    check("no_model_or_dataset_training", all(counts[name] == 0 for name in
          ("model_training_calls", "optimizer_updates", "checkpoint_reads", "training_sample_reads")))
    check("nonnegative_cost", all(math.isfinite(result["cost"][name]) and result["cost"][name] >= 0
          for name in ("wall_seconds_before_result_write", "cpu_seconds_before_result_write",
                       "process_peak_RSS_bytes")))
    answer = {"schema": "hepta.hcsn.renewal-boundary.collection-validation.v1",
              "all_valid": not errors, "errors": errors,
              "artifact_files_verified": 6, "source_files_verified": 9,
              "preflight_and_loaded_versions_match": not any("preflight_" in x for x in errors),
              "checks_count": result["checks"], "rejections": rejected,
              "expected_entry_counts_verified": len(protocol["expected_execution_counts"]),
              "inverse_forward_evaluations": inverse_calls,
              "source_publication_commit": receipt["protocol_publication_commit"],
              "result_sha256": hashlib.sha256((folder / "renewal.json").read_bytes()).hexdigest(),
              "scope": "Collected-byte identity, frozen declarations, recorded counters and actual versions. "
                       "No scientific re-execution, independent new sample, numerical reference evaluation "
                       "or strict floating error proof."}
    with (folder / "VALIDATION.json").open("x") as handle:
        json.dump(answer, handle, indent=2, ensure_ascii=False)
        handle.write("\n")
    print(json.dumps(answer, indent=2))
    return int(bool(errors))


if __name__ == "__main__":
    raise SystemExit(main())
