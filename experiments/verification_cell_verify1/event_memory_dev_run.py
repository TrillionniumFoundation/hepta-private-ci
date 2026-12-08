"""One frozen five-suite DEV trajectory across three independent state owners."""

import argparse
import json
import os
from pathlib import Path
import signal
import subprocess
import sys
import time
try:
    import resource
except ImportError:
    resource = None

from .event_memory_dev_io import (ROOT, admit_original, draw_attempt, make_plan, read_exact,
                                 read_plan, write_record)
from .event_scoped_memory import EventScopedMemory
from .model_protocol import canonical, digest, file_sha
from .source_memory_domain.contracts import fields


def _child_cpu():
    if resource is None:
        return None
    usage = resource.getrusage(resource.RUSAGE_CHILDREN)
    return usage.ru_utime+usage.ru_stime


def dispatch(root, name, module, arguments, timeout, metadata):
    argv = [sys.executable, "-m", module, *arguments]
    write_record(root/(name+"-PROCESS-ATTEMPT.json"), dict(argv=argv, timeout_seconds=timeout,
                 metadata=metadata, parent_pid=os.getpid(), started_unix_ns=time.time_ns()))
    started, cpu_before, process = time.perf_counter_ns(), _child_cpu(), None
    result = dict(schema="hepta.event-memory-process.v1", **metadata, parent_pid=os.getpid(),
                  child_pid=None, actual_child_created=None, status="FAILED", returncode=None, stdout="", stderr="")
    try:
        process = subprocess.Popen(argv, cwd=ROOT, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                                   text=True, start_new_session=metadata["role"] == "state")
        result.update(child_pid=process.pid, actual_child_created=True)
        write_record(root/(name+"-PROCESS-STARTED.json"), dict(child_pid=process.pid, parent_pid=os.getpid(), metadata=metadata))
        try:
            result["stdout"], result["stderr"] = process.communicate(timeout=timeout)
            result["status"] = "RETURNED"
        except subprocess.TimeoutExpired:
            if metadata["role"] == "state" and hasattr(os, "killpg"):
                os.killpg(process.pid, signal.SIGKILL)
            else:
                process.kill()
            result["stdout"], result["stderr"] = process.communicate()
            result["status"] = "TIMEOUT"
        result["returncode"] = process.returncode
    except Exception as error:
        result["error"] = dict(type=type(error).__name__, message=str(error))
        if process is not None and process.poll() is None:
            if metadata["role"] == "state" and hasattr(os, "killpg"):
                os.killpg(process.pid, signal.SIGKILL)
            else:
                process.kill()
            result["stdout"], result["stderr"] = process.communicate()
            result["returncode"] = process.returncode
    finally:
        result["dispatch_wall_ns"] = time.perf_counter_ns()-started
        cpu_after = _child_cpu()
        result["waited_child_cpu_ns"] = None if cpu_before is None else round((cpu_after-cpu_before)*1e9)
        checksum = write_record(root/(name+"-EXECUTION.json"), result)
    return result, checksum


def queries(memory, plan):
    return {item["program"]+":"+item["event"]:
            memory.forecast(plan["protocol"]["programs"][item["program"]], plan["events"][item["event"]])
            for item in plan["protocol"]["queries"]}


def read_observation(root, plan, plan_sha, slot, reference):
    result = admit_original(plan, plan_sha, root/(slot+"-ATTEMPT.json"), reference["attempt_sha256"],
                            root/(slot+"-EXECUTION.json"), reference["execution_sha256"])
    stored = read_exact(root/(slot+"-OBSERVATION.json"), reference["observation_sha256"])
    if canonical(stored) != canonical(result):
        raise ValueError("stored observation differs from original attempt and execution")
    return result


