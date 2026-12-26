#!/usr/bin/env python3
"""Validate the unchanged V7 source, prefix, session and exact interrupted full."""
import os
from pathlib import Path

from validation_common_v3 import check, pin, read_json, require

ADDED_RUNNERS = {"full_continuation_origin_v9.py", "run_ordinary_full_continuation_v9.py"}


def original_request(request):
    binding = request["full_continuation"]
    source = binding["origin_request"]
    check(source["path"], source)
    old = read_json(source["path"])
    require(old["request_revision"] == 7 and request["request_revision"] == 9 and
            old["ordinary_stage"] == "ordinary-v7-full" and
            request["ordinary_stage"] == "ordinary-v9-full",
            "wrong full continuation revisions")
    changed = {"runners", "retained_static_inputs", "request_revision", "ordinary_stage"}
    require(set(request) == set(old) | {"full_continuation"} and
            all(request[k] == old[k] for k in old if k not in changed),
            "original source/commands/features/environment/limits changed")
    require(set(request["runners"]) == set(old["runners"]) | ADDED_RUNNERS and
            all(request["runners"][k] == v for k, v in old["runners"].items()),
            "original execution helpers changed")
    n = len(old["retained_static_inputs"])
    require(request["retained_static_inputs"][:n] == old["retained_static_inputs"],
            "original retained evidence was removed or changed")
    for item in request["retained_static_inputs"][n:]:
        check(item["path"], item)
    require(binding["automatic_retry"] is False and
            binding["command"] == old["phased_ordinary"]["phases"][-1]["command"] and
            binding["session"]["path"] == old["phased_ordinary"]["session_path"] and
            binding["outer_limits"] == old["phased_ordinary"]["outer_limits"],
            "full command, original session or resource limit changed")
    check(binding["session"]["path"], binding["session"])
    session = read_json(binding["session"]["path"])
    require(session["request_sha256"] == source["sha256"] and
            session["composition_manifest"] == request["composition_manifest"] and
            session["includes_interstage_waiting"] is True,
            "origin session binding differs")
    return old


def cancelled_full(request, old, require_no_residual):
    item = request["full_continuation"]["cancelled_full"]
    diagnosis_path = Path(item["diagnosis"]["path"])
    check(diagnosis_path, item["diagnosis"])
    diagnosis = read_json(diagnosis_path)
    require(diagnosis["status"] == "PASS_READ_ONLY" and
            diagnosis["no_observed_residual"] is True and
            diagnosis["job_id"] == item["job_id"] and
            diagnosis["full_stage_new_nextest_runs_observed"] == 0 and
            diagnosis["full_stage_new_tests_observed"] == 0 and
            diagnosis["fixed_tool_and_external_configuration_guard"] == "PASS" and
            diagnosis["source_file_count"] == 36 and diagnosis["protected_source_count"] == 95 and
            diagnosis["materialized_files"] == 11137,
            "cancelled full source/zero-test diagnosis differs")
    folder = Path(item["evidence"])
    require(folder == Path(old["evidence"]) / "ordinary-v7-full" and
            sorted(p.name for p in folder.iterdir()) == sorted(item["files"]),
            "cancelled full evidence roster changed")
    for name, expected in item["files"].items():
        require(Path(name).name == name, "invalid retained filename")
        check(folder / name, expected)
    require(not (folder / "RESULT.json").exists() and
            not (folder / "full-three-crates.junit.xml").exists() and
            not (folder / "SHARED_DEADLINE_EXPIRED.json").exists(),
            "cancelled full acquired a new result")
    originals = {}
    job = item["job_id"]
    require(isinstance(job, str) and all(c in "0123456789abcdef-" for c in job),
            "invalid original full job")
    root = Path("/home/qian-qi/.local/state/hepta-runtime-mac-worker/jobs") / job
    for name, expected in item["job_records"].items():
        require(Path(name).name == name and expected["original_path"] == str(root / name),
                "unexpected original runtime path")
        check(root / name, expected)
        check(diagnosis_path.parent / ("job-" + name), expected)
        if name.endswith(".json"):
            originals[name] = read_json(root / name)
    terminal = originals["exit.json"]
    witness = originals["exit.witness.json"]
    cancel = originals["cancel-request.json"]
    started = originals["started.json"]
    runtime = originals["request.json"]
    require(all(x["job_id"] == job and x["launch_nonce"] == runtime["launch_nonce"]
                for x in (terminal, witness, cancel, started)) and
            witness["exit_sha256"] == item["job_records"]["exit.json"]["sha256"] and
            terminal["exit_code"] == -15 and terminal["cancelled"] is True and
            terminal["timed_out"] is False and terminal["output_complete"] is True and
            terminal["output_durable"] is True, "original cancelled full terminal mismatch")
    stage_intent = read_json(folder / "STAGE_INTENT.json")
    command = read_json(folder / "full-three-crates.INTENT.json")
    require(stage_intent["actual_argv"] == runtime["args"] and
            stage_intent["invocation_id"] == started["invocation_id"] and
            stage_intent["request_sha256"] == request["full_continuation"]["origin_request"]["sha256"] and
            runtime["request_digest"] == item["runtime_request_digest"] and
            runtime["executable"] == "/usr/bin/python3" and runtime["cwd"] == old["task_root"] and
            command["argv"] == request["full_continuation"]["command"],
            "original full execution/command binding mismatch")
    check(item["launch"]["path"], item["launch"])
    launch = read_json(item["launch"]["path"])
    if "content" in launch:
        launch = __import__("json").loads(launch["content"][0]["text"])
    require(launch["job"]["id"] == job and
            launch["job"]["created_unix_ms"] == item["created_unix_ms"] and
            terminal["at_unix_ms"] == item["terminal_unix_ms"] and
            item["occupied_outer_interval_ms"] == item["terminal_unix_ms"] - item["created_unix_ms"] > 0,
            "original occupied interval binding mismatch")
    session = read_json(request["full_continuation"]["session"]["path"])
    require(read_json(folder / "SESSION_BINDING.json")["session"] == session and
            stage_intent["start_monotonic_ns"] >= session["start_monotonic_ns"],
            "cancelled full was outside the original shared session")
    if require_no_residual:
        require(not (Path("/proc") / str(started["supervisor_pid"])).exists() and
                not (Path("/proc") / str(originals["child.json"]["pid"])).exists(),
                "saved PID still exists; no inference about a reused identity")
        try:
            os.killpg(originals["child.json"]["pid"], 0)
        except ProcessLookupError:
            pass
        else:
            raise RuntimeError("original process group still exists")
    return {"job_id": job, "diagnosis": item["diagnosis"],
            "terminal": item["job_records"]["exit.json"],
            "occupied_outer_interval_ms": item["occupied_outer_interval_ms"],
            "charged_by_original_continuous_session": True,
            "added_again_to_budget": False, "new_tests_observed": 0,
            "cancellation_actor": "unknown"}
