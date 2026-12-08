"""Finite frozen-snapshot dispersion diagnostics using real sampled replays.

No optimizer is created. Each score/text-RB comparison uses the same actual
five-request batch and the same baseline fixed before every request. A failed
batch stays in the ledger and makes that snapshot's dispersion undefined.
"""

import argparse
import json
import math
from pathlib import Path
import time
import traceback

import torch

from .mechanism_data import batch
from .model import supervised_loss, tensor_digest
from .predictable_baseline_v3 import HistoricalResidualBaseline
from .sampled_branch_worker_v3 import verify_source
from .sampled_execution_contract_v3 import RestorationObserver
from .sampled_learning_v3 import _anchor_surrogate, sampled_service_loss
from .sampled_replay_v3 import replay_sampled
from .sampled_runtime_v3 import execute_sampled
from .sampled_training_checkpoint_v3 import save_torch, write_json
from .sampled_training_evaluation_plan_v3 import declaration
from .sampled_training_evaluation_v3 import require_qualification
from .sampled_training_plan_v3 import (
    BATCH_SIZE,
    HORIZON,
    data_namespace,
    gradient_cases,
    identity,
    protocol,
)
from .sampled_training_registry_v3 import load_model, read_registry, sha
from .sampled_training_update_v3 import gradient_norm
from .sampled_training_worker_v3 import append_record, cpu, runtime_identity


SCHEMA = "hepta.sampled-service-training-gradient-diagnostic.v3"
GROUPS = ("actor", "core", "emissions", "generator_other")
ESTIMATORS = ("score", "text_rb", "anchor")


def parameter_partition(model):
    result = {name: [] for name in GROUPS}
    for name, parameter in model.named_parameters():
        if parameter.requires_grad:
            group = next(
                (key for key in GROUPS[:-1] if name.startswith(key + ".")),
                "generator_other",
            )
            result[group].append((name, parameter))
    if any(not values for values in result.values()):
        raise ValueError("The complete four-group diagnostic partition is required")
    return result


def _baseline(history):
    value = HistoricalResidualBaseline(strength=1.0)
    if history["strength"] != 1.0:
        raise ValueError("Diagnostic baseline strength differs from training")
    value.updates = history["completed_updates"]
    value.episodes = history["completed_episodes"]
    value.total = history["residual_sum"]
    if value.state() != history:
        raise ValueError(
            "Diagnostic baseline is not the exact completed snapshot history"
        )
    return value.begin_update(value.updates, BATCH_SIZE)


def _cases(model_id, index, qualification):
    result = []
    for original in gradient_cases(model_id, index):
        row = {**original, "role": "GRADIENT", "qualification": qualification}
        if qualification:
            row["namespace"] = data_namespace("QUALIFICATION") + "-evaluation-gradient"
        result.append(row)
    return result


def gradients(model, groups, replays, targets, baseline, raw_path):
    risks = {}
    statistics = {}
    for estimator in ("score", "text_rb"):
        risks[estimator], statistics[estimator], _ = sampled_service_loss(
            model, replays, targets, baseline, estimator=estimator, anchor_weight=0.0
        )
    anchor = torch.stack(
        [
            _anchor_surrogate(
                supervised_loss(model, replay.terminal_state, target),
                replay.action_log_probability,
                replay.kernel_log_probability,
            )
            for replay, target in zip(replays, targets, strict=True)
        ]
    ).mean()
    names = [name for group in GROUPS for name, _ in groups[group]]
    parameters = [parameter for group in GROUPS for _, parameter in groups[group]]
    losses = {**risks, "anchor": anchor}
    values = {
        estimator: torch.autograd.grad(
            losses[estimator],
            parameters,
            allow_unused=True,
            retain_graph=estimator != "anchor",
        )
        for estimator in ESTIMATORS
    }
    raw = {
        estimator: {
            name: None if value is None else value.detach().clone()
            for name, value in zip(names, values[estimator], strict=True)
            if name.startswith("core.")
        }
        for estimator in ESTIMATORS
    }
    raw_sha = save_torch(raw_path, raw)
    unused, vectors, norms = {}, {}, {}
    for estimator in ESTIMATORS:
        unused[estimator] = [
            name
            for name, value in zip(names, values[estimator], strict=True)
            if value is None
        ]
        vectors[estimator], norms[estimator] = {}, {}
        position = 0
        for group in GROUPS:
            selected = values[estimator][position : position + len(groups[group])]
            position += len(groups[group])
            norms[estimator][group] = gradient_norm(selected)
            vectors[estimator][group] = torch.cat(
                [
                    torch.zeros_like(parameter).reshape(-1)
                    if value is None
                    else value.detach().reshape(-1)
                    for (_, parameter), value in zip(
                        groups[group], selected, strict=True
                    )
                ]
            )
    if any(parameter.grad is not None for parameter in model.parameters()):
        raise ValueError("Functional gradient diagnostics unexpectedly populated .grad")
    return vectors, {
        "statistics": statistics,
        "unused_parameter_names": unused,
        "raw_group_l2": norms,
        "raw_core_gradients_sha256": raw_sha,
        "backward_count": 3,
        "gradient_clipping": False,
        "optimizer_step": False,
    }


