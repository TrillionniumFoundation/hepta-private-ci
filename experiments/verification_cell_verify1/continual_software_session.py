"""Four shared-information controls with choices durable before full feedback."""

import argparse
import json
import os
from pathlib import Path
import time

from .continual_software_io import admit, candidate_attempt, draw_stage, read_plan
from .continual_software_policy import ARMS, advance, choose, new_model
from .event_memory_dev_io import read_exact, write_record
from .event_memory_dev_run import dispatch
from .event_scoped_memory import EventScopedMemory, _receipt
from .model_protocol import canonical, digest
from .source_memory_domain.contracts import fields


def read_stage(root, plan, plan_sha, task_id, stage, reference):
    prefix = task_id+"-"+stage
    pins = [dict(path=str(root/(prefix+f"-C{i}-ATTEMPT.json")), sha256=checksum)
            for i, checksum in enumerate(reference["candidate_attempt_sha256"])]
    result = admit(plan, plan_sha, root/(prefix+"-ATTEMPT.json"), reference["attempt_sha256"], pins,
                   root/(prefix+"-EXECUTION.json"), reference["execution_sha256"])
    stored = read_exact(root/(prefix+"-ADMISSION.json"), reference["admission_sha256"])
    if canonical(result) != canonical(stored):
        raise ValueError("stored stage admission differs from full original bytes")
    return result


def run_stage(root, plan, plan_sha, task_id, stage, choices_sha=None):
    began, cpu = time.perf_counter_ns(), time.process_time_ns()
    if stage == "full":
        if choices_sha is None:
            raise ValueError("all choices must be durable before obtaining full labels")
        choices = read_exact(root/(task_id+"-CHOICES.json"), choices_sha)
        if set(choices["choices"]) != set(ARMS) or choices["task_id"] != task_id or choices["plan_sha256"] != plan_sha:
            raise ValueError("four original same-task choices required")
    prefix = task_id+"-"+stage
    attempt = draw_stage(plan, plan_sha, task_id, stage)
    attempt_sha = write_record(root/(prefix+"-ATTEMPT.json"), attempt)
    pins = []
    for i in range(2):
        path = root/(prefix+f"-C{i}-ATTEMPT.json")
        checksum = write_record(path, candidate_attempt(attempt, attempt_sha, i))
        pins.append(dict(path=str(path), sha256=checksum))
    process, execution_sha = dispatch(root, prefix, "experiments.verification_cell_verify1.continual_software_io",
        ["--plan", str(root/"PLAN.json"), "--plan-sha", plan_sha, "--attempt", str(root/(prefix+"-ATTEMPT.json")),
         "--attempt-sha", attempt_sha, "--candidates", canonical(pins)],
        plan["protocol"]["limits"]["program_child_timeout_seconds"],
        dict(role="suite", plan_sha256=plan_sha, attempt_sha256=attempt_sha, task_id=task_id, stage=stage, choices_sha256=choices_sha))
    admission = admit(plan, plan_sha, root/(prefix+"-ATTEMPT.json"), attempt_sha, pins, root/(prefix+"-EXECUTION.json"), execution_sha)
    reference = dict(attempt_sha256=attempt_sha, candidate_attempt_sha256=[p["sha256"] for p in pins],
                     execution_sha256=execution_sha, admission_sha256=write_record(root/(prefix+"-ADMISSION.json"), admission))
    checked = read_stage(root, plan, plan_sha, task_id, stage, reference)
    return dict(reference=reference, admission=checked, child_pid=process["child_pid"], status=process["status"],
                waited_child_cpu_ns=process["waited_child_cpu_ns"], acquisition_wall_ns=time.perf_counter_ns()-began,
                acquisition_self_cpu_ns=time.process_time_ns()-cpu)


def public_input_sha(public, probes, memory):
    return digest(dict(public=public, probes=probes, previous_event_journal_sha256=digest(memory.snapshot()["journal"])))


def checkpoint(plan, plan_sha, memory, models, history):
    return dict(schema="hepta.continual-software-state.v1", plan_sha256=plan_sha,
                source_identity=dict(sources=plan["sources"], runtime=plan["runtime"]),
                memory=memory.snapshot(), models=models, history=history)


