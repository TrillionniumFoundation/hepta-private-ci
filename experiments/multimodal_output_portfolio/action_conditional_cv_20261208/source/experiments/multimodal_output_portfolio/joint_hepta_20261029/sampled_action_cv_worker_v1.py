"""Actual execute/replay/model-step/critic-step for one paired study run.

Each run is a complete new admission. A recovery file is retained after each
committed update, but this owner never retries or automatically resumes an
unknown request. A failed row rejects its full five-request update.
"""

from dataclasses import asdict
import json
import os
from pathlib import Path
import resource
import time
import traceback

import torch

from .mechanism_data import batch
from .model import tensor_digest
from .predictable_baseline_v3 import HistoricalResidualBaseline
from .sampled_action_cv_checkpoint_v1 import checkpoint, restore_checkpoint
from .sampled_action_cv_contract_v1 import (
    import_historical_endpoint,
    pinned_json,
    read_historical_inputs,
    runtime_identity,
    sha,
    verify_source,
)
from .sampled_action_cv_critic_v1 import (
    ActionValueCritic,
    critic_progress,
    fit_completed_batch,
    freeze_critic,
    make_critic_optimizer,
)
from .sampled_action_cv_execution_v1 import RestorationObserver
from .sampled_action_cv_plan_v1 import (
    ACTION_COEFFICIENTS,
    ANCESTORS,
    ANCESTOR_MANIFEST_SHA256,
    BATCH_SIZE,
    HISTORICAL_REGISTRY,
    HORIZON,
    INITIAL_MODEL_SHA256,
    LOGMASS_KERNEL,
    LOGMASS_SOURCE,
    NUMERIC_CALL_BINDINGS,
    NUMERIC_PROTOCOL,
    QUALIFICATION_SCHEDULE,
    UPDATES,
    all_runs,
    identity,
    protocol,
    run_id,
    update_cases,
    validate_update_population,
)
from .sampled_action_cv_replay_v1 import replay_with_action_nodes
from .sampled_action_cv_runtime_v1 import execute_sampled
from .sampled_action_cv_update_v1 import apply_update
from .sampled_branch_worker_v3 import _verify_actual_record
from .sampled_training_checkpoint_v3 import save_torch, write_json
from .sampled_training_update_v3 import frozen_digest, make_optimizer


SCHEMA = "hepta.action-conditional-cv-training-worker.v1"
QUALIFICATION_SCHEMA = "hepta.action-conditional-cv-complete-qualification.v1"


def cpu_seconds():
    value = resource.getrusage(resource.RUSAGE_SELF)
    return value.ru_utime + value.ru_stime


def append_record(stream, value):
    stream.write(json.dumps(value, sort_keys=True, allow_nan=False) + "\n")
    stream.flush()
    os.fsync(stream.fileno())


def _initial_entry(registry, ancestor):
    matches = [
        row
        for row in registry["models"]
        if row["kind"] == "initial" and row["ancestor"] == ancestor
    ]
    if (
        len(matches) != 1
        or matches[0]["model_sha256"] != INITIAL_MODEL_SHA256[ancestor]
    ):
        raise ValueError(
            "The exact original complete initial tensor packet is required"
        )
    return matches[0]


def _input(public, target):
    return {
        key: value if key == "tokens" else value.double()
        for key, value in public.items()
    }, target


def _row(case, directory, record):
    return {
        "case": asdict(case),
        "case_id": case.case_id,
        "failure": record["failure"],
        "episode": str(directory),
        "trajectory_sha256": sha(directory / "TRAJECTORY.json"),
        "audit_close_sha256": sha(directory / "AUDIT_CLOSE.json"),
        "observed_utility": record["observed_utility"],
        "service_only_return": record["service_only_return"],
        "net_with_audit_close": record["net_with_audit_close"],
        "actions": [row["selected_action"] for row in record["actions"]],
        "content_transitions": len(record["core_trace_files"]),
    }


