"""Read-only preservation/metadata audit of the original partial run; no rational recomputation."""
import argparse
import ast
from collections import Counter
import hashlib
import json
from pathlib import Path


def pin(path):
    raw = Path(path).read_bytes()
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--stage", required=True)
    parser.add_argument("--output", required=True)
    args = parser.parse_args()
    stage = Path(args.stage)
    output = stage / "results_q1"
    protocol = json.loads((stage / "PROTOCOL.json").read_bytes())
    assert pin(stage / "PROTOCOL.json")["sha256"] == "b261c46af7d9a7d56ad086e03aa486d5917b361b2c07f09af911b4a09cc2ce5d"
    assert pin(stage / "SOURCE.py") == protocol["source"]
    assert pin(output / "RESULT.json") == {"bytes": 40566, "sha256": "1f8a9ca546b0e18c9d16384f5c974309abedf6884d5b789fea38f1fc3808aaff"}
    result = json.loads((output / "RESULT.json").read_bytes())
    terminal = json.loads((stage / "q1_logs/TERMINAL.json").read_bytes())
    manifest = json.loads((output / "ARTIFACTS.json").read_bytes())
    assert not result["completed"] and terminal["returncode"] == 1 and terminal["automatic_retries"] == 0
    assert result["failure"]["type"] == "TimeoutError" and not result["input_identity_recheck_completed"]
    for name, expected in manifest["files"].items():
        assert Path(name).name == name and pin(output / name) == expected
    rows = []
    for receipt in result["point_certificates"]:
        path = output / receipt["file"]
        assert pin(path) == {key: receipt[key] for key in ("bytes", "sha256")}
        row = json.loads(path.read_bytes())
        assert row["ordinal"] == receipt["ordinal"]
        rows.append(row)
    assert [row["ordinal"] for row in rows] == list(range(67))
    assert all(row["nonnegative_columns_checked"] == 1468 and row["free_tau_column"] == 1 for row in rows)
    for forbidden in ("full_true_CVaR_common_gain_upper", "all_positive_gain_candidates_covered", "exact_zero_optimum_proved"):
        assert forbidden not in result
    post = {name: pin(stage / "input" / name) for name in protocol["inputs"]}
    assert post == protocol["inputs"]
    tree = ast.parse((stage / "SOURCE.py").read_bytes())
    resource_calls = [node.func.attr for node in ast.walk(tree) if isinstance(node, ast.Call)
                      and isinstance(node.func, ast.Attribute) and isinstance(node.func.value, ast.Name)
                      and node.func.value.id == "resource"]
    assert "setrlimit" in resource_calls and "getrlimit" not in resource_calls
    child_cpu = terminal["child_user_CPU_seconds"] + terminal["child_system_CPU_seconds"]
    audit = {
        "schema": "hepta-secondary-eta-q1-failure-preservation-audit-v1",
        "source": pin(__file__), "original_result": pin(output / "RESULT.json"),
        "terminal": pin(stage / "q1_logs/TERMINAL.json"),
        "original_artifacts_manifest": pin(output / "ARTIFACTS.json"),
        "all_saved_artifact_pins_verified": len(manifest["files"]),
        "durable_point_count": len(rows), "durable_point_ordinals": [0, 66],
        "recorded_classifications": dict(Counter(row["classification"] for row in rows)),
        "transformed_column_passes_recorded_by_original_process": 68,
        "no_full_eta_bound_fields": True, "original_source_postcheck_not_reached": True,
        "separate_post_failure_input_identity_readback": post,
        "separate_post_failure_input_identity_readback_matches": True,
        "this_does_not_turn_original_execution_complete": True,
        "mathematical_certificates_not_recomputed": True,
        "new_LPs": 0, "new_policy_PMFS": 0, "new_candidates": 0, "new_model_calls": 0,
        "original_scientific_files_changed": False,
        "resource_evidence": {
            "requested_CPU_limits": [60, 65], "requested_alarm_seconds": 90,
            "source_CPU_seconds_before_final_artifact_writes": result["CPU_seconds"],
            "source_wall_seconds_before_final_artifact_writes": result["wall_seconds_before_final_writes"],
            "wrapper_child_CPU_seconds": child_cpu,
            "wrapper_minus_source_CPU_seconds": child_cpu - result["CPU_seconds"],
            "wrapper_wall_seconds": terminal["wrapper_wall_seconds"],
            "wrapper_timeout": terminal["outer_timeout"],
            "max_RSS_KiB": result["max_RSS_KiB"],
            "source_requested_setrlimit_calls_returned_before_recorded_progress": True,
            "original_getrlimit_readback_not_captured": True,
            "SIGXCPU_and_SIGALRM_share_same_handler": True,
            "actual_signal_number_not_captured": True,
            "timeout_traceback_location": "record(min(after[:tau])) -> Fraction.__lt__ -> timeout",
            "observed_CPU_exceeds_requested_hard_value": result["CPU_seconds"] > 65,
            "strict_hard_limit_enforcement_claim": False,
            "cause_of_CPU_limit_discrepancy": "Not established from saved evidence. No new limit probe, process rerun or current getrlimit value is substituted for the terminated child's missing readback.",
            "finally_scope": "The source CPU sample follows exception traceback and the first finally bookkeeping, but precedes its final RESULT and ARTIFACTS writes. Their total added cost is not separately captured."
        }
    }
    with Path(args.output).open("x") as stream:
        json.dump(audit, stream, sort_keys=True, indent=2)
        stream.write("\n")
    print(json.dumps({"audit": pin(args.output), "saved_artifacts": len(manifest["files"]),
                      "post_failure_input_pins": len(post), "new_science": False}, sort_keys=True))


if __name__ == "__main__":
    main()