def _summary(left, right, cross):
    count = len(left)
    sum_left, sum_right, sum_cross = (
        float(value.sum()) for value in (left, right, cross)
    )
    trace_left, trace_right, trace_cross = (
        float(value.diagonal().sum()) for value in (left, right, cross)
    )

    def one(total, trace):
        return {
            "squared_norm_of_empirical_mean": total / count**2,
            "empirical_mean_squared_gradient_norm": trace / count,
            "sample_dispersion_trace_ddof1": None
            if count == 1
            else (trace - total / count) / (count - 1),
        }

    return {
        "score": one(sum_left, trace_left),
        "text_rb": one(sum_right, trace_right),
        "empirical_mean_difference_squared_norm": (sum_left + sum_right - 2 * sum_cross)
        / count**2,
        "paired_difference_mean_squared_norm": (
            trace_left + trace_right - 2 * trace_cross
        )
        / count,
        "paired_sample_cross_dispersion_trace_ddof1": None
        if count == 1
        else (trace_cross - sum_cross / count) / (count - 1),
        "finite_sample_only": True,
        "L2_theorem_or_superiority_claimed": False,
    }


def gram_report(samples):
    count = len(samples)
    report = {}
    for group in GROUPS:
        matrix = torch.stack(
            [sample[estimator][group] for estimator in ESTIMATORS for sample in samples]
        )
        gram = matrix @ matrix.T
        if not bool(torch.isfinite(gram).all()):
            raise ValueError("Nonfinite cross-estimator Gram matrix")
        # The full common scalar gradients are linear combinations of the same
        # three backward results, without another scientific draw or backward.
        score = gram[:count, :count]
        rb = gram[count : 2 * count, count : 2 * count]
        cross = gram[:count, count : 2 * count]
        anchor = gram[2 * count :, 2 * count :]
        score_anchor = gram[:count, 2 * count :]
        rb_anchor = gram[count : 2 * count, 2 * count :]
        full_score = score + 0.05 * (score_anchor + score_anchor.T) + 0.0025 * anchor
        full_rb = rb + 0.05 * (rb_anchor + rb_anchor.T) + 0.0025 * anchor
        full_cross = cross + 0.05 * (score_anchor + rb_anchor.T) + 0.0025 * anchor
        report[group] = {
            "parameter_count": int(matrix.shape[1]),
            "batch_count": count,
            "gram_order": [
                f"{estimator}:{index}"
                for estimator in ESTIMATORS
                for index in range(count)
            ],
            "complete_three_estimator_gram": gram.tolist(),
            "risk_only_primary": _summary(score, rb, cross),
            "risk_plus_point05_anchor_supplement": _summary(
                full_score, full_rb, full_cross
            ),
        }
    return report