def state_session(root, request_path, request_sha):
    request = read_exact(request_path, request_sha)
    fields(request, ("schema", "plan_sha256", "index", "predecessor"))
    if request["schema"] != "hepta.event-memory-state-request.v1":
        raise ValueError("registered state request required")
    plan_sha = request["plan_sha256"]
    plan = read_plan(root/"PLAN.json", plan_sha)
    index = request["index"]
    if type(index) is not int or not 1 <= index <= 3:
        raise ValueError("one frozen state session required")
    if Path(request_path).resolve() != (root/f"SESSION-{index}-REQUEST.json").resolve():
        raise ValueError("original immutable session request path required")
    session = plan["protocol"]["sessions"][index-1]
    write_record(root/f"SESSION-{index}-ENTRY.json", dict(request_sha256=request_sha, pid=os.getpid()))
    began, cpu = time.perf_counter_ns(), time.process_time_ns()
    if session["predecessor"] is None:
        if request["predecessor"] is not None:
            raise ValueError("first session cannot import a caller checkpoint")
        memory = EventScopedMemory(plan["protocol"]["memory_mode"], plan["protocol"]["legacy_checkpoint_sha256"])
        receipts = {}
    else:
        previous = request["predecessor"]
        previous_index = session["predecessor"]
        report = read_exact(root/f"SESSION-{previous_index}-RESULT.json", previous["result_sha256"])
        if report["index"] != previous_index or report["plan_sha256"] != plan_sha or report["checkpoint_sha256"] != previous["checkpoint_sha256"]:
            raise ValueError("original preceding session identity required")
        memory = EventScopedMemory.load(root/f"SESSION-{previous_index}-CHECKPOINT.json", previous["checkpoint_sha256"])
        receipts = dict(report["receipts"])
    if memory.snapshot()["source_identity"] != dict(sources=plan["sources"], runtime=plan["runtime"]):
        raise ValueError("memory source epoch differs from frozen execution")
    before = queries(memory, plan)
    prequeries, admissions = {}, {}
    slots = {slot["id"]: slot for slot in plan["protocol"]["slots"]}
    for name in session["observe"]:
        slot = slots[name]
        prequeries[name] = dict(snapshot_sha256=digest(memory.snapshot()),
            forecast=memory.forecast(plan["protocol"]["programs"][slot["program"]], plan["events"][slot["event"]]))
        write_record(root/(name+"-PREQUERY.json"), prequeries[name])
        attempt = draw_attempt(plan, plan_sha, slot)
        attempt_sha = write_record(root/(name+"-ATTEMPT.json"), attempt)
        _, execution_sha = dispatch(root, name, "experiments.verification_cell_verify1.event_memory_dev_io",
            ["--plan", str(root/"PLAN.json"), "--plan-sha", plan_sha,
             "--attempt", str(root/(name+"-ATTEMPT.json")), "--attempt-sha", attempt_sha],
            plan["protocol"]["limits"]["execution_timeout_seconds"],
            dict(role="suite", plan_sha256=plan_sha, attempt_sha256=attempt_sha))
        admission = admit_original(plan, plan_sha, root/(name+"-ATTEMPT.json"), attempt_sha,
                                   root/(name+"-EXECUTION.json"), execution_sha)
        observation_sha = write_record(root/(name+"-OBSERVATION.json"), admission)
        receipts[name] = dict(attempt_sha256=attempt_sha, execution_sha256=execution_sha, observation_sha256=observation_sha)
        checked = read_observation(root, plan, plan_sha, name, receipts[name])
        admissions[name] = dict(status=memory.observe(checked["receipt"], checked["receipt_content_sha256"]),
                               complete_child=checked["admitted_complete_child"], unknown_reason=checked["unknown_reason"])
    duplicate, hypothetical = None, None
    if session["duplicate"]:
        name = session["duplicate"]
        checked = read_observation(root, plan, plan_sha, name, receipts[name])
        snapshot_sha = digest(memory.snapshot())
        duplicate = dict(status=memory.observe(checked["receipt"], checked["receipt_content_sha256"]),
                         unchanged=snapshot_sha == digest(memory.snapshot()))
    if session["counterfactual"]:
        item, snapshot_sha = session["counterfactual"], digest(memory.snapshot())
        hypothetical = memory.counterfactual(plan["protocol"]["programs"][item["program"]], plan["events"][item["event"]], item["outcome"])
        hypothetical["snapshot_unchanged"] = snapshot_sha == digest(memory.snapshot())
    prewithdraw = queries(memory, plan)
    if session["withdraw"]:
        memory.save(root/f"SESSION-{index}-PREWITHDRAW-CHECKPOINT.json")
    for name in session["withdraw"]:
        checked = read_observation(root, plan, plan_sha, name, receipts[name])
        withdrawal = dict(protocol_sha256=plan["protocol_sha256"], operation_id=checked["receipt"]["operation_id"],
                          reason="predeclared state-mechanism withdrawal", prior_snapshot_sha256=digest(memory.snapshot()))
        evidence = write_record(root/(name+"-WITHDRAWAL.json"), withdrawal)
        memory.retract(withdrawal["operation_id"], withdrawal["reason"], evidence)
    checksum = memory.save(root/f"SESSION-{index}-CHECKPOINT.json")
    report = dict(schema="hepta.event-memory-state-worker.v1", index=index, pid=os.getpid(), plan_sha256=plan_sha,
        before=before, prequeries=prequeries, admissions=admissions, duplicate=duplicate, counterfactual=hypothetical,
        prewithdraw=prewithdraw, after=queries(memory, plan), receipts=receipts, checkpoint_sha256=checksum,
        snapshot_sha256=digest(memory.snapshot()), state_self_cpu_ns_before_summary=time.process_time_ns()-cpu,
        legacy_namespace=memory.snapshot()["legacy_namespace"],
        state_wall_ns_before_summary=time.perf_counter_ns()-began, model_forwards=0, training_or_calibration_fits=0,
        qualified_risk=None, native_authority=False, adoption_status="NO_ADOPTION")
    write_record(root/f"SESSION-{index}-RESULT.json", report)
    return report