def restore(root, plan, plan_sha, saved, expected_tasks):
    fields(saved, ("schema", "plan_sha256", "source_identity", "memory", "models", "history"))
    if (saved["schema"] != "hepta.continual-software-state.v1" or saved["plan_sha256"] != plan_sha
            or saved["source_identity"] != dict(sources=plan["sources"], runtime=plan["runtime"])
            or [row["task_id"] for row in saved["history"]] != expected_tasks):
        raise ValueError("exact preceding task prefix and implementation required")
    memory = EventScopedMemory(plan["protocol"]["learning"]["event_memory_mode"], plan["protocol"]["learning"]["legacy_checkpoint_sha256"])
    models = {arm: new_model(arm) for arm in ARMS}
    tasks = {task["task_id"]: task for task in plan["protocol"]["tasks"]}
    for row in saved["history"]:
        task_id, public = row["task_id"], tasks[row["task_id"]]["public"]
        probe = read_stage(root, plan, plan_sha, task_id, "probe", row["probe"])
        for item in probe["observations"]:
            memory.observe(item["receipt"], item["receipt_content_sha256"])
        probes = {item["candidate_id"]: item["receipt"]["checks"] for item in probe["observations"]}
        choices = read_exact(root/(task_id+"-CHOICES.json"), row["choices_sha256"])
        if choices["common_input_sha256"] != public_input_sha(public, probes, memory) or set(choices["choices"]) != set(ARMS):
            raise ValueError("previous choice did not bind the same pre-outcome information")
        for arm in ARMS:
            if choices["choices"][arm]["parameter_sha256"] != digest(models[arm]["trained_operations"]):
                raise ValueError("previous choice used another learned state")
        full = read_stage(root, plan, plan_sha, task_id, "full", row["full"])
        for item in full["observations"]:
            memory.observe(item["receipt"], item["receipt_content_sha256"])
        models = {arm: advance(model, public, [r["receipt"] for r in full["observations"]]) for arm, model in models.items()}
    if canonical(checkpoint(plan, plan_sha, memory, models, saved["history"])) != canonical(saved):
        raise ValueError("checkpoint differs from original event and update replay")
    return memory, models, list(saved["history"])


