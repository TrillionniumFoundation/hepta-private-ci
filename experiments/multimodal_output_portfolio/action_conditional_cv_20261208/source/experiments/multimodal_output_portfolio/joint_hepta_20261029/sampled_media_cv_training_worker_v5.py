"""Execute the eight new fixed-lambda media-CV training runs.

Source, complete ancestor manifest, every request, raw core gradient, optimizer,
and baseline history are retained. A bad request rejects its complete update;
an exception records missing planned requests and stops the affected run.
"""

import argparse
from dataclasses import asdict
import hashlib
import json
import os
from pathlib import Path
import platform
import resource
import time
import traceback

import numpy as np
import torch

from .mechanism_data import batch
from .model import tensor_digest
from .predictable_baseline_v3 import HistoricalResidualBaseline
from .sampled_branch_worker_v3 import load_sampled_ancestor, verify_source
from .sampled_execution_contract_v3 import RestorationObserver
from .sampled_replay_v3 import replay_sampled
from .sampled_runtime_v3 import execute_sampled
from .sampled_training_checkpoint_v3 import (
    checkpoint,
    restore_checkpoint,
    save_torch,
    write_json,
)
from .sampled_media_cv_training_plan_v5 import (
    ANCESTORS,
    ANCESTOR_MANIFEST_SHA256,
    CV_ANALYSIS_SHA256,
    CV_ANALYSIS_QUALIFICATION_SHA256,
    INHERITED_SOURCE_SHA256,
    INITIAL_MODEL_SHA256,
    ORIGINAL_REGISTRY_SHA256,
    ARMS,
    BATCH_SIZE,
    HORIZON,
    REPLICATES,
    UPDATES,
    all_runs,
    identity,
    protocol,
    run_id,
    update_cases,
    validate_update_population,
)
from .sampled_media_cv_training_update_v5 import apply_update
from .sampled_training_update_v3 import (
    frozen_digest,
    make_optimizer,
    parameter_groups,
)


SCHEMA = "hepta.sampled-service-media-cv-training-worker.v5"


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def cpu():
    value = resource.getrusage(resource.RUSAGE_SELF)
    return value.ru_utime + value.ru_stime


def runtime_identity():
    return {
        "python": str(platform.python_version()),
        "torch": str(torch.__version__),
        "numpy": str(np.__version__),
        "device": "cpu",
        "dtype": "float64",
        "threads": torch.get_num_threads(),
        "interop_threads": torch.get_num_interop_threads(),
        "default_dtype": str(torch.get_default_dtype()),
        "deterministic_algorithms": torch.are_deterministic_algorithms_enabled(),
    }


def validate_prior_cv(path):
    if path is None or sha(path) != CV_ANALYSIS_SHA256:
        raise ValueError(
            "The complete accepted original CV replay analysis is required"
        )
    result = json.loads(Path(path).read_bytes())
    if (
        result.get("status") != "complete"
        or result.get("source_sha256") != INHERITED_SOURCE_SHA256
        or result.get("registry_sha256") != ORIGINAL_REGISTRY_SHA256
        or result.get("qualification_sha256") != CV_ANALYSIS_QUALIFICATION_SHA256
        or result.get("snapshot_count") != 36
        or result.get("batch_count") != 576
        or result.get("complete_original_requests_replayed") != 2880
        or result.get("failed_or_missing_members_filtered") is not False
        or result.get("all_36_complete_48_by_48_core_Grams_reconstructed") is not True
        or result.get("qualified_execution_runtime") != runtime_identity()
    ):
        raise ValueError("Prior CV acceptance or exact matched runtime differs")
    return result


def append_record(stream, value):
    stream.write(json.dumps(value, sort_keys=True, allow_nan=False) + "\n")
    stream.flush()
    os.fsync(stream.fileno())