def gates(plan, reports, admissions):
    if len(reports) != 3 or len(admissions) != 5:
        return dict(all_planned_operations_complete=False)
    first, second, third = reports
    r = first["after"]["R:A"]
    return dict(all_independent_children_complete=all(item["admitted_complete_child"] for item in admissions),
        distinct_state_processes=len({row["pid"] for row in reports}) == 3,
        three_joint_law_identities=len({digest(value) for value in plan["events"].values()}) == 3,
        first_learning_changed_numeric_value=first["before"]["R:A"]["score"] == .5 and r["score"] == 1/3,
        next_task_used_updated_state=second["prequeries"]["M_A2"]["forecast"] == first["after"]["M:A"],
        same_program_new_suite_changes_count_and_score=second["prewithdraw"]["M:A"]["content_bound_suites"] == 2
            and second["prewithdraw"]["M:A"]["score"] != second["before"]["M:A"]["score"],
        events_not_mixed=all(second["prequeries"][name]["forecast"]["event_exposure_suites"] == 0 for name in ("M_B1", "M_C1")),
        retained_prior_program_state=all(row["after"]["R:A"]["score"] == r["score"] and row["after"]["R:A"]["content_bound_suites"] == 1 for row in reports),
        duplicate_idempotent=second["duplicate"] == dict(status="IDEMPOTENT", unchanged=True),
        counterfactual_zero_credit=second["counterfactual"]["additional_observed_credit"] == 0 and second["counterfactual"]["snapshot_unchanged"],
        withdrawal_keeps_exposure=second["after"]["M:A"]["content_bound_suites"] == 1
            and second["after"]["M:A"]["exposure_suites"] == 2 and second["after"]["M:A"]["withdrawn_suites"] == 1,
        third_cold_exact=second["checkpoint_sha256"] == third["checkpoint_sha256"] and second["after"] == third["after"],
        full_exposure_partitions=all(value["exposure_suites"] == sum(value[key] for key in
            ("content_bound_suites", "unknown_suites", "conflicted_suites", "withdrawn_suites"))
            and value["event_exposure_suites"] == sum(value[key] for key in
            ("event_prior_suites", "event_unknown_suites", "event_conflicted_suites", "event_withdrawn_suites"))
            for row in reports for value in row["after"].values()),
        legacy_remains_unbound=all(row["legacy_namespace"] == dict(
            checkpoint_sha256=plan["protocol"]["legacy_checkpoint_sha256"], event_status="UNBOUND",
            copied_labels=0, calibration_reused=False) for row in reports),
        no_risk_or_native_upgrade=all(value["qualified_risk"] is None and value["native_authority"] is False for row in reports for value in row["after"].values()))


