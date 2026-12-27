#!/usr/bin/env python3
"""One root-approved combined-full continuation, using the original live deadline."""
import os
from pathlib import Path
import sys
import time
import traceback
from types import SimpleNamespace

from full_continuation_origin_v9 import cancelled_full, original_request
from ordinary_phase_budget_v7 import SharedDeadline
from run_ordinary_phase_v7 import body
from validation_common_v3 import dump, load_request, pin, read_json, require, save


def main():
    origin_ns = time.monotonic_ns()
    actual_argv = list(sys.argv)
    stage = "ordinary-v9-full"
    args, request, source, env = load_request(stage)
    old = original_request(request)
    go = read_json(args.go)
    require(go["allowed_stages"] == [stage] and
            go.get("predecessor") == request["full_continuation"]["agentd_predecessor"] and
            go.get("cancelled_full_diagnosis") == request["full_continuation"]["cancelled_full"]["diagnosis"] and
            go.get("original_session") == request["full_continuation"]["session"],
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
        interruption = cancelled_full(request, old, require_no_residual=True)
        dump(folder / "CANCELLED_FULL_INHERITANCE.json", interruption)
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
                "cancelled_full_attempt": interruption,
                "session": budget.session_pin, "shared_deadline_passed": True,
                "budget_observation": observation, "actual_argv": actual_argv,
                "invocation_id": os.environ["INVOCATION_ID"], "stage_artifacts": artifact_pin,
                "original_v5_v6_v7": "three cancelled -15 attempts retained; none relabelled PASS",
                "qualification_scope": "segmented ordinary qualification; no native/format authorization",
                **result})
            budget.check()
            print('{"status":"PASS","stage":"ordinary-v9-full"}')
    except BaseException as error:
        dump(folder / "FAILURE.json", {
            "status": "FAIL", "stage": stage, "error": repr(error),
            "traceback": traceback.format_exc(), "automatic_retry": False,
            "a_written_RESULT_is_not_authoritative_without_outer_exit_0": True})
        raise


if __name__ == "__main__":
    main()
