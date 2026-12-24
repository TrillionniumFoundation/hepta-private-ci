#!/usr/bin/env python3
"""Confirm a successful V9 full, its original V7 session and all three interruptions."""
from pathlib import Path

from full_continuation_origin_v9 import cancelled_full, original_request
from ordinary_phase_budget_v7 import check_cancelled_attempts
from validation_common_v3 import check, dump, read_json, require


def confirmed_ordinary(folder, request):
    authority = read_json(Path(folder) / "ROOT_GO.json")
    binding = authority.get("ordinary_predecessor")
    require(isinstance(binding, dict), "root must pin the original completed V9 full stage")
    source_request = request["completed_ordinary_request"]
    check(source_request["path"], source_request)
    continued = read_json(source_request["path"])
    old = original_request(continued)
    interrupted = cancelled_full(continued, old, require_no_residual=False)
    require(request["ordinary_origin_request"] == continued["full_continuation"]["origin_request"],
            "original V7 session authority differs")
    check(request["ordinary_origin_request"]["path"], request["ordinary_origin_request"])
    require(continued["request_revision"] == 9 and continued["ordinary_stage"] == "ordinary-v9-full" and
            old["composition_manifest"] == request["composition_manifest"] and
            old["checkout"] == request["checkout"] and old["target"] == request["target"] and
            old["environment"] == request["environment"], "ordinary source/environment changed")
    path = Path(request["evidence"]) / "ordinary-v9-full/RESULT.json"
    require(binding["result"]["path"] == str(path), "wrong original full result")
    check(path, binding["result"])
    result = read_json(path)
    require(result["status"] == "PASS" and result["stage"] == "ordinary-v9-full" and
            result["request_sha256"] == source_request["sha256"] and
            result["composition_manifest"] == request["composition_manifest"] and
            result["retries"] == 0 and result["real_mem_f0"] == 0 and
            result["shared_deadline_passed"] is True and
            result["ordinary_origin_request"] == request["ordinary_origin_request"] and
            result["cancelled_full_attempt"] == interrupted, "ordinary qualification not confirmed")
    require(set(result["targeted"]) == {"neuron", "worker", "agentd"} and
            [result["targeted"][key]["passed"] for key in ("neuron", "worker", "agentd")] == [5, 2, 5] and
            result["full"]["passed"] >= 12 and result["full"]["run_id"],
            "complete original targeted/full roster required")
    require(result["targeted"]["neuron"]["inherited"] is True and
            result["targeted"]["neuron"]["new_test_runs"] == 0 and
            [row["stage"] for row in result["completed_stage_chain"]] ==
            ["ordinary-v7-worker", "ordinary-v7-agentd"], "segmented history differs")
    session_path = old["phased_ordinary"]["session_path"]
    check(session_path, result["session"])
    session = read_json(session_path)
    require(check_cancelled_attempts(old) == session["original_cancelled_charge_ms"],
            "prior cancelled costs or original evidence changed")
    observation = result["budget_observation"]
    require(session["request_sha256"] == request["ordinary_origin_request"]["sha256"] and
            observation["deadline_monotonic_ns"] == session["deadline_monotonic_ns"] and
            session["start_monotonic_ns"] <= observation["observed_monotonic_ns"] <
            session["deadline_monotonic_ns"] and
            observation["charged_total_ns"] == session["original_cancelled_charge_ms"] * 1000000 +
            observation["observed_monotonic_ns"] - session["start_monotonic_ns"] and
            observation["charged_total_ns"] < 7200000000000,
            "original ordinary budget was exceeded or renewed")
    job = binding["job_id"]
    require(isinstance(job, str) and len(job) >= 10 and
            all(c in "0123456789abcdef-" for c in job), "invalid original job identity")
    jobdir = Path("/home/qian-qi/.local/state/hepta-runtime-mac-worker/jobs") / job
    original = {}
    for name in ("request.json", "started.json", "exit.json", "exit.witness.json"):
        item = binding["runtime"][name]
        require(item["path"] == str(jobdir / name), "wrong original runtime path")
        check(item["path"], item)
        original[name] = read_json(item["path"])
    runtime, started = original["request.json"], original["started.json"]
    terminal, witness = original["exit.json"], original["exit.witness.json"]
    require(all(x["job_id"] == job and x["launch_nonce"] == runtime["launch_nonce"]
                for x in original.values()) and
            witness["exit_sha256"] == binding["runtime"]["exit.json"]["sha256"],
            "original full runtime identity/witness differs")
    require(runtime["executable"] == "/usr/bin/python3" and
            runtime["cwd"] == request["task_root"] and runtime["args"] == result["actual_argv"] and
            runtime["request_digest"] == binding["runtime_request_digest"] and
            started["invocation_id"] == result["invocation_id"] and
            terminal["exit_code"] == 0 and terminal["cancelled"] is False and
            terminal["timed_out"] is False and terminal["output_complete"] is True and
            terminal["output_durable"] is True, "original full outer terminal not confirmed")
    artifacts_path = path.parent / "STAGE_ARTIFACTS.json"
    check(artifacts_path, result["stage_artifacts"])
    for name, identity in read_json(artifacts_path).items():
        require(Path(name).name == name, "invalid ordinary artifact name")
        check(path.parent / name, identity)
    skipped = read_json(path.parent / "NATIVE_ORDINARY_EXCLUSION.json")
    require(skipped["status"] == "CONFIRMED_SKIPPED" and
            skipped["run_id"] == result["full"]["run_id"] and
            skipped["row"]["name"] == "native::shared_sequence_real_mem_native_qualification" and
            skipped["additional_test_runs"] == 0, "actual native exclusion not confirmed")
    dump(Path(folder) / "CONFIRMED_ORDINARY_V9.json", {
        "status": "CONFIRMED_ORIGINAL_PHASED_ORDINARY", "binding": binding,
        "session": result["session"], "budget_observation": observation,
        "cancelled_full_attempt": interrupted, "original_request": request["ordinary_origin_request"],
        "additional_cargo_or_native_calls": 0,
        "ordinary_budget_is_historical_and_not_renewed": True,
        "current_stage_has_its_original_separate_limit": True})
    return result