def run(output):
    root = Path(output).resolve()
    root.mkdir(parents=True, exist_ok=False)
    began, cpu = time.perf_counter_ns(), time.process_time_ns()
    plan = make_plan()
    plan_sha = write_record(root/"PLAN.json", plan)
    write_record(root/"RUN-ATTEMPT.json", dict(plan_sha256=plan_sha, limits=plan["protocol"]["limits"], started_unix_ns=time.time_ns()))
    reports, workers, predecessor, error = [], [], None, None
    try:
        for index in range(1, 4):
            if (time.perf_counter_ns()-began)/1e9 > plan["protocol"]["limits"]["total_wall_seconds"]:
                raise RuntimeError("frozen total wall budget exhausted")
            request = dict(schema="hepta.event-memory-state-request.v1", plan_sha256=plan_sha, index=index, predecessor=predecessor)
            request_path = root/f"SESSION-{index}-REQUEST.json"
            request_sha = write_record(request_path, request)
            # Only this immutable request and its pinned predecessor enter the worker.
            process, _ = dispatch(root, f"WORKER-{index}", "experiments.verification_cell_verify1.event_memory_dev_run",
                ["--session-root", str(root), "--request", str(request_path), "--request-sha", request_sha], 30,
                dict(role="state", plan_sha256=plan_sha, request_sha256=request_sha))
            workers.append(process)
            if process["status"] != "RETURNED" or process["returncode"] != 0:
                raise RuntimeError("state worker outcome incomplete; preserve original attempt, no retry")
            report = json.loads(process["stdout"])
            if report["pid"] != process["child_pid"] or report["plan_sha256"] != plan_sha:
                raise ValueError("state response belongs to another original child")
            report_sha = file_sha(root/f"SESSION-{index}-RESULT.json")
            if canonical(report) != canonical(read_exact(root/f"SESSION-{index}-RESULT.json", report_sha)):
                raise ValueError("state result file differs from independent response")
            reports.append(report)
            predecessor = dict(result_sha256=report_sha, checkpoint_sha256=report["checkpoint_sha256"])
    except Exception as failure:
        error = dict(type=type(failure).__name__, message=str(failure))
    admissions, executions, read_errors = [], [], []
    for slot in plan["protocol"]["slots"]:
        name = slot["id"]
        path = root/(name+"-EXECUTION.json")
        if path.exists():
            try:
                checksum = file_sha(path)
                execution = read_exact(path, checksum)
                executions.append(execution)
                admissions.append(admit_original(plan, plan_sha, root/(name+"-ATTEMPT.json"), execution["attempt_sha256"], path, checksum))
            except Exception as failure:
                read_errors.append(dict(slot=name, type=type(failure).__name__, message=str(failure)))
    qualification = gates(plan, reports, admissions)
    known_solve = sum(item["reported_solve_attempts"] or 0 for item in admissions)
    declared = sum((root/(slot["id"]+"-ATTEMPT.json")).exists() for slot in plan["protocol"]["slots"])
    launched = sum((root/(slot["id"]+"-PROCESS-ATTEMPT.json")).exists() for slot in plan["protocol"]["slots"])
    unknown = declared-sum(item["admitted_complete_child"] for item in admissions)
    result = dict(schema="hepta.event-memory-dev-result.v1", status="BOUNDARY_PASS" if error is None and not read_errors and all(qualification.values()) else "BOUNDARY_FAILURE",
        plan_sha256=plan_sha, gates=qualification, error=error, read_errors=read_errors, state_workers=workers,
        planned_suites=5, declared_suites=declared, not_declared_suites=5-declared,
        execution_launch_attempts=launched, execution_result_files=len(executions), unknown_suite_results=unknown,
        actual_solve_invocations=known_solve if len(admissions) == 5 and unknown == 0 else None, known_completed_solve_invocations=known_solve,
        planned_solve_upper_bound=20, fresh_observation_receipts=len(admissions),
        outer_worker_wait_cpu_ns=sum(row["waited_child_cpu_ns"] for row in workers) if all(row["waited_child_cpu_ns"] is not None for row in workers) else None,
        execution_child_wait_cpu_ns=sum(row["waited_child_cpu_ns"] for row in executions) if all(row["waited_child_cpu_ns"] is not None for row in executions) else None,
        parent_cpu_ns_before_summary=time.process_time_ns()-cpu, wall_ns_before_summary=time.perf_counter_ns()-began,
        cpu_note="outer waited worker usage includes any descendant usage reported by OS; do not add execution subtotal again",
        model_forwards=0, training_or_calibration_fits=0, new_independent_confirmation_samples=0,
        qualified_risk=None, native_authority=False, adoption_status="NO_ADOPTION")
    write_record(root/"RESULT.json", result)
    return {key: result[key] for key in ("status", "actual_solve_invocations", "unknown_suite_results", "wall_ns_before_summary")}


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--output")
    mode.add_argument("--session-root")
    parser.add_argument("--request")
    parser.add_argument("--request-sha")
    args = parser.parse_args()
    if args.output:
        result = run(args.output)
    else:
        result = state_session(Path(args.session_root), Path(args.request), args.request_sha)
    print(canonical(result))