def train_run(
    registry_path,
    initial_entry,
    source,
    directory,
    ancestor,
    arm,
    replicate,
    *,
    qualification=False,
    qualification_sha256=None,
):
    started, started_cpu = time.perf_counter(), cpu_seconds()
    directory = Path(directory)
    directory.mkdir(parents=True, exist_ok=False)
    identifier = run_id(ancestor, arm, replicate, qualification=qualification)
    steps = 2 if qualification else UPDATES
    binding = {
        "schema": SCHEMA,
        "run_id": identifier,
        "source_sha256": source["manifest_sha256"],
        "protocol_sha256": identity(protocol()),
        "historical_registry_sha256": HISTORICAL_REGISTRY,
        "initial_packet_sha256": initial_entry["packet_sha256"],
        "initial_model_sha256": initial_entry["model_sha256"],
        "qualification": qualification,
        "qualification_sha256": qualification_sha256,
        "runtime": runtime_identity(),
    }
    planned = [
        case
        for update in range(steps)
        for case in update_cases(
            ancestor, arm, replicate, update, qualification=qualification
        )
    ]
    write_json(
        directory / "RUN_PLAN.json",
        {
            "binding": binding,
            "planned_cases": [asdict(case) for case in planned],
            "planned_case_ids": [case.case_id for case in planned],
            "model_initialization": "strict original initial packet tensors under explicit new logmass owner",
            "critic_initialization": "zeros, no random draws",
            "action_coefficient_schedule": list(QUALIFICATION_SCHEDULE)
            if qualification
            else [ACTION_COEFFICIENTS[arm]] * steps,
            "checkpoint_exports": [0, steps] if qualification else [0, 8, 16, 24, 32],
            "recovery": "complete committed checkpoints retained; no automatic resume/retry entry",
            "partial_endpoint_is_formal": False,
        },
    )
    model = optimizer = critic = critic_optimizer = history = progress = None
    completed, updates, attempted, returned_ids, failures = 0, [], [], [], []
    optimizer_counts = {
        "model_started": 0,
        "model_returned": 0,
        "critic_started": 0,
        "critic_returned": 0,
    }
    data, active_rows, active_cases = {}, [], ()
    latest, initial, frozen_initial, restoration = None, None, None, None
    phase = "initial_weight_import"
    try:
        model, groups, imported = import_historical_endpoint(
            registry_path, initial_entry
        )
        initial = tensor_digest(model.state_dict())
        if initial != INITIAL_MODEL_SHA256[ancestor]:
            raise ValueError(
                "Initial tensor weights differ from the four registered ancestors"
            )
        write_json(directory / "IMPORT.json", imported)
        optimizer = make_optimizer(groups)
        critic = ActionValueCritic()
        critic_optimizer = make_critic_optimizer(critic)
        progress = critic_progress()
        history = HistoricalResidualBaseline(strength=1.0)
        frozen_initial = frozen_digest(model)
        global_rng = tensor_digest(torch.get_rng_state())
        write_json(
            directory / "PARAMETERS.json",
            {
                "model_groups": {
                    name: [key for key, _ in values] for name, values in groups.items()
                },
                "model_group_elements": {
                    name: sum(parameter.numel() for _, parameter in values)
                    for name, values in groups.items()
                },
                "auxiliary_critic": {
                    "config": critic.config,
                    "elements": sum(p.numel() for p in critic.parameters()),
                },
                "global_rng_sha256": global_rng,
            },
        )
        for name in ("inputs", "updates", "checkpoints"):
            (directory / name).mkdir()
        phase = "initial_checkpoint"
        latest = checkpoint(
            directory / "checkpoints",
            model,
            optimizer,
            critic,
            critic_optimizer,
            progress,
            history,
            0,
            binding,
            [],
            exported=True,
        )
        with (
            (directory / "ATTEMPTS.jsonl").open("x") as attempts,
            (directory / "OPTIMIZER_EVENTS.jsonl").open("x") as optimizer_events,
        ):
            for update in range(steps):
                phase = "freeze_prior_history_and_critic"
                active_cases = update_cases(
                    ancestor, arm, replicate, update, qualification=qualification
                )
                active_rows, requests = [], []
                destination = directory / "updates" / f"update-{update:04d}"
                destination.mkdir()
                model_before = tensor_digest(model.state_dict())
                snapshot = history.begin_update(update, BATCH_SIZE)
                frozen = freeze_critic(
                    critic,
                    progress,
                    {
                        "update": update,
                        "run_id": identifier,
                        "source_sha256": source["manifest_sha256"],
                        "model_sha256": model_before,
                        "baseline_sha256": identity(snapshot.receipt()),
                        "baseline_mean": float(snapshot.mean),
                    },
                )
                write_json(destination / "BASELINE.json", snapshot.receipt())
                write_json(destination / "FROZEN_CRITIC.json", frozen.receipt)
                frozen_file = save_torch(
                    destination / "FROZEN_CRITIC.pt",
                    {
                        "receipt": frozen.receipt,
                        "receipt_sha256": frozen.receipt_sha256,
                        "parameters": frozen.predictor.state_dict(),
                    },
                )
                write_json(
                    destination / "PLANNED.json",
                    [asdict(case) for case in active_cases],
                )
                for case in active_cases:
                    phase = "request_preflight"
                    episode_dir = destination / f"episode-{case.position:02d}"
                    append_record(
                        attempts,
                        {
                            "event": "request_started",
                            "case": asdict(case),
                            "case_id": case.case_id,
                            "episode": str(episode_dir),
                            "frozen_critic_sha256": frozen.receipt_sha256,
                        },
                    )
                    attempted.append(case.case_id)
                    if case.source_id not in data:
                        public, target = _input(
                            *batch([case.source_id], case.namespace)
                        )
                        data[case.source_id] = (public, target)
                        pin = save_torch(
                            directory / "inputs" / f"source-{case.source_id:03d}.pt",
                            {
                                "namespace": case.namespace,
                                "source_id": case.source_id,
                                "public": public,
                                "target": target,
                            },
                        )
                        write_json(
                            directory / "inputs" / f"source-{case.source_id:03d}.json",
                            {
                                "sha256": pin,
                                "public_sha256": tensor_digest(public),
                                "target_sha256": tensor_digest(target),
                            },
                        )
                    public, target = data[case.source_id]
                    observer = RestorationObserver(
                        target, namespace=case.namespace, source_id=case.source_id
                    )
                    phase = "actual_execution"
                    with torch.no_grad():
                        episode = execute_sampled(
                            model,
                            public,
                            observer,
                            episode_dir,
                            seed=case.seed,
                            source_id=case.source_id,
                            initial_credits=case.budget,
                            horizon=HORIZON,
                            strategy="dynamic",
                            resource_observation="logical_zero",
                            learning_baseline=snapshot,
                        )
                    # Record actual return separately from successful update commit.
                    returned_ids.append(case.case_id)
                    row = _row(case, episode_dir, episode.record)
                    active_rows.append(row)
                    append_record(attempts, {"event": "request_returned", **row})
                    requests.append(
                        (public, target, observer, episode_dir, episode.record)
                    )
                phase = "complete_population_and_actual_files"
                population = validate_update_population(
                    active_rows,
                    ancestor,
                    arm,
                    replicate,
                    update,
                    qualification=qualification,
                )
                write_json(destination / "ROWS.json", active_rows)
                write_json(destination / "POPULATION.json", population)
                if population["failures"]:
                    raise ValueError(
                        "A returned failure rejects its complete five-request update"
                    )
                for _, _, _, episode_dir, record in requests:
                    _verify_actual_record(episode_dir, record)
                if tensor_digest(model.state_dict()) != model_before:
                    raise ValueError("Actual requests changed pre-update model weights")
                frozen.validate()
                phase = "complete_differentiable_replay"
                captures = [
                    replay_with_action_nodes(model, public, observer, path, frozen)
                    for public, _, observer, path, _ in requests
                ]
                targets = [target for _, target, _, _, _ in requests]
                coefficient = (
                    QUALIFICATION_SCHEDULE[update]
                    if qualification
                    else ACTION_COEFFICIENTS[arm]
                )

                def optimizer_event(owner, event):
                    key = owner + "_" + event
                    if key not in optimizer_counts:
                        raise ValueError("Unknown optimizer journal event")
                    optimizer_counts[key] += 1
                    append_record(
                        optimizer_events,
                        {
                            "update": update,
                            "owner": owner,
                            "event": event,
                            "counts": dict(optimizer_counts),
                        },
                    )

                phase = "common_scalar_model_optimizer"
                statistics, values, supervision = apply_update(
                    model,
                    optimizer,
                    groups,
                    captures,
                    targets,
                    snapshot,
                    frozen,
                    coefficient=coefficient,
                    case_ids=[case.case_id for case in active_cases],
                    qualify=qualification,
                    persist_raw_core=lambda raw: save_torch(
                        destination / "RAW_CORE_GRADIENTS.pt", raw
                    ),
                    optimizer_event=optimizer_event,
                )
                phase = "retain_detached_critic_supervision"
                supervision_pin = save_torch(
                    destination / "CRITIC_SUPERVISION.pt", supervision
                )
                phase = "critic_fit_after_model_step"
                next_progress, critic_receipt = fit_completed_batch(
                    critic,
                    critic_optimizer,
                    progress,
                    frozen,
                    supervision,
                    model,
                    statistics,
                    optimizer_event=optimizer_event,
                )
                write_json(destination / "CRITIC_FIT.json", critic_receipt)
                phase = "commit_complete_prior_history"
                history.commit(snapshot, values)
                progress = next_progress
                completed += 1
                if tensor_digest(torch.get_rng_state()) != global_rng:
                    raise ValueError("Training consumed unowned global randomness")
                receipt = {
                    "update": update,
                    "completed_updates": completed,
                    "population": population,
                    "statistics": statistics,
                    "committed_history_values": list(values),
                    "history": history.state(),
                    "model_before_sha256": model_before,
                    "model_after_sha256": tensor_digest(model.state_dict()),
                    "frozen_critic_file_sha256": frozen_file,
                    "frozen_critic_receipt_sha256": frozen.receipt_sha256,
                    "critic_supervision_sha256": supervision_pin,
                    "critic_fit_sha256": sha(destination / "CRITIC_FIT.json"),
                    "critic_progress": progress,
                    "raw_core_gradient_sha256": sha(
                        destination / "RAW_CORE_GRADIENTS.pt"
                    ),
                    "global_rng_unchanged": True,
                }
                write_json(destination / "UPDATE.json", receipt)
                updates.append(receipt)
                phase = "committed_checkpoint"
                prefix = [
                    {
                        "update": row["update"],
                        "sha256": sha(
                            directory
                            / "updates"
                            / f"update-{row['update']:04d}"
                            / "UPDATE.json"
                        ),
                    }
                    for row in updates
                ]
                latest = checkpoint(
                    directory / "checkpoints",
                    model,
                    optimizer,
                    critic,
                    critic_optimizer,
                    progress,
                    history,
                    completed,
                    binding,
                    prefix,
                    exported=completed
                    in ({steps} if qualification else {8, 16, 24, 32}),
                    previous=latest,
                )
                print(
                    json.dumps(
                        {
                            "event": "update_committed",
                            "run_id": identifier,
                            "completed": completed,
                            "total": steps,
                            "action_coefficient": coefficient,
                            "service_ce": statistics["actual_service_ce"],
                        }
                    ),
                    flush=True,
                )
        if qualification:
            phase = "strict_complete_checkpoint_roundtrip"
            restored, restored_groups, _ = import_historical_endpoint(
                registry_path, initial_entry
            )
            restored_optimizer = make_optimizer(restored_groups)
            restored_critic = ActionValueCritic()
            restored_critic_optimizer = make_critic_optimizer(restored_critic)
            restored_history = HistoricalResidualBaseline(strength=1.0)
            count, restored_progress = restore_checkpoint(
                directory / "checkpoints" / latest["path"],
                latest["sha256"],
                restored,
                restored_optimizer,
                restored_critic,
                restored_critic_optimizer,
                restored_history,
                binding,
                prefix,
            )
            # Completed checkpoints intentionally omit transient .grad. Both
            # model owners clear it before every next autograd assignment;
            # exercise that real boundary here without another forward/step.
            optimizer.zero_grad(set_to_none=True)
            restored_optimizer.zero_grad(set_to_none=True)
            critic_optimizer.zero_grad(set_to_none=True)
            restored_critic_optimizer.zero_grad(set_to_none=True)
            restoration = {
                "completed_updates": count,
                "model_equal": tensor_digest(restored.state_dict())
                == tensor_digest(model.state_dict()),
                "model_Adam_equal": tensor_digest(restored_optimizer.state_dict())
                == tensor_digest(optimizer.state_dict()),
                "critic_equal": tensor_digest(restored_critic.state_dict())
                == tensor_digest(critic.state_dict()),
                "critic_Adam_equal": tensor_digest(
                    restored_critic_optimizer.state_dict()
                )
                == tensor_digest(critic_optimizer.state_dict()),
                "critic_progress_equal": restored_progress == progress,
                "history_equal": restored_history.state() == history.state(),
                "global_RNG_equal": tensor_digest(torch.get_rng_state()) == global_rng,
                "complete_prefix_equal": True,
                "next_update_cleared_model_gradients_equal": tensor_digest(
                    {name: p.grad for name, p in restored.named_parameters()}
                )
                == tensor_digest(
                    {name: p.grad for name, p in model.named_parameters()}
                ),
                "next_update_cleared_critic_gradients_equal": tensor_digest(
                    {name: p.grad for name, p in restored_critic.named_parameters()}
                )
                == tensor_digest(
                    {name: p.grad for name, p in critic.named_parameters()}
                ),
            }
            if count != steps or any(
                value is not True
                for key, value in restoration.items()
                if key != "completed_updates"
            ):
                raise ValueError(
                    "Complete model/critic/double-Adam/history/RNG checkpoint differs"
                )
            write_json(directory / "RESTORE.json", restoration)
    except Exception as exception:
        failure = {
            "phase": phase,
            "exception": type(exception).__name__,
            "message": str(exception),
            "traceback": traceback.format_exc(),
            "completed_updates": completed,
            "planned_active_cases": [asdict(case) for case in active_cases],
            "returned_active_cases": active_rows,
        }
        failures.append(failure)
        write_json(directory / "FAILURE.json", failure)
        save_torch(
            directory / "FAILED_STATE.pt",
            {
                "binding": binding,
                "completed_updates": completed,
                "model": None if model is None else model.state_dict(),
                "optimizer": None if optimizer is None else optimizer.state_dict(),
                "critic": None if critic is None else critic.state_dict(),
                "critic_optimizer": None
                if critic_optimizer is None
                else critic_optimizer.state_dict(),
                "critic_progress": progress,
                "history": None if history is None else history.state(),
                "open_baseline": None
                if history is None or history._active is None
                else history._active.receipt(),
                "global_rng_state": torch.get_rng_state(),
            },
        )
    result = {
        "schema": SCHEMA,
        "binding": binding,
        "ancestor": ancestor,
        "arm": arm,
        "replicate": replicate,
        "status": "complete" if not failures and completed == steps else "failed",
        "planned_updates": steps,
        "completed_updates": completed,
        "planned_requests": len(planned),
        "attempted_requests": len(attempted),
        "returned_requests": len(returned_ids),
        "committed_update_requests": completed * BATCH_SIZE,
        "not_attempted_case_ids": [
            case.case_id for case in planned if case.case_id not in attempted
        ],
        "attempted_not_returned_case_ids": [
            case_id for case_id in attempted if case_id not in returned_ids
        ],
        "returned_active_without_row_receipt_case_ids": [
            case.case_id
            for case in active_cases
            if case.case_id in returned_ids
            and case.case_id not in {row["case_id"] for row in active_rows}
        ],
        "failure_count": len(failures),
        "final_checkpoint": latest,
        "optimizer_events": optimizer_counts,
        "initial_model_sha256": initial,
        "final_model_sha256": None
        if model is None
        else tensor_digest(model.state_dict()),
        "frozen_model_critics_unchanged": None
        if model is None
        else frozen_digest(model) == frozen_initial,
        "history": None if history is None else history.state(),
        "critic_progress": progress,
        "checkpoint_roundtrip": restoration,
        "updates": updates,
        "whole_process_wall_seconds": time.perf_counter() - started,
        "whole_process_cpu_seconds": cpu_seconds() - started_cpu,
        "complete_formal_endpoint": not qualification
        and completed == UPDATES
        and not failures,
        "semantic_qualification": False,
        "physical_objective_gradient_claimed": False,
    }
    write_json(directory / "RESULTS.json", result)
    return result