def snapshot_run(registry_path, entry, output, *, qualification=False):
    started, started_cpu = time.perf_counter(), cpu()
    output = Path(output)
    output.mkdir(parents=True, exist_ok=False)
    model, history = load_model(registry_path, entry)
    groups = parameter_partition(model)
    snapshot = _baseline(history)
    batch_count = 1 if qualification else 16
    expected = [
        _cases(entry["model_id"], index, qualification) for index in range(batch_count)
    ]
    write_json(
        output / "PLAN.json",
        {
            "model": entry,
            "baseline": snapshot.receipt(),
            "cases": expected,
            "parameter_groups": {
                group: [name for name, _ in values] for group, values in groups.items()
            },
            "risk_only_primary": True,
            "full_common_scalar_supplement": "risk + 0.05 anchor",
            "updates": 0,
        },
    )
    (output / "inputs").mkdir()
    samples, batches, data = [], [], {}
    attempted, returned, sealed = [], [], []
    failed_batches = []
    for index, cases in enumerate(expected):
        destination = output / f"batch-{index:03d}"
        destination.mkdir()
        write_json(destination / "BASELINE.json", snapshot.receipt())
        write_json(destination / "CASES.json", cases)
        rows, requests, phase = [], [], "preflight"
        try:
            with (destination / "ATTEMPTS.jsonl").open("x") as attempts:
                for case in cases:
                    phase = "request_preflight"
                    case_id = identity(case)
                    episode_dir = destination / f"episode-{case['position']:02d}"
                    append_record(
                        attempts,
                        {"event": "request_started", "case": case, "case_id": case_id},
                    )
                    attempted.append(case_id)
                    if case["source_id"] not in data:
                        public, target = batch([case["source_id"]], case["namespace"])
                        public = {
                            key: value if key == "tokens" else value.double()
                            for key, value in public.items()
                        }
                        data[case["source_id"]] = (public, target)
                        path = output / "inputs" / f"source-{case['source_id']:03d}.pt"
                        pin = save_torch(
                            path,
                            {
                                "namespace": case["namespace"],
                                "source_id": case["source_id"],
                                "public": public,
                                "target": target,
                            },
                        )
                        write_json(
                            path.with_suffix(".json"),
                            {
                                "sha256": pin,
                                "public_sha256": tensor_digest(public),
                                "target_sha256": tensor_digest(target),
                            },
                        )
                    public, target = data[case["source_id"]]
                    observer = RestorationObserver(
                        target, namespace=case["namespace"], source_id=case["source_id"]
                    )
                    phase = "actual_execution"
                    with torch.no_grad():
                        episode = execute_sampled(
                            model,
                            public,
                            observer,
                            episode_dir,
                            seed=case["seed"],
                            source_id=case["source_id"],
                            initial_credits=case["budget"],
                            horizon=HORIZON,
                            strategy="dynamic",
                            resource_observation="logical_zero",
                            learning_baseline=snapshot,
                        )
                    returned.append(case_id)
                    row = {
                        "case": case,
                        "case_id": case_id,
                        "failure": episode.record["failure"],
                        "service_only_return": episode.record["service_only_return"],
                        "net_with_audit_close": episode.record["net_with_audit_close"],
                        "trajectory_sha256": sha(episode_dir / "TRAJECTORY.json"),
                        "audit_close_sha256": sha(episode_dir / "AUDIT_CLOSE.json"),
                        "episode": str(episode_dir),
                    }
                    rows.append(row)
                    sealed.append(case_id)
                    append_record(attempts, {"event": "request_returned", **row})
                    requests.append((public, target, observer, episode_dir))
            write_json(destination / "ROWS.json", rows)
            phase = "complete_population_validation"
            if [row["case"] for row in rows] != cases or any(
                row["failure"] is not None for row in rows
            ):
                raise ValueError(
                    "A failed or incomplete diagnostic batch cannot yield a success-filtered gradient"
                )
            phase = "differentiable_replay"
            replays = [
                replay_sampled(model, public, observer, path)
                for public, _, observer, path in requests
            ]
            phase = "three_shared_graph_backward_passes"
            vectors, receipt = gradients(
                model,
                groups,
                replays,
                [target for _, target, _, _ in requests],
                snapshot,
                destination / "RAW_CORE_GRADIENTS.pt",
            )
            if tensor_digest(model.state_dict()) != entry["model_sha256"]:
                raise ValueError("Frozen gradient diagnostic changed its model")
            write_json(destination / "GRADIENTS.json", receipt)
            samples.append(vectors)
            batches.append(
                {
                    "batch": index,
                    "status": "complete",
                    "returned": len(rows),
                    "receipt": receipt,
                }
            )
        except Exception as exc:
            failure = {
                "batch": index,
                "phase": phase,
                "exception": type(exc).__name__,
                "message": str(exc),
                "traceback": traceback.format_exc(),
                "returned_rows": rows,
                "not_attempted_case_ids": [
                    identity(case) for case in cases if identity(case) not in attempted
                ],
                "attempted_not_returned_case_ids": [
                    identity(case)
                    for case in cases
                    if identity(case) in attempted and identity(case) not in returned
                ],
                "returned_without_sealed_row_case_ids": [
                    identity(case)
                    for case in cases
                    if identity(case) in returned and identity(case) not in sealed
                ],
            }
            write_json(destination / "FAILURE.json", failure)
            failed_batches.append(failure)
            batches.append(
                {
                    "batch": index,
                    "status": "failed",
                    "returned": len(rows),
                    "failure": failure,
                }
            )
        print(
            json.dumps(
                {
                    "event": "gradient_batch_complete",
                    "model_id": entry["model_id"],
                    "batch": index,
                    "status": batches[-1]["status"],
                }
            ),
            flush=True,
        )
    unchanged = tensor_digest(model.state_dict()) == entry["model_sha256"]
    complete = not failed_batches and len(samples) == batch_count and unchanged
    # Do not compute a variance using only the successful subset of batches.
    gram = gram_report(samples) if complete else None
    if gram is not None:
        write_json(output / "GRAM.json", gram)
    result = {
        "schema": SCHEMA,
        "model_id": entry["model_id"],
        "qualification": qualification,
        "status": "complete" if complete else "failed_with_retained_population",
        "planned_batches": batch_count,
        "complete_batches": len(samples),
        "planned_requests": batch_count * BATCH_SIZE,
        "attempted_requests": len(attempted),
        "returned_requests": len(returned),
        "sealed_rows": len(sealed),
        "model_unchanged": unchanged,
        "history_unchanged": history == entry["history"],
        "baseline": snapshot.receipt(),
        "gradient_estimator_comparison": "same actual batch and frozen weights",
        "raw_core_gradients_retained": True,
        "optimizer_updates": 0,
        "gradient_clipping": False,
        "gram_sha256": sha(output / "GRAM.json") if gram is not None else None,
        "sample_dispersion_defined": complete and batch_count > 1,
        "whole_process_wall_seconds": time.perf_counter() - started,
        "whole_process_cpu_seconds": cpu() - started_cpu,
        "batches": batches,
        "success_filter_used": False,
        "L2_or_performance_claimed": False,
    }
    write_json(output / "RESULTS.json", result)
    return result


