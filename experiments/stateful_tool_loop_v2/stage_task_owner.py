"""One create-only five-call task; every decision is a fresh full-v3 child."""

import argparse
import json
import os
from pathlib import Path
import resource
import sys
import time
import traceback

from experiments.stateful_tool_cas_v2 import store
from .common import canonical, sha
from .owner_worker import actual_tool
from .public_process import copy_public, run_public, save_raw, validate_copy, write
from .stage_planner_child import REQUEST
from .stage_planner_identity import SCHEMA
from .stage_task_io import implementation, make_plan, original_artifact, source_archive


EXPECTED_STATUS = ("CONDITIONAL_STAGE_PROPOSAL", "AWAIT_FRESH_STAGE_READ",
    "CONDITIONAL_COMMIT_PROPOSAL", "AWAIT_FRESH_GOAL_READ", "OBSERVED_GOAL_STOP")


def run(root, original_path):
    root.mkdir(mode=0o700)
    wall = time.perf_counter()
    child_before = resource.getrusage(resource.RUSAGE_CHILDREN)
    failure, plan_sha, plan, pinned = None, None, None, None
    decisions, children, gates = [], [], {}
    original, artifact, history = None, None, None
    try:
        for name in ("owner", "public", "inputs", "worker"):
            (root / name).mkdir(mode=0o700)
        pinned = implementation()
        original, artifact, history = original_artifact(original_path)
        save_raw(root / "inputs/ORIGINAL-ARTIFACT.json", original)
        public_identity = copy_public(root / "public-code", SCHEMA)
        if public_identity != pinned["consumer"]:
            raise ValueError("actual thirteen-file child differs from the frozen consumer")
        plan = make_plan(root, original, artifact, history, pinned)
        plan["frozen_sources"] = source_archive(root, pinned)
        if implementation() != pinned:
            raise ValueError("owner source changed before the task plan was sealed")
        plan_sha = write(root / "PLAN.json", plan)
        write(root / "owner/INITIAL-SNAPSHOT.json", store.owner_snapshot(root / "world.sqlite"))
        steps, intents, decision = [], [], None
        action = dict(operation="read", arguments=dict(object_key="a"))
        for index in range(1, 6):
            public, intent = actual_tool(root, root / "worker", plan, plan_sha, index, action, decision)
            steps.append(dict(body_utf8=public.decode("ascii"), body_sha256=sha(public)))
            if intent is not None:
                intents.append(intent)
            payload = dict(schema=REQUEST, operation_id=f"actual_fresh_v3_decide_{index}", mode="decide",
                expected_identity=public_identity, original_artifact_utf8=original.decode("ascii"),
                original_artifact_sha256=sha(original), goal=plan["goal"], current_steps=steps,
                read_intents=intents)
            value, process = run_public(root / "worker" / f"child-{index:02}", root / "public-code", payload)
            children.append(process)
            if (value["retained_artifact_utf8"].encode("ascii") != original
                    or value["retained_artifact_sha256"] != plan["artifact_sha256"]
                    or len(value["actual_source_read_manifest"]) != 14
                    or len(value["actual_window_read_manifest"]) != 2
                    or len(value["actual_task_read_manifest"]) != index
                    or value["consumer_identity"] != public_identity):
                raise ValueError("new actual child omitted original memory or current task prefix")
            decision = value["decision"]
            write(root / "worker" / f"DECISION-{index:02}.json", decision)
            decisions.append(decision)
            if decision["status"] != EXPECTED_STATUS[index-1]:
                raise RuntimeError("actual decision stopped or disagreed with the one-task allocation; no retry")
            action = decision["next_action"]
        final = store.owner_snapshot(root / "world.sqlite")
        write(root / "owner/FINAL-SNAPSHOT.json", final)
        audits = [json.loads((root / "owner" / f"ADMISSION-{i:02}.json").read_bytes()) for i in range(1, 6)]
        gates = dict(
            actual_five_distinct_new_exposures=final["requests"] == final["exposures"] == 5
                and len({a["source_id"] for a in audits}) == 5
                and [a["exposure"] for a in audits] == [1, 2, 3, 4, 5],
            original_journal_joins=all(a["journal_join"] == "exact_complete_record" for a in audits),
            actual_final_goal_and_clean_stage=final["world"] == [dict(object_key="a", value=34,
                version=1, stage_revision=2, staged_value=None, staged_base=None)],
            final_stop_from_actual_fresh_read=decisions[-1]["status"] == "OBSERVED_GOAL_STOP" and action is None,
            five_fresh_completed_consumers=len(children) == len({p["pid"] for p in children}) == 5
                and all(p["returncode"] == 0 and p["response_status"] == "COMPLETED" for p in children),
            complete_original_retained=Path(original_path).read_bytes() == original
                and (root / "inputs/ORIGINAL-ARTIFACT.json").read_bytes() == original,
            only_thirteen_public_files=len(validate_copy(root / "public-code", public_identity)) == 13,
            source_runtime_unchanged=implementation() == pinned,
            zero_retries_and_no_extra_tool_calls=len(list((root / "worker").glob("ATTEMPT-*.json"))) == 5)
    except Exception as error:
        failure = dict(error_type=type(error).__name__, error=str(error), traceback=traceback.format_exc())
    processes, process_record_errors = [], []
    for path in sorted(root.glob("worker/child-*/PROCESS.json")):
        try:
            processes.append(json.loads(path.read_bytes()))
        except (OSError, ValueError) as error:
            process_record_errors.append(dict(path=path.relative_to(root).as_posix(),
                error_type=type(error).__name__, error=str(error)))
    if process_record_errors and failure is None:
        failure = dict(error_type="OriginalProcessRecordUnavailable",
                       error="original child record retained but could not be read; no retry")
    child_after = resource.getrusage(resource.RUSAGE_CHILDREN)
    child_cpu = child_after.ru_utime + child_after.ru_stime - child_before.ru_utime - child_before.ru_stime
    root_cpu = time.process_time()
    result = dict(schema="hepta.full-v3-actual-current-task-result.v1",
        status="BOUNDARY_PASS" if failure is None and gates and all(gates.values()) else "FAILED",
        failure=failure, gates=gates, plan_sha256=plan_sha, owner_pid=os.getpid(),
        artifact_sha256=None if original is None else sha(original),
        actual_tool_attempts=len(list(root.glob("worker/ATTEMPT-*.json"))),
        actual_tool_returns=len(list(root.glob("worker/TOOL-RETURN-*.json"))),
        actual_public_children=len(list(root.glob("worker/child-*/LAUNCH.json"))), original_processes=processes,
        original_process_record_errors=process_record_errors,
        decision_statuses=[d["status"] for d in decisions],
        known_completed_original_state_restorations=1 if artifact is not None else 0,
        known_completed_owner_derivation_evaluations=None if artifact is None
            else artifact["checkpoint"]["derived"]["arithmetic_function_evaluations"],
        known_returned_consumer_arithmetic_evaluations=sum(d["checkpoint_arithmetic_function_evaluations"]
            + d["conditional_arithmetic_evaluations"] for d in decisions),
        any_unreconciled_partial_consumer_compute=len(processes) != len(decisions) or bool(process_record_errors),
        actual_new_task_completed=failure is None and bool(gates) and all(gates.values()),
        root_process_cpu_seconds_through_accounting=root_cpu,
        complete_reaped_child_cpu_seconds=child_cpu,
        total_observed_cpu_seconds=root_cpu+child_cpu, run_wall_seconds=time.perf_counter()-wall,
        cost_scope="root process CPU includes imports; run wall starts after imports; child rusage includes every reaped cold child once; wrapper records complete wall",
        new_fits=0, new_training_labels=0, neural_forwards=0, original_artifact_changed=False,
        fixed_public_mapping=True, native_authority=False, independent_science_n=0,
        qualified_risk=None, adoption="NO_ADOPTION", automatic_retry=False)
    write(root / "RESULT.json", result)
    return result


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--root", type=Path, required=True)
    parser.add_argument("--original-artifact", type=Path, required=True)
    args = parser.parse_args()
    result = run(args.root, args.original_artifact)
    sys.stdout.write(canonical(result)+"\n")
    return 0 if result["status"] == "BOUNDARY_PASS" else 1


if __name__ == "__main__":
    raise SystemExit(main())
