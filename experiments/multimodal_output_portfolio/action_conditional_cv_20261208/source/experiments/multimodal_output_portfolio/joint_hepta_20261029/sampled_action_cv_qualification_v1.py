"""Complete 64-request qualification of the independent action-CV owner."""

import contextlib
import json
from pathlib import Path
import shutil
import time
import traceback
import unittest

import torch

from .contract import digest
from .mechanism_data import batch
from .model import tensor_digest
from .predictable_baseline_v3 import HistoricalResidualBaseline
from .sampled_action_cv_contract_v1 import (
    configure_and_validate_runtime,
    import_historical_endpoint,
    pinned_json,
    read_historical_inputs,
    sha,
    verify_source,
)
from .sampled_action_cv_critic_v1 import (
    ActionValueCritic,
    critic_progress,
    freeze_critic,
)
from .sampled_action_cv_execution_v1 import RestorationObserver
from .sampled_action_cv_gradient_v1 import finite_action_check
from .sampled_action_cv_plan_v1 import (
    HISTORICAL_REGISTRY,
    all_runs,
    identity,
    numeric_qualification_binding,
    protocol,
    qualification_cases,
    qualification_models,
)
from .sampled_action_cv_reference_media_v1 import sampled_service_cv_loss
from .sampled_action_cv_reference_replay_v1 import replay_sampled
from .sampled_action_cv_replay_v1 import replay_with_action_nodes
from .sampled_action_cv_runtime_v1 import execute_sampled
from .sampled_action_cv_update_v1 import same_gradients
from .sampled_action_cv_worker_v1 import QUALIFICATION_SCHEMA, cpu_seconds, run_training
from .sampled_branch_worker_v3 import _verify_actual_record
from .sampled_random_streams_v3 import SampledSeedPlan
from .sampled_training_checkpoint_v3 import save_torch, write_json


def _failure(phase, exception):
    return {
        "phase": phase,
        "exception": type(exception).__name__,
        "message": str(exception),
        "traceback": traceback.format_exc(),
    }


def _replay_values(replay):
    return {
        "record": digest(replay.record),
        "terminal": tensor_digest(replay.terminal_state.tensors()),
        "readback": tensor_digest(replay.readback),
        "scores": {
            name: tensor_digest(getattr(replay, name + "_log_probability"))
            for name in ("action", "kernel", "media", "text", "joint")
        },
        "conditional_scores": tensor_digest(replay.conditional_scores),
    }


def _loss_gradient_parity(model, references, captures, targets, snapshot):
    left, left_statistics, left_values = sampled_service_cv_loss(
        model, references, targets, snapshot, coefficient=1.0, anchor_weight=0.05
    )
    right, right_statistics, right_values = sampled_service_cv_loss(
        model,
        [row.base for row in captures],
        targets,
        snapshot,
        coefficient=1.0,
        anchor_weight=0.05,
    )
    named = [(name, p) for name, p in model.named_parameters() if p.requires_grad]
    left_gradients = torch.autograd.grad(left, [p for _, p in named], allow_unused=True)
    right_gradients = torch.autograd.grad(
        right, [p for _, p in named], allow_unused=True
    )
    checks = {
        "numeric_loss_byte_equal": tensor_digest(left.detach())
        == tensor_digest(right.detach()),
        "statistics_equal": left_statistics == right_statistics,
        "risk_history_values_equal": left_values == right_values,
        "all_named_gradients_and_None_byte_equal": same_gradients(
            left_gradients, right_gradients, byte_exact=True
        ),
    }
    if not all(checks.values()):
        raise ValueError(
            "Live node capture changed the complete original media-CV/anchor graph"
        )
    return {
        **checks,
        "trainable_parameters": len(named),
        "trainable_elements": sum(p.numel() for _, p in named),
        "reference_gradient_tensor_tree_sha256": tensor_digest(
            dict(zip((name for name, _ in named), left_gradients, strict=True))
        ),
        "capture_gradient_tensor_tree_sha256": tensor_digest(
            dict(zip((name for name, _ in named), right_gradients, strict=True))
        ),
        "raw_full_parity_gradients_retained": False,
        "raw_full_finite_action_gradients_are_separately_retained": True,
        "actual_requests_added": 0,
    }


