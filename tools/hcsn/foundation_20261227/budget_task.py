"""Evaluate the one pre-frozen budget readout on the new sixteen-scenario cohort."""

import time

_ENTRY_TIME = time.perf_counter()

import argparse
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import platform
import resource
import subprocess
import sys

import numpy as np

from .budget_controller import BudgetAwareController, PacedPDController
from .cell_task import (KnownController, StemController, _save_scenario, _summary,
                        paired_comparison, sha256, write_json)
from .compact import CompactProgrammableStem
from .plant_task import TRACE_COLUMNS, audit_trace, make_scenario, run_scenario


SOURCE = Path(__file__).resolve().parent
REPOSITORY = SOURCE.parents[2]
RESEARCH = REPOSITORY / "research/hcsn_foundation_20261227"
FREEZE_PATH = RESEARCH / "budget_controller_freeze.json"
FREEZE_SHA256 = "eaf7149210ff0d12fcf3ce2d7b5e6409facc59a96058981d3eae25286ca8b2f1"
DIAGNOSTIC_COLUMNS = ("tick", "remaining_ticks", "observed_velocity", "signed_benefit",
                      "half_l1", "unconstrained", "pacing_limit", "command")


def load_freeze(base_directory, assignment_directory):
    if sha256(FREEZE_PATH) != FREEZE_SHA256:
        raise ValueError("pre-evaluation policy/cohort freeze changed")
    freeze = json.loads(FREEZE_PATH.read_text())
    checks = {
        RESEARCH / "budget_controller_protocol.json": freeze["protocol_sha256"],
        RESEARCH / "budget_controller_assignment.json": freeze["assignment_json_sha256"],
        RESEARCH / "BUDGET_CONTROLLER_DERIVATION.md": freeze["derivation_sha256"],
        RESEARCH / "cell_task_protocol.json": freeze["original_protocol_preserved_sha256"],
        Path(base_directory) / "manifest.json": freeze["base_manifest_sha256"],
        Path(assignment_directory) / "manifest.json": freeze["assignment_manifest_sha256"]}
    checks.update({SOURCE / name: digest for name, digest in freeze["source_sha256"].items()})
    if any(sha256(path) != digest for path, digest in checks.items()):
        raise ValueError("frozen source, original protocol, assignment or base identity changed")
    if freeze["candidate_policy_calls_at_freeze"] != 0 or freeze["cohort_evaluations_at_freeze"] != 0:
        raise ValueError("cohort was not frozen before policy evaluation")
    protocol = json.loads((RESEARCH / "budget_controller_protocol.json").read_text())
    if (len(protocol["seeds"]) != 16 or [row["seed"] for row in freeze["scenarios"]] != protocol["seeds"]
            or set(protocol["seeds"]) & set(json.loads((RESEARCH / "cell_task_protocol.json").read_text())["seeds"])):
        raise ValueError("new cohort is incomplete or overlaps the old seeds")
    return protocol, freeze


def source_identities(freeze):
    names = [*freeze["source_sha256"], "budget_task.py"]
    return {name: sha256(SOURCE / name) for name in names}


