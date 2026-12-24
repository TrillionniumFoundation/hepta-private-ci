#!/usr/bin/env python3
"""The final root-approved exact combined full within the unchanged original session."""
import os
from pathlib import Path
import sys
import time
import traceback
from types import SimpleNamespace

from full_continuation_origin_v9 import cancelled_full, original_request
from ordinary_phase_budget_v7 import SharedDeadline
from run_ordinary_phase_v7 import body
from validation_common_v3 import check, dump, load_request, pin, read_json, require, save


def previous_request_and_last_interruption(request):
    item = request["last_full_interruption"]
    check(item["origin_request"]["path"], item["origin_request"])
    previous = read_json(item["origin_request"]["path"])
    changed = {"request_revision", "ordinary_stage", "runners", "retained_static_inputs"}
    require(set(request) == set(previous) | {"last_full_interruption"} and
            all(request[k] == previous[k] for k in previous if k not in changed) and
            request["request_revision"] == 11 and request["ordinary_stage"] == "ordinary-v11-full" and
            item["last_attempt_for_original_session"] is True,
            "last continuation changed original controls or is not single-use")
    require(set(request["runners"]) == set(previous["runners"]) | {"run_ordinary_full_final_v11.py"} and
            all(request["runners"][k] == v for k, v in previous["runners"].items()) and
            request["retained_static_inputs"][:len(previous["retained_static_inputs"])] ==
            previous["retained_static_inputs"], "old helpers/evidence changed")
    for row in request["retained_static_inputs"][len(previous["retained_static_inputs"]):]:
        check(row["path"], row)
    check(item["diagnosis"]["path"], item["diagnosis"])
    diagnosis = read_json(item["diagnosis"]["path"])
    require(diagnosis["status"] == "PASS_READ_ONLY" and diagnosis["no_observed_residual"] is True and
            diagnosis["full_stage_new_nextest_runs_observed"] == 0 and
            diagnosis["full_stage_new_tests_observed"] == 0 and
            diagnosis["actual_junit"]["present"] is False and
            diagnosis["fixed_tool_and_external_configuration_guard"] == "PASS" and
            diagnosis["source_file_count"] == 36 and diagnosis["protected_source_count"] == 95 and
            diagnosis["materialized_files"] == 11137, "last interrupted source/zero-test diagnosis differs")
    check(item["first_diagnostic_failure"]["path"], item["first_diagnostic_failure"])
    require(read_json(item["first_diagnostic_failure"]["path"])["status"] == "FAIL",
            "first diagnostic failure must remain a failure")
    folder = Path(item["evidence"])
    require(folder == Path(request["evidence"]) / "ordinary-v9-full" and
            sorted(p.name for p in folder.iterdir()) == sorted(item["files"]) and
            not (folder / "RESULT.json").exists(), "last failed directory changed")
    for name, expected in item["files"].items():
        require(Path(name).name == name, "invalid retained filename")
        check(folder / name, expected)
    job = item["job_id"]
    require(isinstance(job, str) and all(c in "0123456789abcdef-" for c in job), "invalid original job")
    jobdir = Path("/home/qian-qi/.local/state/hepta-runtime-mac-worker/jobs") / job
    records = {}
    for name, expected in item["job_records"].items():
        require(Path(name).name == name and expected["original_path"] == str(jobdir / name),
                "unexpected original runtime path")
        check(jobdir / name, expected)
        check(Path(item["diagnosis"]["path"]).parent / ("job-" + name), expected)
        if name.endswith(".json"):
            records[name] = read_json(jobdir / name)
    runtime, started = records["request.json"], records["started.json"]
    terminal, witness, cancel = records["exit.json"], records["exit.witness.json"], records["cancel-request.json"]
    intent = read_json(folder / "STAGE_INTENT.json")
    require(all(x["job_id"] == job and x["launch_nonce"] == runtime["launch_nonce"]
                for x in (started, terminal, witness, cancel)) and
            witness["exit_sha256"] == item["job_records"]["exit.json"]["sha256"] and
            terminal["exit_code"] == -15 and terminal["cancelled"] is True and terminal["timed_out"] is False and
            terminal["output_complete"] is True and terminal["output_durable"] is True and
            runtime["request_digest"] == item["runtime_request_digest"] and
            runtime["executable"] == "/usr/bin/python3" and runtime["cwd"] == request["task_root"] and
            runtime["args"] == intent["actual_argv"] and
            started["invocation_id"] == intent["invocation_id"] and
            intent["request_sha256"] == item["origin_request"]["sha256"] and
            read_json(folder / "full-three-crates.INTENT.json")["argv"] ==
                request["full_continuation"]["command"], "last cancellation identity/command differs")
    check(item["launch"]["path"], item["launch"])
    launch = read_json(item["launch"]["path"])
    if "content" in launch:
        launch = __import__("json").loads(launch["content"][0]["text"])
    require(launch["job"]["id"] == job and launch["job"]["created_unix_ms"] == item["created_unix_ms"] and
            terminal["at_unix_ms"] == item["terminal_unix_ms"] and
            item["occupied_outer_interval_ms"] == item["terminal_unix_ms"] - item["created_unix_ms"] > 0,
            "last cancellation occupied interval differs")
    session = read_json(request["full_continuation"]["session"]["path"])
    require(read_json(folder / "SESSION_BINDING.json")["session"] == session and
            intent["start_monotonic_ns"] >= session["start_monotonic_ns"],
            "last full did not use the same original session")
    child_pid = records["child.json"]["pid"]
    require(not (Path("/proc") / str(started["supervisor_pid"])).exists() and
            not (Path("/proc") / str(child_pid)).exists(), "saved PID exists; no assumption about reuse")
    try:
        os.killpg(child_pid, 0)
    except ProcessLookupError:
        pass
    else:
        raise RuntimeError("last process group still exists")
    return previous, {"job_id": job, "diagnosis": item["diagnosis"],
        "first_diagnostic_failure": item["first_diagnostic_failure"],
        "terminal": item["job_records"]["exit.json"],
        "occupied_outer_interval_ms": item["occupied_outer_interval_ms"],
        "charged_by_original_continuous_session": True, "added_again_to_budget": False,
        "new_tests_observed": 0, "cancellation_actor_or_resource_mechanism": "UNKNOWN"}