def validate_training_qualification(path, pin, source_sha256):
    value = pinned_json(path, pin)
    numerical = value.get("numeric_qualification", {})
    if (
        value.get("schema") != QUALIFICATION_SCHEMA
        or value.get("status") != "qualified"
        or value.get("source_sha256") != source_sha256
        or value.get("protocol_sha256") != identity(protocol())
        or value.get("runtime") != runtime_identity()
        or value.get("actual_requests") != 64
        or value.get("actual_media_files") != 256
        or value.get("finite_action_gradient_groups") != 24
        or value.get("complete_training_runs") != 4
        or value.get("strict_checkpoint_roundtrips") != 4
        or value.get("all_declared_checks_passed") is not True
        or value.get("full_population_retained") is not True
        or numerical.get("source_manifest_sha256") != LOGMASS_SOURCE
        or numerical.get("kernel_sha256") != LOGMASS_KERNEL
        or numerical.get("protocol_sha256") != NUMERIC_PROTOCOL
        or numerical.get("ordered_call_bindings_sha256") != NUMERIC_CALL_BINDINGS
        or numerical.get("kernel_api_attempts") != 89
        or numerical.get("autograd_calls") != 114
        or numerical.get("environment") != value.get("runtime")
        or type(numerical.get("receipt_sha256")) is not str
        or len(numerical["receipt_sha256"]) != 64
        or any(c not in "0123456789abcdef" for c in numerical["receipt_sha256"])
    ):
        raise ValueError(
            "The complete same-source/same-runtime 64-request qualification is required"
        )
    return value