def worker(arm, base_directory, assignment_directory, output):
    protocol, freeze = load_freeze(base_directory, assignment_directory)
    if arm not in protocol["arms"]:
        raise ValueError("unknown frozen arm")
    sources = source_identities(freeze)
    rows, artifacts, audits = [], [], []
    base, error, identity = None, None, None
    try:
        if arm in ("parent_compact", "budget_constant_horizon"):
            base = CompactProgrammableStem(base_directory)
            if base.model_digest != freeze["parent_model_digest"]:
                raise ValueError("parent model differs from freeze")
            identity = dict(parent_model_digest=base.model_digest,
                            parent_parameters=base.reader.manifest["counts"]["parameter_scalars"])
        for index in range(16):
            scenario = make_scenario(protocol, index)
            if scenario.identity() != freeze["scenarios"][index]["input_sha256"]:
                raise ValueError("scenario differs from the pre-evaluation freeze")
            if arm == "budget_constant_horizon":
                controller = BudgetAwareController(base, assignment_directory)
                if controller.model_digest != freeze["candidate_model_digest"]:
                    raise ValueError("installed policy differs from freeze")
                identity.update(candidate_model_digest=controller.model_digest,
                                assignment_manifest_sha256=controller.assignment_digest,
                                installed_counts=controller.reader.manifest["counts"],
                                combined_parameters=identity["parent_parameters"] + 324)
            elif arm == "parent_compact":
                controller = StemController(base, False)
            elif arm == "paced_pd":
                controller = PacedPDController(protocol)
            else:
                controller = KnownController(arm, protocol)
            diagnostics = []

            def public_only(public):
                proposed, details = controller(public)
                if arm == "budget_constant_horizon":
                    diagnostics.append([controller.last_diagnostics[key] for key in DIAGNOSTIC_COLUMNS])
                return proposed, details

            try:
                metrics, arrays = run_scenario(scenario, public_only, protocol)
                audit = audit_trace(scenario, arrays, protocol)
                if arm in ("parent_compact", "budget_constant_horizon"):
                    if not np.array_equal(arrays["features"][:, 0], arrays["trace"][:, 5]):
                        raise ValueError("proposals differ from retained actual drive readout")
                if arm == "budget_constant_horizon":
                    arrays["readout_diagnostics"] = np.asarray(diagnostics, dtype=np.float64)
                    if arrays["readout_diagnostics"].shape != (64, len(DIAGNOSTIC_COLUMNS)):
                        raise ValueError("incomplete policy diagnostics")
                    if not np.array_equal(arrays["readout_diagnostics"][:, 1], np.arange(64, 0, -1)):
                        raise ValueError("stored horizon rows were not consumed in the declared order")
                artifacts.append(_save_scenario(output.parent / f"scenario_{scenario.seed}.npz", scenario, arrays))
                rows.append(metrics)
                audits.append(audit)
            finally:
                if isinstance(controller, BudgetAwareController):
                    controller.close()
        if sources != source_identities(freeze):
            raise ValueError("source changed during the fixed evaluation")
    except Exception as exception:
        error = dict(type=type(exception).__name__, message=str(exception))
    finally:
        if base is not None:
            base.reader.close()
    usage = resource.getrusage(resource.RUSAGE_SELF)
    report = dict(
        schema="hepta.hcsn.budget-controller-arm.v1", arm=arm,
        status="completed" if error is None else "failed", error=error,
        complete_population=error is None and len(rows) == 16,
        completed_scenarios=len(rows), requested_scenarios=16,
        freeze_sha256=FREEZE_SHA256, protocol_sha256=freeze["protocol_sha256"],
        aggregate_input_sha256=freeze["aggregate_input_sha256"], source_sha256=sources,
        model=identity, scenarios=rows, summary=_summary(rows) if rows else {},
        independent_trace_audits=audits, artifacts=artifacts,
        trace_columns=list(TRACE_COLUMNS), readout_diagnostic_columns=list(DIAGNOSTIC_COLUMNS),
        worker_entry_to_report_seconds=time.perf_counter() - _ENTRY_TIME,
        process_cpu_at_report_seconds=usage.ru_utime + usage.ru_stime,
        runtime=dict(device="CPU", python=platform.python_version(), numpy=np.__version__,
                     gradient_steps=0, numerical_optimizer_calls=0, fitted_examples=0),
        future_targets_or_hidden_state_received_by_controller=False,
        semantic_generalization_measured=False, global_optimality_claimed=False,
        interpretation="fixed known-plant control-component test; all success and failure outcomes retained")
    write_json(output, report)
    return 0 if report["complete_population"] else 2


def child_cpu():
    usage = resource.getrusage(resource.RUSAGE_CHILDREN)
    return usage.ru_utime + usage.ru_stime