def process_task(root, plan, plan_sha, task, memory, models, history):
    began, cpu = time.perf_counter_ns(), time.process_time_ns()
    task_id, public = task["task_id"], task["public"]
    write_record(root/(task_id+"-ENTRY.json"), dict(plan_sha256=plan_sha, pid=os.getpid(),
                 preceding_tasks=[row["task_id"] for row in history], before_snapshot_sha256=digest(memory.snapshot())))
    probe = run_stage(root, plan, plan_sha, task_id, "probe")
    for item in probe["admission"]["observations"]:
        memory.observe(item["receipt"], item["receipt_content_sha256"])
    probes = {item["candidate_id"]: item["receipt"]["checks"] for item in probe["admission"]["observations"]}
    common_sha = public_input_sha(public, probes, memory)
    choices, costs = {}, {}
    previous_journal = memory.snapshot()["journal"]
    fixed_inputs, fixed_models = digest([public, probes, previous_journal]), digest(models)
    for arm in ARMS:
        started, self_cpu = time.perf_counter_ns(), time.process_time_ns()
        choices[arm] = choose(models[arm], public, probes, previous_journal)
        costs[arm] = dict(inference_wall_ns=time.perf_counter_ns()-started, inference_cpu_ns=time.process_time_ns()-self_cpu)
        if digest([public, probes, previous_journal]) != fixed_inputs or digest(models) != fixed_models:
            raise ValueError("policy changed inputs or learned state during selection")
    if common_sha != public_input_sha(public, probes, memory):
        raise ValueError("policy mutated the shared pre-outcome information")
    choices_sha = write_record(root/(task_id+"-CHOICES.json"), dict(schema="hepta.continual-software-choices.v1",
        task_id=task_id, plan_sha256=plan_sha, common_input_sha256=common_sha, choices=choices, inference_costs=costs))
    full = run_stage(root, plan, plan_sha, task_id, "full", choices_sha)
    for item in full["admission"]["observations"]:
        memory.observe(item["receipt"], item["receipt_content_sha256"])
    receipts = [item["receipt"] for item in full["admission"]["observations"]]
    for arm in ARMS:
        started, self_cpu = time.perf_counter_ns(), time.process_time_ns()
        models[arm] = advance(models[arm], public, receipts)
        costs[arm].update(update_wall_ns=time.perf_counter_ns()-started, update_cpu_ns=time.process_time_ns()-self_cpu)
    history.append(dict(task_id=task_id, probe=probe["reference"], full=full["reference"], choices_sha256=choices_sha))
    saved = checkpoint(plan, plan_sha, memory, models, history)
    checkpoint_sha = write_record(root/(task_id+"-CHECKPOINT.json"), saved)
    selected = {}
    for arm, choice in choices.items():
        item = next(row for row in full["admission"]["observations"] if row["candidate_id"] == choice["candidate_id"])
        _, state = _receipt(item["receipt"], item["receipt_content_sha256"])
        checks = item["receipt"]["checks"]
        k = sum(c["kind"] == "exception" or c["actual"] != c["expected"] for c in checks) if item["admitted_complete_child"] else None
        selected[arm] = dict(candidate_id=choice["candidate_id"], public_sha256=choice["candidate_id"], result=state,
            full_event_sha256=digest(item["receipt"]["event"]), receipt_content_sha256=item["receipt_content_sha256"],
            wrong_public_domain_points=k, full_domain_size=8,
            hypothetical_iid4_any_failure=None if k is None else dict(numerator=8**4-(8-k)**4, denominator=8**4,
                joint_law="iid_with_replacement", checks=4, target="any_failure", realized_draws=0,
                qualification="read-only conditional finite-population arithmetic; no calibrated or native risk"))
    wall, self_cpu = time.perf_counter_ns()-began, time.process_time_ns()-cpu
    common_wall = wall-sum(c["inference_wall_ns"]+c["update_wall_ns"] for c in costs.values())
    common_cpu = self_cpu-sum(c["inference_cpu_ns"]+c["update_cpu_ns"] for c in costs.values())
    waited = None if probe["waited_child_cpu_ns"] is None or full["waited_child_cpu_ns"] is None else probe["waited_child_cpu_ns"]+full["waited_child_cpu_ns"]
    for cost in costs.values():
        cost.update(charged_full_shared_wall_ns=common_wall, charged_full_shared_self_cpu_ns=common_cpu,
                    charged_full_shared_child_cpu_ns=waited,
                    counterfactual_total_wall_ns=common_wall+cost["inference_wall_ns"]+cost["update_wall_ns"])
        cost["within_arm_budget"] = (cost["inference_cpu_ns"]+cost["update_cpu_ns"] <= plan["protocol"]["limits"]["per_arm_task_cpu_budget_ns"]
            and cost["inference_wall_ns"]+cost["update_wall_ns"] <= plan["protocol"]["limits"]["per_arm_task_wall_budget_ns"])
        cost["counterfactual_total_cpu_ns"] = None if waited is None else common_cpu+waited+cost["inference_cpu_ns"]+cost["update_cpu_ns"]
    report = dict(schema="hepta.continual-software-task-result.v1", task_id=task_id, phase=task["phase"], pid=os.getpid(),
        common_input_sha256=common_sha, choices_sha256=choices_sha, selected=selected, costs=costs,
        actual_shared_wall_ns_before_summary=wall, actual_self_cpu_ns_before_summary=self_cpu,
        actual_child_wait_cpu_ns=waited, shared_acquisition_wall_ns=probe["acquisition_wall_ns"]+full["acquisition_wall_ns"],
        probe_complete=probe["admission"]["admitted_complete_child"], full_complete=full["admission"]["admitted_complete_child"],
        known_solve_invocations=sum(row["admission"]["reported_solve_attempts"] or 0 for row in (probe, full)),
        actual_solve_invocations=20 if probe["admission"]["admitted_complete_child"] and full["admission"]["admitted_complete_child"] else None,
        static_candidate_domain_evaluations=sum(c["static_candidate_domain_evaluations"] for c in choices.values()),
        static_scalar_operations=sum(c["static_scalar_operations"] for c in choices.values()),
        trained_operations_after={arm: models[arm]["trained_operations"] for arm in ARMS},
        checkpoint_sha256=checkpoint_sha, memory_derived=saved["memory"]["derived"],
        qualified_risk=None, native_authority=False, adoption_status="NO_ADOPTION")
    return report, write_record(root/(task_id+"-RESULT.json"), report)


