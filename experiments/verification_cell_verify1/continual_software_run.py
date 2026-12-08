"""One fixed four-arm continued-software DEV cohort; no optional extension."""

import argparse
import json
from pathlib import Path
import time

from .continual_software_io import admit, make_plan
from .continual_software_policy import ARMS
from .continual_software_session import checkpoint, restore
from .event_memory_dev_io import read_exact, write_record
from .event_memory_dev_run import dispatch
from .model_protocol import canonical, digest, file_sha


def metrics(plan, reports):
    by_id = {row["task_id"]: row for row in reports}
    if len(by_id) != len(reports):
        raise ValueError("duplicate task reports cannot be extra samples")
    if set(by_id)-{task["task_id"] for task in plan["protocol"]["tasks"]}:
        raise ValueError("out-of-cohort outcomes cannot enter comparison")
    phases = {}
    for phase in ("seed_old", "adapt_new", "transfer_new", "retain_old"):
        planned = [task["task_id"] for task in plan["protocol"]["tasks"] if task["phase"] == phase]
        phases[phase] = {}
        for arm in ARMS:
            states = [by_id[task]["selected"][arm]["result"] if task in by_id else "unknown" for task in planned]
            if any(state not in ("pass", "failure", "unknown") for state in states):
                raise ValueError("explicit observed event state required")
            phases[phase][arm] = dict(planned_tasks=len(planned), resolved_tasks=sum(s != "unknown" for s in states),
                failures=states.count("failure"), passes=states.count("pass"), unknown=states.count("unknown"),
                failure_count_interval=[states.count("failure"), states.count("failure")+states.count("unknown")])
    paired = {}
    for other in ARMS[1:]:
        results = dict(adaptive_wins=0, adaptive_losses=0, ties=0, unknown=0)
        for task in plan["protocol"]["tasks"]:
            if task["phase"] != "transfer_new":
                continue
            row = by_id.get(task["task_id"])
            a, b = (row["selected"][arm]["result"] if row else "unknown" for arm in ("adaptive_memory", other))
            key = "unknown" if "unknown" in (a, b) else "ties" if a == b else "adaptive_wins" if a == "pass" else "adaptive_losses"
            results[key] += 1
        paired[other] = results
    return dict(phases=phases, paired_transfer_tasks=paired, independent_confirmation_samples=0,
                statistical_scope="one fixed qualitative development cohort; no population or RSI claim")


def qualification(plan, sessions, tasks, complete_stages, final_verified, choices_precede_full):
    if len(sessions) != 4 or len(tasks) != 16:
        return dict(all_planned_tasks_completed=False)
    frozen = tasks[3]["trained_operations_after"]["frozen_memory"]
    return dict(all_planned_tasks_completed=True,
        four_distinct_state_children=len({row["pid"] for row in sessions}) == 4,
        genuinely_different_sources=len({candidate["view"]["source"] for task in plan["protocol"]["tasks"] for candidate in task["public"]["candidates"]}) == 32,
        different_public_specifications=len({task["public"]["candidates"][0]["view"]["specification"] for task in plan["protocol"]["tasks"]}) == 16,
        all_original_execution_stages_complete=complete_stages == 32,
        all_choices_bound_before_full_launch=choices_precede_full,
        initial_model_data_matched=len(frozen) == 8 and tasks[3]["trained_operations_after"]["adaptive_memory"] == frozen,
        frozen_parameters_retained=all(row["trained_operations_after"]["frozen_memory"] == frozen for row in tasks[4:]),
        adaptive_keeps_old_and_learns_new=len(tasks[-1]["trained_operations_after"]["adaptive_memory"]) == 32
            and set(frozen).issubset(tasks[-1]["trained_operations_after"]["adaptive_memory"]),
        stateless_controls_have_no_training=all(not row["trained_operations_after"][arm] for row in tasks for arm in ("no_history", "public_analysis")),
        cold_states_match_previous_content=all(sessions[i]["restored_content_sha256"] == sessions[i-1]["checkpoint_content_sha256"] for i in range(1, 4)),
        later_sessions_use_updated_parameters=all(sessions[i]["initial_parameter_sha256"] == sessions[i-1]["final_parameter_sha256"] for i in range(1, 4)),
        final_readonly_replay_matches=final_verified,
        all_declared_event_exposures_preserved=tasks[-1]["memory_derived"]["recorded_operations"] == 64
            and sum(row["exposure"] for row in tasks[-1]["memory_derived"]["priors"].values()) == 64,
        within_each_arm_compute_budget=all(cost["within_arm_budget"] for row in tasks for cost in row["costs"].values()),
        static_candidate_domain_evaluations_accounted=sum(row["static_candidate_domain_evaluations"] for row in tasks) == 256,
        no_risk_or_authority_upgrade=all(row["qualified_risk"] is None and row["native_authority"] is False for row in tasks))