def run_all(base_directory, assignment_directory, output):
    base_directory, assignment_directory, output = map(Path, (base_directory, assignment_directory, output))
    base_directory, assignment_directory, output = base_directory.resolve(), assignment_directory.resolve(), output.resolve()
    for checkpoint in (base_directory, assignment_directory):
        if output == checkpoint or checkpoint in output.parents:
            raise ValueError("result must be outside immutable checkpoints")
    if output.exists():
        raise FileExistsError(output)
    protocol, freeze = load_freeze(base_directory, assignment_directory)
    output.parent.mkdir(parents=True, exist_ok=True)
    work = output.with_name(output.name + ".workers")
    work.mkdir(exist_ok=False)
    sources = source_identities(freeze)
    started, cpu_start = time.perf_counter(), child_cpu()
    reports, costs, statuses = {}, {}, {}
    env = dict(os.environ)
    for name in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS", "NUMEXPR_NUM_THREADS"):
        env[name] = "1"
    for arm in protocol["arms"]:
        directory = work / arm
        directory.mkdir()
        destination = directory / "report.json"
        command = [sys.executable, "-m", "tools.hcsn.foundation_20261227.budget_task",
                   "--base", str(base_directory), "--assignment", str(assignment_directory),
                   "--output", str(destination), "--worker-arm", arm]
        wall, cpu = time.perf_counter(), child_cpu()
        timeout = False
        with (directory / "stdout.txt").open("xb") as stdout, (directory / "stderr.txt").open("xb") as stderr:
            process = subprocess.Popen(command, cwd=REPOSITORY, env=env, stdout=stdout, stderr=stderr)
            try:
                code = process.wait(timeout=protocol["runtime"]["worker_timeout_seconds"])
            except subprocess.TimeoutExpired:
                timeout = True
                process.kill()
                code = process.wait()
        costs[arm] = dict(spawn_to_exit_wall_seconds=time.perf_counter() - wall,
                          complete_child_cpu_seconds=child_cpu() - cpu,
                          process_cold=True, os_cache_controlled=False,
                          includes="imports, frozen evidence checks, actual model/weights reads, all trajectories, audit and NPZ/JSON writes")
        statuses[arm] = dict(exit_code=code, timeout=timeout,
                             report_file=str(destination.relative_to(output.parent)),
                             stdout_sha256=sha256(directory / "stdout.txt"),
                             stderr_sha256=sha256(directory / "stderr.txt"))
        if destination.exists():
            report = json.loads(destination.read_text())
            if report["freeze_sha256"] != FREEZE_SHA256 or report["source_sha256"] != sources:
                raise ValueError("worker changed frozen sources or protocol")
            for artifact in report["artifacts"]:
                path = directory / artifact["file"]
                if sha256(path) != artifact["sha256"] or path.stat().st_size != artifact["bytes"]:
                    raise ValueError("retained worker evidence changed")
            reports[arm] = report
            statuses[arm]["report_sha256"] = sha256(destination)
    pairs = [("budget_constant_horizon", arm) for arm in protocol["arms"] if arm != "budget_constant_horizon"]
    pairs += [("paced_pd", "zero"), ("paced_pd", "parent_compact"), ("parent_compact", "zero")]
    complete = (set(reports) == set(protocol["arms"])
                and all(row["complete_population"] for row in reports.values())
                and all(row["exit_code"] == 0 and not row["timeout"] for row in statuses.values()))
    unchanged = sources == source_identities(freeze)
    result = dict(
        schema="hepta.hcsn.budget-controller-result.v1", client_date="2026-12-27",
        execution_utc=datetime.now(timezone.utc).isoformat(),
        freeze_sha256=FREEZE_SHA256, freeze=freeze, protocol=protocol,
        source_sha256=sources, source_unchanged=unchanged,
        execution_qualified=complete and unchanged, all_fixed_arms_completed=complete,
        arm_summaries={arm: value["summary"] for arm, value in reports.items()},
        arm_models={arm: value["model"] for arm, value in reports.items()},
        arm_statuses=statuses, complete_worker_costs=costs,
        paired_comparisons=[paired_comparison(reports[a], reports[b]) for a, b in pairs if a in reports and b in reports],
        total_worker_cpu_seconds=child_cpu() - cpu_start,
        orchestration_to_report_wall_seconds=time.perf_counter() - started,
        old_negative_results_preserved=True, new_candidates_evaluated=1,
        weights_or_protocol_changed_after_evaluation=False,
        semantic_generalization_measured=False, primary_rsi_foundation_candidate=False,
        quality_gate="none; all fixed-population costs and paired positive/negative differences are retained",
        outcome_source="original independent plant with original impulse, tracking and safety cost accounting")
    write_json(output, result)
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base", required=True)
    parser.add_argument("--assignment", required=True)
    parser.add_argument("--output", required=True)
    parser.add_argument("--worker-arm")
    args = parser.parse_args()
    if args.worker_arm:
        raise SystemExit(worker(args.worker_arm, args.base, args.assignment, Path(args.output)))
    result = run_all(args.base, args.assignment, args.output)
    print(json.dumps(dict(execution_qualified=result["execution_qualified"],
                          mean_costs={arm: value["total_task_cost"]["mean"] for arm, value in result["arm_summaries"].items()},
                          output=str(Path(args.output).resolve())), sort_keys=True))
    raise SystemExit(0 if result["execution_qualified"] else 2)


if __name__ == "__main__":
    main()