def run(
    registry_path,
    registry_sha256,
    source_manifest,
    source_sha256,
    output,
    *,
    selected_models=(),
    qualification=False,
    qualification_path=None,
    qualification_sha256=None,
):
    torch.set_num_threads(1)
    verify_source(source_manifest, source_sha256)
    registry = read_registry(
        registry_path, registry_sha256, qualification=qualification
    )
    if not qualification:
        require_qualification(qualification_path, qualification_sha256, source_sha256)
    allowed = [row["model_id"] for row in registry["models"]]
    if selected_models and (
        len(set(selected_models)) != len(selected_models)
        or not set(selected_models) <= set(allowed)
    ):
        raise ValueError("Unknown or duplicate assigned gradient snapshot")
    entries = [
        row
        for row in registry["models"]
        if not selected_models or row["model_id"] in selected_models
    ]
    output = Path(output)
    output.mkdir(parents=True, exist_ok=False)
    binding = {
        "schema": SCHEMA,
        "source_sha256": source_sha256,
        "protocol_sha256": identity(protocol()),
        "evaluation_declaration_sha256": identity(declaration()),
        "registry_sha256": registry_sha256,
        "runtime": runtime_identity(),
        "qualification": qualification,
        "qualification_sha256": qualification_sha256,
    }
    write_json(
        output / "PLAN.json",
        {
            "binding": binding,
            "assigned_model_ids": [row["model_id"] for row in entries],
        },
    )
    results = []
    for entry in entries:
        destination = output / entry["model_id"]
        try:
            result = snapshot_run(
                registry_path, entry, destination, qualification=qualification
            )
        except Exception as exc:
            destination.mkdir(parents=True, exist_ok=True)
            started_ids, returned_ids, count_errors = set(), set(), []
            for path in sorted(destination.glob("batch-*/ATTEMPTS.jsonl")):
                try:
                    lines = path.read_text().splitlines()
                except Exception as count_exc:
                    count_errors.append({"file": str(path), "error": str(count_exc)})
                    continue
                for number, line in enumerate(lines, start=1):
                    try:
                        event = json.loads(line)
                        if event["event"] == "request_started":
                            started_ids.add(event["case_id"])
                        elif event["event"] == "request_returned":
                            returned_ids.add(event["case_id"])
                    except Exception as count_exc:
                        count_errors.append(
                            {"file": str(path), "line": number, "error": str(count_exc)}
                        )
            for path in sorted(destination.glob("batch-*/FAILURE.json")):
                try:
                    retained = json.loads(path.read_text())
                    returned_ids.update(
                        row["case_id"] for row in retained["returned_rows"]
                    )
                    returned_ids.update(
                        retained["returned_without_sealed_row_case_ids"]
                    )
                except Exception as count_exc:
                    count_errors.append({"file": str(path), "error": str(count_exc)})
            result = {
                "model_id": entry["model_id"],
                "status": "failed_with_retained_population",
                "phase": "snapshot_setup_or_finalization",
                "exception": type(exc).__name__,
                "message": str(exc),
                "traceback": traceback.format_exc(),
                "complete_batches": None,
                "planned_requests": (1 if qualification else 16) * BATCH_SIZE,
                "attempted_requests": len(started_ids),
                "returned_requests": len(returned_ids),
                "count_scope": "retained attempt/return/failure receipts; parse errors explicitly retained",
                "count_reconstruction_errors": count_errors,
            }
            write_json(destination / "OUTER_FAILURE.json", result)
        results.append(result)
    verify_source(source_manifest, source_sha256)
    complete = all(row["status"] == "complete" for row in results)
    report = {
        "binding": binding,
        "status": "complete_assigned_shard"
        if complete
        else "failed_with_retained_population",
        "assigned_model_ids": [row["model_id"] for row in entries],
        "runs": results,
        "complete_formal_population": not qualification
        and complete
        and len(entries) == len(allowed),
    }
    write_json(output / "RESULTS.json", report)
    return report


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--registry", required=True)
    parser.add_argument("--registry-sha256", required=True)
    parser.add_argument("--source-manifest", required=True)
    parser.add_argument("--source-sha256", required=True)
    parser.add_argument("--output", required=True)
    parser.add_argument("--model-id", action="append", default=[])
    parser.add_argument("--qualification-mode", action="store_true")
    parser.add_argument("--qualification")
    parser.add_argument("--qualification-sha256")
    args = parser.parse_args()
    result = run(
        args.registry,
        args.registry_sha256,
        args.source_manifest,
        args.source_sha256,
        args.output,
        selected_models=args.model_id,
        qualification=args.qualification_mode,
        qualification_path=args.qualification,
        qualification_sha256=args.qualification_sha256,
    )
    print(json.dumps(result, sort_keys=True), flush=True)
    if result["status"] != "complete_assigned_shard":
        raise SystemExit(1)


if __name__ == "__main__":
    main()