def run(output):
    root = Path(output).resolve()
    root.mkdir(parents=True, exist_ok=False)
    began, cpu = time.perf_counter_ns(), time.process_time_ns()
    plan = make_plan()
    plan_sha = write_record(root/"PLAN.json", plan)
    write_record(root/"RUN-ATTEMPT.json", dict(plan_sha256=plan_sha, limits=plan["protocol"]["limits"], started_unix_ns=time.time_ns()))
    sessions, workers, task_reports, predecessor, error = [], [], [], None, None
    try:
        for index in range(1, 5):
            if (time.perf_counter_ns()-began)/1e9 > plan["protocol"]["limits"]["total_wall_seconds"]:
                raise RuntimeError("frozen total wall budget exhausted; no retry")
            request = dict(schema="hepta.continual-software-session-request.v1", index=index, plan_sha256=plan_sha, predecessor=predecessor)
            request_path = root/f"SESSION-{index}-REQUEST.json"
            request_sha = write_record(request_path, request)
            worker, _ = dispatch(root, f"WORKER-{index}", "experiments.verification_cell_verify1.continual_software_session",
                ["--root", str(root), "--request", str(request_path), "--request-sha", request_sha],
                plan["protocol"]["limits"]["state_worker_timeout_seconds"], dict(role="state", plan_sha256=plan_sha, request_sha256=request_sha))
            workers.append(worker)
            if worker["status"] != "RETURNED" or worker["returncode"] != 0:
                raise RuntimeError("original state child failed; preserve all attempted work without retry")
            report = json.loads(worker["stdout"])
            report_sha = file_sha(root/f"SESSION-{index}-RESULT.json")
            if (report["pid"] != worker["child_pid"] or report["plan_sha256"] != plan_sha or report["index"] != index
                    or canonical(report) != canonical(read_exact(root/f"SESSION-{index}-RESULT.json", report_sha))):
                raise ValueError("state response differs from actual independent child")
            for row in report["task_results"]:
                task_reports.append(read_exact(root/(row["task_id"]+"-RESULT.json"), row["result_sha256"]))
            sessions.append(report)
            predecessor = dict(result_sha256=report_sha, checkpoint_sha256=report["checkpoint_sha256"])
    except Exception as failure:
        error = dict(type=type(failure).__name__, message=str(failure))
    admissions, stage_processes, read_errors = [], [], []
    choices_precede_full = True
    declared, launched, candidate_attempts = 0, 0, 0
    for task in plan["protocol"]["tasks"]:
        for stage in ("probe", "full"):
            prefix = task["task_id"]+"-"+stage
            declared += (root/(prefix+"-ATTEMPT.json")).exists()
            launched += (root/(prefix+"-PROCESS-ATTEMPT.json")).exists()
            candidate_attempts += sum((root/(prefix+f"-C{i}-ATTEMPT.json")).exists() for i in range(2))
            execution_path = root/(prefix+"-EXECUTION.json")
            if not execution_path.exists():
                continue
            try:
                execution_sha = file_sha(execution_path)
                process = read_exact(execution_path, execution_sha)
                stage_processes.append(process)
                pins = [dict(path=str(root/(prefix+f"-C{i}-ATTEMPT.json")),
                             sha256=file_sha(root/(prefix+f"-C{i}-ATTEMPT.json"))) for i in range(2)]
                admitted = admit(plan, plan_sha, root/(prefix+"-ATTEMPT.json"), process["attempt_sha256"], pins, execution_path, execution_sha)
                admissions.append(dict(task_id=task["task_id"], stage=stage, admission=admitted))
                if stage == "full":
                    choice_sha = file_sha(root/(task["task_id"]+"-CHOICES.json"))
                    launch = read_exact(root/(prefix+"-PROCESS-ATTEMPT.json"), file_sha(root/(prefix+"-PROCESS-ATTEMPT.json")))
                    choices_precede_full &= process["choices_sha256"] == choice_sha == launch["metadata"]["choices_sha256"]
            except Exception as failure:
                read_errors.append(dict(task_id=task["task_id"], stage=stage, type=type(failure).__name__, message=str(failure)))
    write_record(root/"ORIGINAL-ADMISSION-READBACK.json", dict(readonly=True, candidate_executions=0, admissions=admissions, errors=read_errors))
    final_verified = False
    if len(sessions) == 4:
        try:
            saved = read_exact(root/"SESSION-4-CHECKPOINT.json", sessions[-1]["checkpoint_sha256"])
            memory, models, history = restore(root, plan, plan_sha, saved, [task["task_id"] for task in plan["protocol"]["tasks"]])
            final_verified = digest(checkpoint(plan, plan_sha, memory, models, history)) == sessions[-1]["checkpoint_content_sha256"]
        except Exception as failure:
            read_errors.append(dict(stage="final_readonly_replay", type=type(failure).__name__, message=str(failure)))
    complete = sum(row["admission"]["admitted_complete_child"] for row in admissions)
    known_solve = sum(row["admission"]["reported_solve_attempts"] or 0 for row in admissions)
    gates = qualification(plan, sessions, task_reports, complete, final_verified, choices_precede_full)
    boundary_ok = error is None and not read_errors and all(gates.values())
    comparison = metrics(plan, task_reports)
    resolved = all(row["unknown"] == 0 for phase in comparison["phases"].values() for row in phase.values())
    transfer, retained = comparison["phases"]["transfer_new"], comparison["phases"]["retain_old"]
    supported = resolved and boundary_ok and all(transfer["adaptive_memory"]["failures"] < transfer[arm]["failures"] for arm in ("frozen_memory", "no_history")) and retained["adaptive_memory"]["failures"] <= retained["frozen_memory"]["failures"]
    comparison["predeclared_primary"] = "UNRESOLVED" if not resolved or not boundary_ok else "SUPPORTED_IN_THIS_DEV_COHORT" if supported else "NULL_IN_THIS_DEV_COHORT"
    comparison["adaptive_beats_strong_public_control"] = boundary_ok and resolved and transfer["adaptive_memory"]["failures"] < transfer["public_analysis"]["failures"]
    arm_costs = {arm: dict(inference_cpu_ns=sum(row["costs"][arm]["inference_cpu_ns"] for row in task_reports),
                          update_cpu_ns=sum(row["costs"][arm]["update_cpu_ns"] for row in task_reports),
                          inference_wall_ns=sum(row["costs"][arm]["inference_wall_ns"] for row in task_reports),
                          update_wall_ns=sum(row["costs"][arm]["update_wall_ns"] for row in task_reports)) for arm in ARMS}
    actual_wall, parent_cpu = time.perf_counter_ns()-began, time.process_time_ns()-cpu
    worker_cpu = None if any(w["waited_child_cpu_ns"] is None for w in workers) else sum(w["waited_child_cpu_ns"] for w in workers)
    common_wall = actual_wall-sum(v["inference_wall_ns"]+v["update_wall_ns"] for v in arm_costs.values())
    common_cpu = None if worker_cpu is None else parent_cpu+worker_cpu-sum(v["inference_cpu_ns"]+v["update_cpu_ns"] for v in arm_costs.values())
    costs_complete = len(task_reports) == 16
    for cost in arm_costs.values():
        cost.update(counterfactual_budget_complete=costs_complete,
                    charged_full_common_wall_ns=common_wall if costs_complete else None, charged_full_common_cpu_ns=common_cpu if costs_complete else None,
                    counterfactual_total_wall_ns=common_wall+cost["inference_wall_ns"]+cost["update_wall_ns"] if costs_complete else None,
                    counterfactual_total_cpu_ns=None if common_cpu is None or not costs_complete else common_cpu+cost["inference_cpu_ns"]+cost["update_cpu_ns"])
    result = dict(schema="hepta.continual-software-development-result.v1", status="BOUNDARY_PASS" if boundary_ok else "BOUNDARY_FAILURE",
        plan_sha256=plan_sha, error=error, read_errors=read_errors, gates=gates, comparison=comparison,
        planned_tasks=16, completed_task_reports=len(task_reports), planned_execution_stages=32,
        declared_stages=declared, execution_launch_attempts=launched, candidate_attempts=candidate_attempts,
        complete_stage_results=complete, unknown_declared_stage_results=declared-complete, not_declared_stages=32-declared,
        actual_solve_invocations=known_solve if complete == 32 else None, known_completed_solve_invocations=known_solve,
        readback_candidate_receipts=2*len(admissions), completed_session_ingested_receipts=sum(s["actual_new_observation_receipts"] for s in sessions),
        static_candidate_domain_evaluations=sum(row["static_candidate_domain_evaluations"] for row in task_reports),
        static_scalar_operations=sum(row["static_scalar_operations"] for row in task_reports),
        state_workers=workers, session_reports=sessions, arm_costs=arm_costs,
        actual_shared_wall_ns_before_summary=actual_wall, actual_parent_cpu_ns_before_summary=parent_cpu,
        actual_outer_waited_worker_cpu_ns=worker_cpu,
        execution_subtotal_cpu_ns=None if any(p["waited_child_cpu_ns"] is None for p in stage_processes) else sum(p["waited_child_cpu_ns"] for p in stage_processes),
        cost_note="outer worker CPU includes attributed descendants; execution subtotal is not additive; per-arm counterfactual budgets duplicate full common costs and must not be summed as physical compute",
        final_replay_kind="read-only original-document replay inside parent; zero additional program calls or state children",
        model_forwards=0, new_independent_confirmation_samples=0, system_net_benefit_established=False,
        qualified_risk=None, native_authority=False, adoption_status="NO_ADOPTION")
    write_record(root/"RESULT.json", result)
    return {key: result[key] for key in ("status", "actual_solve_invocations", "static_candidate_domain_evaluations", "actual_shared_wall_ns_before_summary")} | dict(primary=comparison["predeclared_primary"])


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", required=True)
    args = parser.parse_args()
    print(canonical(run(args.output)))