def main():
    origin_ns = time.monotonic_ns()
    actual_argv = list(sys.argv)
    stage = "ordinary-v11-full"
    args, request, source, env = load_request(stage)
    previous, last_interruption = previous_request_and_last_interruption(request)
    old = original_request(previous)
    go = read_json(args.go)
    require(go["allowed_stages"] == [stage] and
            go.get("predecessor") == request["full_continuation"]["agentd_predecessor"] and
            go.get("cancelled_full_diagnosis") == request["full_continuation"]["cancelled_full"]["diagnosis"] and
            go.get("original_session") == request["full_continuation"]["session"] and
            go.get("last_cancelled_full_diagnosis") == request["last_full_interruption"]["diagnosis"] and
            go.get("last_attempt_for_original_session") is True,
            "root must approve this exact interruption, prefix and unrenewed session")
    folder = Path(request["evidence"]) / stage
    folder.mkdir(exist_ok=False)
    save(folder / "EXECUTION_REQUEST.json", args.request.read_bytes())
    save(folder / "ROOT_GO.json", args.go.read_bytes())
    dump(folder / "STAGE_INTENT.json", {
        "stage": stage, "phase": "full", "request_sha256": args.request_sha256,
        "composition_manifest": request["composition_manifest"],
        "start_monotonic_ns": origin_ns, "start_observed_unix_ns": time.time_ns(),
        "actual_argv": actual_argv, "invocation_id": os.environ.get("INVOCATION_ID"),
        "automatic_retry": False})
    try:
        interruption = cancelled_full(previous, old, require_no_residual=False)
        dump(folder / "CANCELLED_FULL_INHERITANCE.json", interruption)
        dump(folder / "LAST_CANCELLED_FULL_INHERITANCE.json", last_interruption)
        # This alias only checks the immutable original SESSION and Agentd predecessor.
        # It never grants execution: the current request's separate root GO was checked above.
        legacy_args = SimpleNamespace(
            request_sha256=request["full_continuation"]["origin_request"]["sha256"])
        with SharedDeadline(folder, stage, legacy_args, old, origin_ns) as budget:
            require(os.environ.get("INVOCATION_ID"), "managed unit identity is required")
            require(budget.session_pin == {
                k: request["full_continuation"]["session"][k] for k in ("bytes", "sha256")},
                "original session bytes differ")
            dump(folder / "SESSION_BINDING.json", {
                "path": old["phased_ordinary"]["session_path"],
                **budget.session_pin, "session": budget.session})
            # Exact original three-package invocation and feature unification are reused.
            # body inherits the original 12-target chain, without running those targets.
            result = body(folder, "full", legacy_args, old, source, env, budget, go)
            require(result["new_targeted_tests_this_job"] == 0 and result["full"] is not None,
                    "continuation must execute only the combined full command")
            observation = budget.check()
            artifacts = {p.name: pin(p) for p in sorted(folder.iterdir())}
            artifact_pin = dump(folder / "STAGE_ARTIFACTS.json", artifacts)
            dump(folder / "RESULT.json", {
                "status": "PASS", "stage": stage, "request_sha256": args.request_sha256,
                "composition_manifest": request["composition_manifest"],
                "ordinary_origin_request": request["full_continuation"]["origin_request"],
                "cancelled_full_attempt": interruption, "last_cancelled_full_attempt": last_interruption,
                "session": budget.session_pin, "shared_deadline_passed": True,
                "budget_observation": observation, "actual_argv": actual_argv,
                "invocation_id": os.environ["INVOCATION_ID"], "stage_artifacts": artifact_pin,
                "original_v5_v6_v7_v9": "four cancelled -15 attempts retained; none relabelled PASS",
                "last_attempt_for_original_session": True,
                "qualification_scope": "segmented ordinary qualification; no native/format authorization",
                **result})
            budget.check()
            print('{"status":"PASS","stage":"ordinary-v11-full"}')
    except BaseException as error:
        dump(folder / "FAILURE.json", {
            "status": "FAIL", "stage": stage, "error": repr(error),
            "traceback": traceback.format_exc(), "automatic_retry": False,
            "a_written_RESULT_is_not_authoritative_without_outer_exit_0": True})
        raise


if __name__ == "__main__":
    main()