def _inventory(output):
    rows = {}
    for path in sorted(output.rglob("*")):
        if path.is_symlink():
            raise ValueError("Unexpected symlink in the owned qualification output")
        if path.is_file():
            rows[str(path.relative_to(output))] = {
                "sha256": sha(path),
                "bytes": path.stat().st_size,
            }
    write_json(
        output / "ALL_FILES.json",
        {
            "schema": "hepta.action-cv-qualified-local-files.v1",
            "files": rows,
            "member_count": len(rows),
            "total_bytes": sum(row["bytes"] for row in rows.values()),
            "archive_transport_verification": "separate dispatcher receipt; not claimed by this inventory",
        },
    )
    return rows


def qualify(
    registry_path,
    checkpoint_manifest,
    numerical_qualification_path,
    numerical_qualification_sha256,
    source_manifest,
    source_sha256,
    output,
):
    started, started_cpu = time.perf_counter(), cpu_seconds()
    environment = configure_and_validate_runtime(
        numerical_qualification_path, numerical_qualification_sha256
    )
    numerical = numeric_qualification_binding(
        pinned_json(numerical_qualification_path, numerical_qualification_sha256),
        numerical_qualification_sha256,
        actual_environment=environment,
    )
    source = verify_source(source_manifest, source_sha256)
    registry = read_historical_inputs(registry_path)
    models = qualification_models(registry)
    cases = qualification_cases(models)
    output = Path(output)
    output.mkdir(parents=True, exist_ok=False)
    shutil.copyfile(
        numerical_qualification_path, output / "NUMERICAL_QUALIFICATION.json"
    )
    if sha(output / "NUMERICAL_QUALIFICATION.json") != numerical_qualification_sha256:
        raise ValueError(
            "Numerical qualification changed while retaining its exact input"
        )
    expected_free = (
        3 * protocol()["qualification"]["raw_gradient_parameter_upper_bound_bytes"]
        + 512 * 1024**2
    )
    free = shutil.disk_usage(output).free
    plan = {
        "schema": QUALIFICATION_SCHEMA,
        "protocol": protocol(),
        "protocol_sha256": identity(protocol()),
        "source": source,
        "runtime": environment,
        "numeric_qualification": numerical,
        "historical_registry_sha256": HISTORICAL_REGISTRY,
        "models": models,
        "cases": cases,
        "training_runs": [list(row) for row in all_runs(qualification=True)],
        "actual_request_budget": 64,
        "component_tests": 11,
        "preflight_free_bytes": free,
        "required_free_bytes": expected_free,
        "original_qualification_reused": False,
        "formal_evaluation_requests": 0,
        "full_finite_action_named_gradients_retained": True,
    }
    write_json(output / "PLAN.json", plan)
    for name in ("episodes", "gradients", "models"):
        (output / name).mkdir()
    observations, failures, gradient_rows, model_rows = [], [], [], []
    attempted_ids, returned_ids = [], []
    test_summary, training = None, None
    try:
        if free < expected_free:
            raise ValueError(
                "Insufficient capacity for full raw qualification and its archive; no scientific request admitted"
            )
        # Validate all twelve exact original packet bytes before the first
        # actual request; qualification never chooses a smaller subset.
        entries = {row["model_id"]: row for row in registry["models"]}
        for model in models:
            entry = entries[model["model_id"]]
            path = Path(registry_path).parent / entry["packet"]
            if (
                Path(entry["packet"]).name != entry["packet"]
                or sha(path) != entry["packet_sha256"]
            ):
                raise ValueError(
                    "A required historical input packet is missing or changed"
                )
        suite = unittest.TestSuite(
            [
                unittest.defaultTestLoader.loadTestsFromName(
                    __package__ + ".test_sampled_action_cv_v1"
                ),
                unittest.defaultTestLoader.loadTestsFromName(
                    __package__ + ".test_sampled_action_cv_analysis_v1"
                ),
            ]
        )
        if suite.countTestCases() != 11:
            raise ValueError(
                "The complete six mathematical/wiring and five population/statistical checks changed"
            )
        with (
            (output / "COMPONENT_TESTS.log").open("x") as stream,
            contextlib.redirect_stdout(stream),
            contextlib.redirect_stderr(stream),
        ):
            tests = unittest.TextTestRunner(stream=stream, verbosity=2).run(suite)
        test_summary = {
            "tests": tests.testsRun,
            "failures": len(tests.failures),
            "errors": len(tests.errors),
            "skipped": len(tests.skipped),
            "passed": tests.wasSuccessful() and not tests.skipped,
        }
        write_json(output / "COMPONENT_TESTS.json", test_summary)
        if not test_summary["passed"]:
            raise ValueError("Component qualification failed before neural requests")
        for descriptor in models:
            identifier = descriptor["model_id"]
            model_dir = output / "models" / identifier
            model_dir.mkdir()
            actual_cases = [case for case in cases if case["model_id"] == identifier]
            model_result = {
                "model_id": identifier,
                "planned_case_ids": [case["case_id"] for case in actual_cases],
                "status": "failed",
            }
            try:
                model, groups, imported = import_historical_endpoint(
                    registry_path, entries[identifier]
                )
                write_json(model_dir / "IMPORT.json", imported)
                history = HistoricalResidualBaseline(strength=1.0)
                snapshot = history.begin_update(0, len(actual_cases))
                critic = ActionValueCritic()
                frozen = freeze_critic(
                    critic,
                    critic_progress(),
                    {
                        "update": 0,
                        "run_id": "qualification-parity/" + identifier,
                        "source_sha256": source_sha256,
                        "model_sha256": tensor_digest(model.state_dict()),
                        "baseline_sha256": digest(snapshot.receipt()),
                        "baseline_mean": float(snapshot.mean),
                    },
                )
                write_json(model_dir / "FROZEN_CRITIC.json", frozen.receipt)
                references, captures, targets = [], [], []
                for case in actual_cases:
                    phase = "actual_episode"
                    case_dir = output / "episodes" / case["case_id"]
                    observation = {
                        "case": case,
                        "case_id": case["case_id"],
                        "status": "failed",
                    }
                    try:
                        context = case["context"]
                        public, target = batch(
                            [context["source_id"]], case["namespace"]
                        )
                        public = {
                            key: value if key == "tokens" else value.double()
                            for key, value in public.items()
                        }
                        observer = RestorationObserver(
                            target,
                            namespace=case["namespace"],
                            source_id=context["source_id"],
                        )
                        seed_plan = SampledSeedPlan(**case["seed_plan"])
                        attempted_ids.append(case["case_id"])
                        with torch.no_grad():
                            episode = execute_sampled(
                                model,
                                public,
                                observer,
                                case_dir,
                                seed=seed_plan.policy_seed,
                                source_id=context["source_id"],
                                initial_credits=context["budget"],
                                horizon=context["horizon"],
                                strategy="dynamic",
                                resource_observation="logical_zero",
                                sampled_seed_plan=seed_plan,
                                learning_baseline=snapshot,
                            )
                        returned_ids.append(case["case_id"])
                        record = episode.record
                        observation.update(
                            {
                                "failure": record["failure"],
                                "trajectory_sha256": sha(case_dir / "TRAJECTORY.json"),
                                "audit_close_sha256": sha(
                                    case_dir / "AUDIT_CLOSE.json"
                                ),
                                "media": record["artifact_sha256"],
                                "core_traces": record["core_trace_files"],
                                "initial_rng_sha256": record["initial_rng_sha256"],
                                "final_rng_sha256": record["final_rng_sha256"],
                                "actions": [
                                    row["selected_action"] for row in record["actions"]
                                ],
                                "service_only_return": record["service_only_return"],
                                "net_with_audit_close": record["net_with_audit_close"],
                            }
                        )
                        _verify_actual_record(case_dir, record)
                        if record["failure"] is not None:
                            raise ValueError(
                                "An admitted episode failure rejects complete qualification"
                            )
                        save_torch(
                            case_dir / "INPUTS.pt",
                            {"public": public, "target": target, "case": case},
                        )
                        phase = "reference_and_capture_replay"
                        reference = replay_sampled(model, public, observer, case_dir)
                        captured = replay_with_action_nodes(
                            model, public, observer, case_dir, frozen
                        )
                        if _replay_values(reference) != _replay_values(captured.base):
                            raise ValueError(
                                "Action capture changed original scores/state/readback"
                            )
                        observation["replay_byte_parity"] = _replay_values(reference)
                        references.append(reference)
                        captures.append(captured)
                        targets.append(target)
                        phase = "all_named_finite_action_gradients"
                        gradient = finite_action_check(
                            model,
                            public,
                            record,
                            case=case,
                            output=output / "gradients" / (case["case_id"] + ".pt"),
                        )
                        write_json(
                            output / "gradients" / (case["case_id"] + ".json"), gradient
                        )
                        gradient_rows.append(gradient)
                        observation["finite_action_gradient_receipt_sha256"] = sha(
                            output / "gradients" / (case["case_id"] + ".json")
                        )
                        observation["status"] = "passed"
                    except Exception as exception:
                        failure = _failure(phase, exception)
                        observation["qualification_failure"] = failure
                        failures.append({"case_id": case["case_id"], **failure})
                    observations.append(observation)
                    write_json(model_dir / (case["case_id"] + ".json"), observation)
                if len(references) != 2 or len(captures) != 2:
                    raise ValueError(
                        "Both original/captured replay rows are required; no successful subset"
                    )
                parity = _loss_gradient_parity(
                    model, references, captures, targets, snapshot
                )
                write_json(model_dir / "COMPLETE_LOSS_PARITY.json", parity)
                model_result.update(
                    status="passed",
                    complete_loss_parity=parity,
                    model_sha256=tensor_digest(model.state_dict()),
                    frozen_critic_unchanged=True,
                    parameter_groups={key: len(value) for key, value in groups.items()},
                )
            except Exception as exception:
                failure = _failure("complete_model_parity", exception)
                model_result["qualification_failure"] = failure
                failures.append({"model_id": identifier, **failure})
            model_rows.append(model_result)
            write_json(model_dir / "RESULTS.json", model_result)
        training = run_training(
            registry_path,
            checkpoint_manifest,
            source_manifest,
            source_sha256,
            output / "training",
            qualification=True,
        )
        if training["status"] != "complete_assigned_runs":
            failures.append(
                {
                    "phase": "actual_training",
                    "message": "At least one complete two-update run failed",
                }
            )
    except Exception as exception:
        failures.append(_failure("qualification_preflight_or_owner", exception))
    training_runs = [] if training is None else training.get("runs", [])
    train_updates = [
        update for run in training_runs for update in run.get("updates", [])
    ]
    actual_requests = len(returned_ids) + (
        0 if training is None else training["returned_requests"]
    )
    media_files = sum(len(row.get("media", {})) for row in observations)
    training_media = training_core = 0
    for path in (
        (output / "training").rglob("TRAJECTORY.json")
        if (output / "training").exists()
        else ()
    ):
        try:
            record = json.loads(path.read_bytes())
            training_media += len(record["artifact_sha256"])
            training_core += len(record["core_trace_files"])
            _verify_actual_record(path.parent, record)
        except Exception as exception:
            failures.append(
                {
                    "path": str(path),
                    **_failure("final_actual_training_files", exception),
                }
            )
    media_files += training_media
    roundtrips = sum(
        row.get("checkpoint_roundtrip") is not None for row in training_runs
    )
    shared_scalar = sum(
        update["statistics"]["joint_block_gradients_match_shared_scalar"] is True
        for update in train_updates
    )
    zero_embedding = sum(
        update["statistics"]
        .get("zero_head_embedding", {})
        .get("named_gradients_and_None_byte_equal")
        is True
        for update in train_updates
    )
    success = (
        not failures
        and test_summary is not None
        and test_summary["passed"]
        and len(observations) == len(returned_ids) == len(attempted_ids) == 24
        and all(row["status"] == "passed" for row in observations)
        and len(model_rows) == 12
        and all(row["status"] == "passed" for row in model_rows)
        and len(gradient_rows) == 24
        and actual_requests == 64
        and media_files == 256
        and len(training_runs) == 4
        and all(row["status"] == "complete" for row in training_runs)
        and roundtrips == 4
        and shared_scalar == 8
        and zero_embedding == 8
    )
    result = {
        "schema": QUALIFICATION_SCHEMA,
        "status": "qualified" if success else "failed",
        "source_sha256": source_sha256,
        "protocol_sha256": identity(protocol()),
        "runtime": environment,
        "numeric_qualification": numerical,
        "historical_registry_sha256": HISTORICAL_REGISTRY,
        "component_tests": test_summary,
        "planned_actual_requests": 64,
        "parity_attempted": len(attempted_ids),
        "parity_returned": len(returned_ids),
        "actual_requests": actual_requests,
        "actual_media_files": media_files,
        "actual_core_files": training_core
        + sum(len(row.get("core_traces", [])) for row in observations),
        "finite_action_gradient_groups": len(gradient_rows),
        "complete_training_runs": sum(
            row["status"] == "complete" for row in training_runs
        ),
        "strict_checkpoint_roundtrips": roundtrips,
        "actual_model_optimizer_step_returns": 0
        if training is None
        else training["optimizer_events"]["model_returned"],
        "actual_critic_optimizer_step_returns": 0
        if training is None
        else training["optimizer_events"]["critic_returned"],
        "complete_committed_joint_updates": sum(
            row["completed_updates"] for row in training_runs
        ),
        "optimizer_events": None if training is None else training["optimizer_events"],
        "common_scalar_gradient_checks": shared_scalar,
        "zero_head_embedding_checks": zero_embedding,
        "nonzero_baseline_zero_head_checks": sum(
            update["statistics"]
            .get("zero_head_embedding", {})
            .get("baseline_mean", 0.0)
            != 0.0
            for update in train_updates
        ),
        "actual_training": training,
        "model_parity": model_rows,
        "episode_observations": observations,
        "gradient_groups": gradient_rows,
        "failures": failures,
        "failure_count": len(failures),
        "not_attempted_parity_case_ids": [
            case["case_id"] for case in cases if case["case_id"] not in attempted_ids
        ],
        "attempted_not_returned_parity_case_ids": [
            case_id for case_id in attempted_ids if case_id not in returned_ids
        ],
        "all_declared_checks_passed": success,
        "full_population_retained": success,
        "archive_transport_verification": "required separately before formal dispatch",
        "formal_training_endpoints": 0,
        "formal_SELECTION_or_TEST_requests": 0,
        "training_benefit_or_whole_codec_gradient_identity_claimed": False,
        "whole_process_wall_seconds": time.perf_counter() - started,
        "whole_process_cpu_seconds": cpu_seconds() - started_cpu,
    }
    write_json(output / "RESULTS.json", result)
    if success:
        write_json(output / "QUALIFIED.json", result)
    _inventory(output)
    return result