def run_training(
    registry_path,
    checkpoint_manifest,
    source_manifest,
    source_sha256,
    output,
    *,
    qualification=False,
    assigned_runs=(),
    qualification_path=None,
    qualification_sha256=None,
):
    source = verify_source(source_manifest, source_sha256)
    registry = read_historical_inputs(registry_path)
    ancestor_manifest = pinned_json(checkpoint_manifest, ANCESTOR_MANIFEST_SHA256)
    if {
        row["label"]: row["file_sha256"] for row in ancestor_manifest["checkpoints"]
    } != dict(ANCESTORS):
        raise ValueError(
            "The complete original four-ancestor source population changed"
        )
    allowed = all_runs(qualification=qualification)
    allowed_ids = [run_id(*row, qualification=qualification) for row in allowed]
    if assigned_runs and (
        len(set(assigned_runs)) != len(assigned_runs)
        or not set(assigned_runs) <= set(allowed_ids)
    ):
        raise ValueError("Only complete registered new runs can be assigned")
    if qualification and assigned_runs and list(assigned_runs) != allowed_ids:
        raise ValueError("Qualification cannot omit or reorder any of its four runs")
    selected = [
        row
        for row, identifier in zip(allowed, allowed_ids, strict=True)
        if not assigned_runs or identifier in assigned_runs
    ]
    if not qualification:
        validate_training_qualification(
            qualification_path, qualification_sha256, source_sha256
        )
    output = Path(output)
    output.mkdir(parents=True, exist_ok=False)
    plan = {
        "schema": SCHEMA,
        "source": source,
        "protocol": protocol(),
        "protocol_sha256": identity(protocol()),
        "qualification": qualification,
        "qualification_sha256": qualification_sha256,
        "runtime": runtime_identity(),
        "assigned_run_ids": [
            run_id(*row, qualification=qualification) for row in selected
        ],
        "complete_population_run_ids": allowed_ids,
    }
    write_json(output / "PLAN.json", plan)
    results = []
    for ancestor, arm, replicate in selected:
        identifier = run_id(ancestor, arm, replicate, qualification=qualification)
        destination = output / identifier
        try:
            result = train_run(
                registry_path,
                _initial_entry(registry, ancestor),
                source,
                destination,
                ancestor,
                arm,
                replicate,
                qualification=qualification,
                qualification_sha256=qualification_sha256,
            )
        except Exception as exception:
            # Include a setup/failure-persistence error without hiding later
            # registered runs. Never replace the original partially saved data.
            destination.mkdir(parents=True, exist_ok=True)
            failure = {
                "phase": "outer_setup_or_retention",
                "exception": type(exception).__name__,
                "message": str(exception),
                "traceback": traceback.format_exc(),
            }
            write_json(destination / "OUTER_EXCEPTION.json", failure)
            existing = destination / "RESULTS.json"
            if existing.exists():
                result = json.loads(existing.read_bytes())
                result = {**result, "status": "failed", "outer_failure": failure}
                write_json(destination / "OUTER_RESULTS.json", result)
            else:
                attempted = returned = 0
                attempts = destination / "ATTEMPTS.jsonl"
                if attempts.exists():
                    for line in attempts.read_text().splitlines():
                        event = json.loads(line)["event"]
                        attempted += event == "request_started"
                        returned += event == "request_returned"
                result = {
                    "ancestor": ancestor,
                    "arm": arm,
                    "replicate": replicate,
                    "status": "failed",
                    "planned_requests": (2 if qualification else UPDATES) * BATCH_SIZE,
                    "attempted_requests": attempted,
                    "returned_requests": returned,
                    "completed_updates": 0,
                    "complete_formal_endpoint": False,
                    "failure": failure,
                }
                write_json(existing, result)
        results.append(result)
    success = all(row["status"] == "complete" for row in results) and len(
        results
    ) == len(selected)
    result = {
        "schema": SCHEMA,
        "status": "complete_assigned_runs" if success else "failed",
        "source_sha256": source_sha256,
        "protocol_sha256": identity(protocol()),
        "qualification": qualification,
        "runtime": runtime_identity(),
        "qualification_sha256": qualification_sha256,
        "assigned_run_ids": plan["assigned_run_ids"],
        "planned_requests": (2 if qualification else UPDATES)
        * BATCH_SIZE
        * len(selected),
        "attempted_requests": sum(row["attempted_requests"] for row in results),
        "returned_requests": sum(row["returned_requests"] for row in results),
        "completed_runs": sum(row["status"] == "complete" for row in results),
        "runs": results,
        "failed_or_missing_runs_filtered": False,
        "optimizer_events": {
            key: sum(row.get("optimizer_events", {}).get(key, 0) for row in results)
            for key in (
                "model_started",
                "model_returned",
                "critic_started",
                "critic_returned",
            )
        },
    }
    write_json(output / "RESULTS.json", result)
    return result