def train_run(
    checkpoint_root,
    entry,
    source,
    directory,
    ancestor,
    arm,
    replicate,
    *,
    qualification=False,
):
    started, started_cpu = time.perf_counter(), cpu()
    directory = Path(directory)
    directory.mkdir(parents=True, exist_ok=False)
    model, imported = load_sampled_ancestor(checkpoint_root, entry)
    groups = parameter_groups(model)
    optimizer = make_optimizer(groups)
    history = HistoricalResidualBaseline(strength=1.0)
    steps = 2 if qualification else UPDATES
    initial = tensor_digest(model.state_dict())
    if initial != INITIAL_MODEL_SHA256[ancestor]:
        raise ValueError(
            "Initial sampled import differs from the frozen original registry"
        )
    frozen = frozen_digest(model)
    binding = {
        "schema": SCHEMA,
        "run_id": run_id(ancestor, arm, replicate),
        "source_sha256": source["manifest_sha256"],
        "protocol_sha256": identity(protocol()),
        "original_registry_sha256": ORIGINAL_REGISTRY_SHA256,
        "prior_cv_analysis_sha256": CV_ANALYSIS_SHA256,
        "ancestor_file_sha256": entry["file_sha256"],
        "qualification": qualification,
        "runtime": runtime_identity(),
    }
    planned = [
        asdict(case)
        for update in range(steps)
        for case in update_cases(
            ancestor, arm, replicate, update, qualification=qualification
        )
    ]
    write_json(
        directory / "RUN_PLAN.json",
        {
            "binding": binding,
            "planned_cases": planned,
            "planned_cases_sha256": identity(planned),
            "import": imported,
            "trainable_parameters": {
                name: [key for key, _ in values] for name, values in groups.items()
            },
            "checkpoint_exports": [0, steps] if qualification else [0, 8, 16, 24, 32],
            "recovery": "one complete latest optimizer/model/history checkpoint after every committed update; CLI starts whole new runs and does not automatically resume",
            "partial_endpoint_is_formal": False,
        },
    )
    (directory / "inputs").mkdir()
    (directory / "updates").mkdir()
    (directory / "checkpoints").mkdir()
    latest = checkpoint(
        directory / "checkpoints", model, optimizer, history, 0, binding, exported=True
    )
    data, attempted, returned_ids, completed, failures, updates = {}, [], [], 0, [], []
    phase, active_cases, active_rows = "initialization", (), []
    try:
        with (directory / "ATTEMPTS.jsonl").open("x") as attempts:
            for update in range(steps):
                phase = "begin_update"
                active_cases = update_cases(
                    ancestor, arm, replicate, update, qualification=qualification
                )
                active_rows = []
                destination = directory / "updates" / f"update-{update:04d}"
                destination.mkdir()
                snapshot = history.begin_update(update, BATCH_SIZE)
                write_json(destination / "BASELINE.json", snapshot.receipt())
                write_json(
                    destination / "PLANNED.json", [asdict(c) for c in active_cases]
                )
                model_before = tensor_digest(model.state_dict())
                requests = []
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
                        },
                    )
                    attempted.append(case.case_id)
                    if case.source_id not in data:
                        public, target = batch([case.source_id], case.namespace)
                        public = {
                            key: value if key == "tokens" else value.double()
                            for key, value in public.items()
                        }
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
                    returned_ids.append(case.case_id)
                    record = episode.record
                    row = {
                        "case": asdict(case),
                        "case_id": case.case_id,
                        "failure": record["failure"],
                        "episode": str(episode_dir),
                        "trajectory_sha256": sha(episode_dir / "TRAJECTORY.json"),
                        "audit_close_sha256": sha(episode_dir / "AUDIT_CLOSE.json"),
                        "observed_utility": record["observed_utility"],
                        "service_only_return": record["service_only_return"],
                        "net_with_audit_close": record["net_with_audit_close"],
                        "actions": [r["selected_action"] for r in record["actions"]],
                        "content_transitions": len(record["core_trace_files"]),
                    }
                    active_rows.append(row)
                    append_record(attempts, {"event": "request_returned", **row})
                    requests.append((public, target, observer, episode_dir))
                phase = "complete_population_validation"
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
                        "A returned failure rejects the complete five-request update"
                    )
                if tensor_digest(model.state_dict()) != model_before:
                    raise ValueError("Rollouts changed frozen pre-update weights")
                phase = "differentiable_replay"
                replays = [
                    replay_sampled(model, public, observer, path)
                    for public, _, observer, path in requests
                ]
                targets = [target for _, target, _, _ in requests]
                phase = "gradient_and_optimizer"
                statistics, values = apply_update(
                    model,
                    optimizer,
                    groups,
                    replays,
                    targets,
                    snapshot,
                    arm,
                    qualify=qualification,
                    persist_raw_core=lambda gradients: save_torch(
                        destination / "RAW_CORE_GRADIENTS.pt", gradients
                    ),
                )
                phase = "history_commit"
                history.commit(snapshot, values)
                completed += 1
                receipt = {
                    "update": update,
                    "completed_updates": completed,
                    "population": population,
                    "statistics": statistics,
                    "committed_history_values": list(values),
                    "history": history.state(),
                    "model_before_sha256": model_before,
                    "model_after_sha256": tensor_digest(model.state_dict()),
                    "raw_core_gradient_sha256": sha(
                        destination / "RAW_CORE_GRADIENTS.pt"
                    ),
                }
                write_json(destination / "UPDATE.json", receipt)
                updates.append(receipt)
                latest = checkpoint(
                    directory / "checkpoints",
                    model,
                    optimizer,
                    history,
                    completed,
                    binding,
                    exported=completed
                    in ({steps} if qualification else {8, 16, 24, 32}),
                    previous=latest,
                )
                print(
                    json.dumps(
                        {
                            "event": "update_committed",
                            "run_id": binding["run_id"],
                            "completed": completed,
                            "total": steps,
                            "service_ce": statistics["actual_service_ce"],
                        }
                    ),
                    flush=True,
                )
    except Exception as exc:
        failure = {
            "phase": phase,
            "exception": type(exc).__name__,
            "message": str(exc),
            "traceback": traceback.format_exc(),
            "completed_updates": completed,
            "planned_active_cases": [asdict(c) for c in active_cases],
            "returned_active_cases": active_rows,
            "not_attempted_case_ids": [
                c.case_id for c in active_cases if c.case_id not in attempted
            ],
            "attempted_not_returned_case_ids": [
                c.case_id
                for c in active_cases
                if c.case_id in attempted and c.case_id not in returned_ids
            ],
            "returned_without_row_receipt_case_ids": [
                c.case_id
                for c in active_cases
                if c.case_id in returned_ids
                and c.case_id not in {row["case_id"] for row in active_rows}
            ],
        }
        failures.append(failure)
        write_json(directory / "FAILURE.json", failure)
        save_torch(
            directory / "FAILED_STATE.pt",
            {
                "model": model.state_dict(),
                "optimizer": optimizer.state_dict(),
                "history": history.state(),
                "open_baseline": None
                if history._active is None
                else history._active.receipt(),
                "binding": binding,
                "completed_updates": completed,
            },
        )
    restoration = None
    if not failures and qualification:
        restored, _ = load_sampled_ancestor(checkpoint_root, entry)
        restored_groups = parameter_groups(restored)
        restored_optimizer = make_optimizer(restored_groups)
        restored_history = HistoricalResidualBaseline(strength=1.0)
        restored_updates = restore_checkpoint(
            directory / "checkpoints" / latest["path"],
            latest["sha256"],
            restored,
            restored_optimizer,
            restored_history,
            binding,
        )
        restoration = {
            "completed_updates": restored_updates,
            "model_equal": tensor_digest(restored.state_dict())
            == tensor_digest(model.state_dict()),
            "optimizer_equal": tensor_digest(restored_optimizer.state_dict())
            == tensor_digest(optimizer.state_dict()),
            "history_equal": restored_history.state() == history.state(),
        }
        if not all(
            restoration[key]
            for key in ("model_equal", "optimizer_equal", "history_equal")
        ):
            raise ValueError("Qualification checkpoint round trip differs")
    result = {
        "schema": SCHEMA,
        "binding": binding,
        "ancestor": ancestor,
        "arm": arm,
        "replicate": replicate,
        "status": "complete" if not failures and completed == steps else "failed",
        "planned_updates": steps,
        "completed_updates": completed,
        "planned_requests": steps * BATCH_SIZE,
        "attempted_requests": len(attempted),
        "returned_requests": len(returned_ids),
        "committed_update_requests": completed * BATCH_SIZE,
        "failure_count": len(failures),
        "final_checkpoint": latest,
        "initial_model_sha256": initial,
        "final_model_sha256": tensor_digest(model.state_dict()),
        "frozen_critics_unchanged": frozen_digest(model) == frozen,
        "history": history.state(),
        "checkpoint_roundtrip": restoration,
        "whole_process_wall_seconds": time.perf_counter() - started,
        "whole_process_cpu_seconds": cpu() - started_cpu,
        "updates": updates,
        "semantic_qualification": False,
        "full_physical_gradient_claimed": False,
        "complete_formal_endpoint": not qualification
        and completed == UPDATES
        and not failures,
    }
    write_json(directory / "RESULTS.json", result)
    return result