def session(root, request_path, request_sha):
    started, cpu = time.perf_counter_ns(), time.process_time_ns()
    request = read_exact(request_path, request_sha)
    fields(request, ("schema", "index", "plan_sha256", "predecessor"))
    index = request["index"]
    if request["schema"] != "hepta.continual-software-session-request.v1" or type(index) is not int or not 1 <= index <= 4:
        raise ValueError("registered independent state session required")
    if Path(request_path).resolve() != (root/f"SESSION-{index}-REQUEST.json").resolve():
        raise ValueError("original immutable session request required")
    plan_sha = request["plan_sha256"]
    plan = read_plan(root/"PLAN.json", plan_sha)
    write_record(root/f"SESSION-{index}-ENTRY.json", dict(request_sha256=request_sha, pid=os.getpid()))
    setting = plan["protocol"]["sessions"][index-1]
    if setting["predecessor"] is None:
        if request["predecessor"] is not None:
            raise ValueError("first session cannot import caller state")
        memory = EventScopedMemory(plan["protocol"]["learning"]["event_memory_mode"], plan["protocol"]["learning"]["legacy_checkpoint_sha256"])
        models, history = {arm: new_model(arm) for arm in ARMS}, []
        restored_sha = None
    else:
        previous = request["predecessor"]
        report = read_exact(root/f"SESSION-{index-1}-RESULT.json", previous["result_sha256"])
        if report["checkpoint_sha256"] != previous["checkpoint_sha256"] or report["plan_sha256"] != plan_sha:
            raise ValueError("preceding session does not match original checkpoint")
        saved = read_exact(root/f"SESSION-{index-1}-CHECKPOINT.json", previous["checkpoint_sha256"])
        prefix = [task["task_id"] for task in plan["protocol"]["tasks"][:4*(index-1)]]
        memory, models, history = restore(root, plan, plan_sha, saved, prefix)
        restored_sha = digest(saved)
    cold_wall, cold_cpu = time.perf_counter_ns()-started, time.process_time_ns()-cpu
    initial_models = {arm: digest(model["trained_operations"]) for arm, model in models.items()}
    task_results = []
    for task_id in setting["tasks"]:
        task = next(item for item in plan["protocol"]["tasks"] if item["task_id"] == task_id)
        try:
            report, checksum = process_task(root, plan, plan_sha, task, memory, models, history)
        except Exception as error:
            write_record(root/(task_id+"-FAILURE.json"), dict(error_type=type(error).__name__, error=str(error), pid=os.getpid()))
            raise
        task_results.append(dict(task_id=task_id, result_sha256=checksum))
    saved = checkpoint(plan, plan_sha, memory, models, history)
    checkpoint_sha = write_record(root/f"SESSION-{index}-CHECKPOINT.json", saved)
    read_plan(root/"PLAN.json", plan_sha)
    result = dict(schema="hepta.continual-software-session-result.v1", index=index, pid=os.getpid(), plan_sha256=plan_sha,
        task_results=task_results, checkpoint_sha256=checkpoint_sha, checkpoint_content_sha256=digest(saved),
        restored_content_sha256=restored_sha, replayed_original_tasks=4*(index-1),
        initial_parameter_sha256=initial_models, final_parameter_sha256={arm: digest(model["trained_operations"]) for arm, model in models.items()},
        cold_entry_wall_ns=cold_wall, cold_entry_self_cpu_ns=cold_cpu,
        session_wall_ns_before_summary=time.perf_counter_ns()-started, session_self_cpu_ns_before_summary=time.process_time_ns()-cpu,
        actual_new_tasks=4, actual_new_observation_receipts=16, model_forwards=0, additional_confirmation_samples=0,
        qualified_risk=None, native_authority=False, adoption_status="NO_ADOPTION")
    write_record(root/f"SESSION-{index}-RESULT.json", result)
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    for name in ("root", "request", "request-sha"):
        parser.add_argument("--"+name, required=True)
    args = parser.parse_args()
    print(canonical(session(Path(args.root), args.request, args.request_sha)))
