"""Real private tool owner, sending only complete public inputs to separate cold children."""

import argparse
import json
import os
from pathlib import Path
import sys
import time
import traceback

from experiments.stateful_tool_cas_v2 import store
from .common import canonical, sha
from .loop_io import artifact_load, artifact_save, child_request, identity, load_plan, public_ids, wire_request
from .owner_admission import admit, unresolved
from .public_process import run_public, save_raw, write


def actual_tool(root, folder, plan, plan_sha, index, action, previous_decision):
    raw, intent = wire_request(plan, index, action)
    write(folder / f"ATTEMPT-{index:02}.json", dict(plan_sha256=plan_sha, index=index, pid=os.getpid(),
        raw_request_utf8=raw.decode(), raw_request_sha256=sha(raw), read_intent=intent,
        previous_public_decision_sha256=None if previous_decision is None else sha(canonical(previous_decision).encode()),
        public_ids=public_ids(plan, index)))
    wall, cpu = time.perf_counter_ns(), time.process_time_ns()
    response, problem = None, None
    try:
        response = store.apply_request(root / "world.sqlite", raw)
    except Exception as error:
        problem = dict(error_type=type(error).__name__, error=str(error), traceback=traceback.format_exc())
    write(folder / f"TOOL-RETURN-{index:02}.json", dict(index=index, pid=os.getpid(), response=response, problem=problem,
        handler_cpu_ns=time.process_time_ns()-cpu, handler_wall_ns=time.perf_counter_ns()-wall,
        response_status="RETURNED" if response is not None else "UNKNOWN"))
    wall, cpu = time.perf_counter_ns(), time.process_time_ns()
    audit, join_problem = None, None
    try:
        if response is None:
            raise ValueError("original tool call did not return a complete response")
        public, audit = admit(root / "world.sqlite", plan["private_tool_info"]["environment_commitment"],
            raw, response, public_ids(plan, index))
    except Exception as error:
        join_problem = dict(error_type=type(error).__name__, error=str(error), traceback=traceback.format_exc())
        public = unresolved(raw, public_ids(plan, index), "missing_response" if response is None else "unjoined_response")
        audit = dict(schema="hepta.private-tool-public-admission-unknown.v2", public_body_sha256=sha(public),
            source_id=public_ids(plan, index)["source_id"], journal_join="UNKNOWN", native_authority=False)
    audit.update(admission_cpu_ns=time.process_time_ns()-cpu, admission_wall_ns=time.perf_counter_ns()-wall,
        original_attempt_sha256=sha((folder / f"ATTEMPT-{index:02}.json").read_bytes()), problem=join_problem)
    write(root / "owner" / f"ADMISSION-{index:02}.json", audit)
    save_raw(root / "public" / f"source-{index:02}.json", public)
    if audit["journal_join"] != "exact_complete_record":
        raise RuntimeError("original tool response remains UNKNOWN; current stage stops without retry")
    return public, intent


def worker(root, number, plan_sha):
    plan = load_plan(root, plan_sha)
    folder = root / f"worker-{number:02}"
    if number == 1:
        for index in range(1, 5):
            actual_tool(root, folder, plan, plan_sha, index,
                dict(operation="probe", arguments=dict(token=f"k{index-1}", input=11)), None)
        request = child_request(root, plan, "fit_four_actual_probes", "fit", 4, None)
        value, _ = run_public(folder / "child-fit-04", root / "public-code", request)
        return dict(output_artifact_sha256=artifact_save(root, 4, value), retained_source_count=4,
            functional_facts=value["artifact"]["checkpoint"]["derived"]["functional_facts"])
    prior_count, final_count = (4, 9) if number == 2 else (9, 14)
    prior = artifact_load(root, prior_count)
    prior_sha = sha((canonical(prior)+"\n").encode())
    goal, steps, intents, decision = plan["goals"][number-2], [], [], None
    action = dict(operation="read", arguments=dict(object_key="a"))
    for index in range(prior_count+1, final_count+1):
        public, intent = actual_tool(root, folder, plan, plan_sha, index, action, decision)
        steps.append(dict(body_utf8=public.decode(), body_sha256=sha(public)))
        if intent is not None:
            intents.append(intent)
        request = child_request(root, plan, f"decide_after_call_{index:02}", "decide", prior_count, prior,
            dict(goal=goal, current_steps=steps, read_intents=intents))
        value, _ = run_public(folder / f"child-decide-{index:02}", root / "public-code", request)
        if value["artifact_sha256"] != prior_sha:
            raise ValueError("actual planner used a different artifact than the handed-off current fixture state")
        decision = value["decision"]
        write(folder / f"DECISION-{index:02}.json", decision)
        action = decision["next_action"]
        if decision["status"] == "OBSERVED_GOAL_STOP":
            break
        if action is None:
            raise RuntimeError("actual public planner returned HOLD; task stops without extra probe")
    if len(steps) != 5 or decision["status"] != "OBSERVED_GOAL_STOP" or action is not None:
        raise RuntimeError("frozen task budget ended without an observed goal stop")
    value, _ = run_public(folder / f"child-continue-{final_count:02}", root / "public-code",
        child_request(root, plan, f"retain_through_call_{final_count:02}", "continue", final_count, prior))
    output_sha = artifact_save(root, final_count, value)
    restored_sha = None
    if number == 3:
        restored, _ = run_public(folder / "child-restore-14", root / "public-code",
            child_request(root, plan, "cold_restore_all_fourteen", "restore", 14, artifact_load(root, 14)))
        restored_sha = restored["artifact_sha256"]
        if restored_sha != output_sha:
            raise ValueError("final cold restore did not preserve complete actual artifact bytes")
    return dict(goal=goal, input_artifact_sha256=prior_sha, output_artifact_sha256=output_sha,
        restored_artifact_sha256=restored_sha, retained_source_count=final_count,
        functional_facts=value["artifact"]["checkpoint"]["derived"]["functional_facts"],
        final_decision=decision["status"], actual_task_steps=len(steps))


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--root", type=Path, required=True)
    parser.add_argument("--worker", type=int, choices=(1, 2, 3), required=True)
    parser.add_argument("--plan-sha256", required=True)
    args = parser.parse_args()
    wall, cpu = time.perf_counter(), time.process_time()
    try:
        details = worker(args.root, args.worker, args.plan_sha256)
        if identity() != json.loads((args.root / "PLAN.json").read_bytes())["identity"]:
            raise ValueError("owner source/runtime changed during the actual task")
        result = dict(status="COMPLETED", **details)
    except Exception as error:
        result = dict(status="FAILED", error_type=type(error).__name__, error=str(error), traceback=traceback.format_exc())
    result.update(worker=args.worker, pid=os.getpid(), self_process_cpu_seconds=time.process_time()-cpu,
        wall_seconds=time.perf_counter()-wall, native_authority=False, independent_science_n=0,
        cost_scope="owner process excluding imports/final output; nested public child CPU is excluded from this process_time")
    write(args.root / f"worker-{args.worker:02}" / "RESULT.json", result)
    sys.stdout.write(canonical(result)+"\n")
    return 0 if result["status"] == "COMPLETED" else 1


if __name__ == "__main__":
    raise SystemExit(main())