def run(
    checkpoint_manifest,
    source_manifest,
    source_sha256,
    output,
    *,
    role="QUALIFICATION",
    selected_runs=(),
    qualification_path=None,
    qualification_sha256=None,
    prior_cv_analysis=None,
):
    torch.set_num_threads(1)
    source = verify_source(source_manifest, source_sha256)
    prior = validate_prior_cv(prior_cv_analysis)
    manifest = Path(checkpoint_manifest).resolve()
    if sha(manifest) != ANCESTOR_MANIFEST_SHA256:
        raise ValueError("The original four-ancestor manifest changed")
    entries = {
        row["label"]: row for row in json.loads(manifest.read_text())["checkpoints"]
    }
    if {key: row["file_sha256"] for key, row in entries.items()} != dict(ANCESTORS):
        raise ValueError("The original ancestor population changed")
    if role not in {"QUALIFICATION", "TRAIN"}:
        raise ValueError("Unknown data role")
    allowed = [row for row in all_runs() if role == "TRAIN" or row[2] == REPLICATES[0]]
    named = {run_id(*row): row for row in allowed}
    if selected_runs and (
        len(set(selected_runs)) != len(selected_runs)
        or not set(selected_runs) <= set(named)
    ):
        raise ValueError("Duplicate or unregistered assigned run")
    chosen = [
        row for row in allowed if not selected_runs or run_id(*row) in selected_runs
    ]
    qualification = None
    if role == "TRAIN":
        if (
            qualification_path is None
            or qualification_sha256 is None
            or sha(qualification_path) != qualification_sha256
        ):
            raise ValueError(
                "A complete qualification receipt is required before TRAIN"
            )
        full_qualification = json.loads(Path(qualification_path).read_text())
        if (
            full_qualification.get("schema")
            != "hepta.sampled-service-media-cv-training-qualification.v5"
            or full_qualification.get("status") != "qualified"
            or full_qualification.get("source_sha256") != source_sha256
            or full_qualification.get("protocol_sha256") != identity(protocol())
            or full_qualification.get("runtime") != runtime_identity()
            or full_qualification.get("prior_cv_analysis_sha256") != CV_ANALYSIS_SHA256
            or full_qualification.get("actual_requests") != 274
            or full_qualification.get("selection_returned") != 196
            or full_qualification.get("TEST_returned") != 32
            or full_qualification.get("actual_collectors_passed") is not True
            or full_qualification.get("all_model_packets_roundtrip_equal") is not True
            or full_qualification.get("all_science_checks_passed") is not True
        ):
            raise ValueError(
                "Complete same-source training and selection/TEST qualification is required"
            )
        qualification = full_qualification["training_qualification"]
        if (
            qualification.get("status") != "qualified"
            or qualification.get("role") != "QUALIFICATION"
            or qualification.get("source_sha256") != source_sha256
            or qualification.get("protocol_sha256") != identity(protocol())
            or qualification.get("runtime") != runtime_identity()
            or qualification.get("assigned_run_ids")
            != [run_id(*row) for row in all_runs() if row[2] == REPLICATES[0]]
            or qualification.get("completed_runs") != len(ANCESTORS) * len(ARMS)
            or qualification.get("qualification_checks", {}).get("passed") is not True
            or [
                run_id(row["ancestor"], row["arm"], row["replicate"])
                for row in qualification.get("runs", [])
            ]
            != qualification.get("assigned_run_ids")
            or any(
                row.get("status") != "complete"
                or row.get("completed_updates") != 2
                or row.get("attempted_requests") != 10
                or row.get("returned_requests") != 10
                or row.get("frozen_critics_unchanged") is not True
                for row in qualification.get("runs", [])
            )
        ):
            raise ValueError(
                "Full same-source, same-runtime worker qualification is required"
            )
    output = Path(output)
    output.mkdir(parents=True, exist_ok=False)
    plan = {
        "schema": SCHEMA,
        "protocol": protocol(),
        "protocol_sha256": identity(protocol()),
        "source": source,
        "role": role,
        "prior_cv_analysis_sha256": CV_ANALYSIS_SHA256,
        "prior_cv_qualification_sha256": prior["qualification_sha256"],
        "assigned_run_ids": [run_id(*row) for row in chosen],
        "full_population_run_count": len(allowed),
        "runtime": runtime_identity(),
        "qualification_sha256": None
        if qualification is None
        else sha(qualification_path),
    }
    write_json(output / "PLAN.json", plan)
    results = []
    for ancestor, arm, replicate in chosen:
        destination = output / run_id(ancestor, arm, replicate)
        try:
            result = train_run(
                manifest.parent,
                entries[ancestor],
                source,
                destination,
                ancestor,
                arm,
                replicate,
                qualification=role == "QUALIFICATION",
            )
        except Exception as exc:
            # Covers import/initial checkpoint and qualification restoration,
            # as well as failures while preserving an inner exception receipt.
            destination.mkdir(parents=True, exist_ok=True)
            failure = {
                "exception": type(exc).__name__,
                "message": str(exc),
                "traceback": traceback.format_exc(),
                "stage": "run_setup_or_finalization",
            }
            write_json(destination / "WORKER_EXCEPTION.json", failure)
            latest_path = destination / "checkpoints/LATEST.json"
            latest = (
                json.loads(latest_path.read_text()) if latest_path.exists() else None
            )
            attempted_count = returned_count = 0
            attempts_path = destination / "ATTEMPTS.jsonl"
            if attempts_path.exists():
                for line in attempts_path.read_text().splitlines():
                    event = json.loads(line)["event"]
                    attempted_count += event == "request_started"
                    returned_count += event == "request_returned"
            result = {
                "ancestor": ancestor,
                "arm": arm,
                "replicate": replicate,
                "status": "failed",
                "completed_updates": 0
                if latest is None
                else latest["completed_updates"],
                "planned_requests": (2 if role == "QUALIFICATION" else UPDATES)
                * BATCH_SIZE,
                "attempted_requests": attempted_count,
                "returned_requests": returned_count,
                "final_checkpoint": latest,
                "frozen_critics_unchanged": None,
                "failure": failure,
                "complete_formal_endpoint": False,
            }
            write_json(destination / "RESULTS.json", result)
        results.append(result)
    completed = sum(row["status"] == "complete" for row in results)
    complete_assignment = completed == len(chosen)
    checks = None
    if role == "QUALIFICATION":
        statistics = [
            update["statistics"] for row in results for update in row.get("updates", [])
        ]
        checks = {
            "checkpoint_roundtrips": sum(
                row.get("checkpoint_roundtrip") is not None for row in results
            ),
            "joint_gradient_comparisons": sum(
                row["joint_block_gradients_match_shared_scalar"] is True
                for row in statistics
            ),
            "generator_action_path_nonzero_batches": sum(
                row["generator_from_action_log_probability_l2"] > 0
                for row in statistics
            ),
            "all_frozen_critics_unchanged": all(
                row["frozen_critics_unchanged"] is True for row in results
            ),
        }
        checks["passed"] = (
            complete_assignment
            and len(chosen) == 4
            and checks["checkpoint_roundtrips"] == 4
            and checks["joint_gradient_comparisons"] == 8
            and checks["generator_action_path_nonzero_batches"] > 0
            and all(
                any(
                    update["statistics"]["generator_from_action_log_probability_l2"] > 0
                    for update in row.get("updates", [])
                )
                for row in results
            )
            and checks["all_frozen_critics_unchanged"]
        )
        if len(chosen) == len(allowed) and not checks["passed"]:
            complete_assignment = False
    report = {
        "schema": SCHEMA,
        "role": role,
        "source_sha256": source_sha256,
        "protocol_sha256": identity(protocol()),
        "runtime": runtime_identity(),
        "assigned_run_ids": plan["assigned_run_ids"],
        "completed_runs": completed,
        "status": "qualified"
        if role == "QUALIFICATION" and checks["passed"]
        else "complete_assigned_shard"
        if complete_assignment
        else "failed_with_retained_population",
        "qualification_checks": checks,
        "complete_formal_training_population": role == "TRAIN"
        and complete_assignment
        and len(chosen) == len(allowed),
        "new_selection_TEST_completed": False,
        "prior_cv_analysis_sha256": CV_ANALYSIS_SHA256,
        "runs": [
            {
                key: row[key]
                for key in (
                    "ancestor",
                    "arm",
                    "replicate",
                    "status",
                    "completed_updates",
                    "planned_requests",
                    "attempted_requests",
                    "returned_requests",
                    "final_checkpoint",
                    "frozen_critics_unchanged",
                )
            }
            for row in results
        ],
    }
    write_json(output / "RESULTS.json", report)
    return report


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--checkpoint-manifest", required=True)
    parser.add_argument("--source-manifest", required=True)
    parser.add_argument("--source-sha256", required=True)
    parser.add_argument("--output", required=True)
    parser.add_argument(
        "--role", choices=("QUALIFICATION", "TRAIN"), default="QUALIFICATION"
    )
    parser.add_argument("--run-id", action="append", default=[])
    parser.add_argument("--qualification")
    parser.add_argument("--qualification-sha256")
    parser.add_argument("--prior-cv-analysis", required=True)
    args = parser.parse_args()
    result = run(
        args.checkpoint_manifest,
        args.source_manifest,
        args.source_sha256,
        args.output,
        role=args.role,
        selected_runs=tuple(args.run_id),
        qualification_path=args.qualification,
        qualification_sha256=args.qualification_sha256,
        prior_cv_analysis=args.prior_cv_analysis,
    )
    print(json.dumps(result, sort_keys=True), flush=True)
    if result["status"] == "failed_with_retained_population":
        raise SystemExit(1)


if __name__ == "__main__":
    main()
