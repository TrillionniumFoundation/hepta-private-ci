"""Complete sixteen-run acceptance and twenty new execution-model packets."""

from dataclasses import asdict
import json
import math
from pathlib import Path

import torch

from .contract import digest
from .model import tensor_digest
from .predictable_baseline_v3 import HistoricalResidualBaseline
from .sampled_action_cv_analysis_v1 import validate_models
from .sampled_action_cv_checkpoint_v1 import restore_checkpoint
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
    make_critic_optimizer,
)
from .sampled_action_cv_execution_v1 import model_execution_snapshot
from .sampled_action_cv_model_v1 import ActionCvJointGeneratorV1
from .sampled_action_cv_plan_v1 import (
    ACTION_COEFFICIENTS,
    BATCH_SIZE,
    DESCRIPTOR_KEYS,
    HISTORICAL_REGISTRY,
    INITIAL_MODEL_SHA256,
    UPDATES,
    all_runs,
    identity,
    model_population,
    protocol,
    run_id,
    update_cases,
    validate_update_population,
)
from .sampled_action_cv_runtime_v1 import TRAJECTORY_SCHEMA
from .sampled_action_cv_worker_v1 import (
    SCHEMA as WORKER_SCHEMA,
    validate_training_qualification,
)
from .sampled_branch_worker_v3 import _verify_actual_record
from .sampled_training_checkpoint_v3 import save_torch, write_json
from .sampled_training_update_v3 import frozen_digest, make_optimizer, parameter_groups


SCHEMA = "hepta.action-conditional-cv-model-registry.v1"
PACKET_SCHEMA = "hepta.action-conditional-cv-evaluation-model.v1"
COLLECTION_SCHEMA = "hepta.complete-action-cv-training-collection.v1"


def _new_model(config):
    keys = (
        "width",
        "depth",
        "mode",
        "boundary",
        "observation",
        "controller_width",
        "matched_to",
        "token_limit",
    )
    before = tensor_digest(torch.get_rng_state())
    with torch.random.fork_rng(devices=[]):
        torch.manual_seed(0)
        model = ActionCvJointGeneratorV1(**{key: config[key] for key in keys})
    if model.config != config:
        raise ValueError("Unregistered evaluation-model configuration")
    groups = parameter_groups(model)
    model.eval()
    if tensor_digest(torch.get_rng_state()) != before:
        raise ValueError("Evaluation restore consumed global RNG")
    return model, groups


def _validate_run(
    directory, result, initial_entry, source_sha256, qualification_sha256, initial_state
):
    ancestor, arm, replicate = result["ancestor"], result["arm"], result["replicate"]
    identifier = run_id(ancestor, arm, replicate)
    binding = {
        "schema": WORKER_SCHEMA,
        "run_id": identifier,
        "source_sha256": source_sha256,
        "protocol_sha256": identity(protocol()),
        "historical_registry_sha256": HISTORICAL_REGISTRY,
        "initial_packet_sha256": initial_entry["packet_sha256"],
        "initial_model_sha256": initial_entry["model_sha256"],
        "qualification": False,
        "qualification_sha256": qualification_sha256,
        "runtime": runtime_identity(),
    }
    plan = json.loads((directory / "RUN_PLAN.json").read_bytes())
    planned = [
        case
        for update in range(UPDATES)
        for case in update_cases(ancestor, arm, replicate, update)
    ]
    if (
        result.get("schema") != WORKER_SCHEMA
        or result.get("binding") != binding
        or plan.get("binding") != binding
        or result.get("status") != "complete"
        or result.get("complete_formal_endpoint") is not True
        or any(
            result.get(key) != UPDATES
            for key in ("planned_updates", "completed_updates")
        )
        or any(
            result.get(key) != UPDATES * BATCH_SIZE
            for key in (
                "planned_requests",
                "attempted_requests",
                "returned_requests",
                "committed_update_requests",
            )
        )
        or result.get("failure_count") != 0
        or result.get("frozen_model_critics_unchanged") is not True
        or result.get("initial_model_sha256") != INITIAL_MODEL_SHA256[ancestor]
        or plan.get("planned_cases") != [asdict(case) for case in planned]
        or plan.get("planned_case_ids") != [case.case_id for case in planned]
        or len(result.get("updates", [])) != UPDATES
        or result.get("not_attempted_case_ids")
        or result.get("attempted_not_returned_case_ids")
        or result.get("returned_active_without_row_receipt_case_ids")
    ):
        raise ValueError(
            "A failed, partial or differently bound endpoint cannot enter the registry"
        )
    events = [
        json.loads(line)
        for line in (directory / "ATTEMPTS.jsonl").read_text().splitlines()
    ]
    if len(events) != 2 * len(planned):
        raise ValueError("Incomplete original attempt/return journal")
    for index, case in enumerate(planned):
        started, returned = events[2 * index : 2 * index + 2]
        if (
            started["event"] != "request_started"
            or returned["event"] != "request_returned"
            or started["case"] != asdict(case)
            or returned["case"] != asdict(case)
            or started["case_id"] != case.case_id
            or returned["case_id"] != case.case_id
        ):
            raise ValueError(
                "A request was replaced, reordered or not actually returned"
            )
    historical = HistoricalResidualBaseline(strength=1.0)
    progress = critic_progress()
    prior_model = result["initial_model_sha256"]
    initial_checkpoint = json.loads(
        (directory / "checkpoints" / "CHECKPOINT-0000.pt.json").read_bytes()
    )
    if (
        initial_checkpoint["binding"] != binding
        or initial_checkpoint["completed_updates"] != 0
        or initial_checkpoint["history"] != historical.state()
        or initial_checkpoint["critic_progress"] != progress
        or initial_checkpoint["complete_update_prefix_sha256"] != digest([])
        or initial_checkpoint["path"] != "CHECKPOINT-0000.pt"
        or initial_checkpoint["exported"] is not True
        or sha(directory / "checkpoints" / initial_checkpoint["path"])
        != initial_checkpoint["sha256"]
        or any(initial_checkpoint[key] != value for key, value in initial_state.items())
    ):
        raise ValueError(
            "Initial model, empty Adam states or zero auxiliary critic differ"
        )
    prior_model_optimizer = initial_checkpoint["optimizer_sha256"]
    prior_critic = initial_checkpoint["critic_sha256"]
    prior_critic_optimizer = initial_checkpoint["critic_optimizer_sha256"]
    prefix = []
    for index, reported in enumerate(result["updates"]):
        root = directory / "updates" / f"update-{index:04d}"
        update = json.loads((root / "UPDATE.json").read_bytes())
        if (
            update != reported
            or update["update"] != index
            or update["completed_updates"] != index + 1
        ):
            raise ValueError("Update receipt differs from the complete run summary")
        rows = json.loads((root / "ROWS.json").read_bytes())
        population = validate_update_population(rows, ancestor, arm, replicate, index)
        if population != update["population"] or population["failures"] != 0:
            raise ValueError("A complete zero-failure training batch is required")
        snapshot = historical.begin_update(index, BATCH_SIZE)
        if json.loads((root / "BASELINE.json").read_bytes()) != snapshot.receipt():
            raise ValueError("Training used a different historical baseline")
        frozen = json.loads((root / "FROZEN_CRITIC.json").read_bytes())
        fit = pinned_json(root / "CRITIC_FIT.json", update["critic_fit_sha256"])
        expected_frozen_binding = {
            "update": index,
            "run_id": identifier,
            "source_sha256": source_sha256,
            "model_sha256": prior_model,
            "baseline_sha256": digest(snapshot.receipt()),
            "baseline_mean": float(snapshot.mean),
        }
        if (
            frozen.get("binding") != expected_frozen_binding
            or frozen.get("progress") != progress
            or frozen.get("critic_sha256") != prior_critic
            or digest(frozen) != update["frozen_critic_receipt_sha256"]
            or sha(root / "FROZEN_CRITIC.pt") != update["frozen_critic_file_sha256"]
            or sha(root / "CRITIC_SUPERVISION.pt")
            != update["critic_supervision_sha256"]
            or sha(root / "RAW_CORE_GRADIENTS.pt") != update["raw_core_gradient_sha256"]
            or fit["frozen_snapshot_sha256"] != digest(frozen)
            or fit["critic_before_sha256"] != prior_critic
            or fit["optimizer_before_sha256"] != prior_critic_optimizer
            or fit["progress_before"] != progress
            or fit["progress_after"] != update["critic_progress"]
            or fit["model_updated_before_critic_fit"] is not True
        ):
            raise ValueError(
                "Auxiliary critic history, update ordering or retained tensors changed"
            )
        frozen_payload = torch.load(
            root / "FROZEN_CRITIC.pt", map_location="cpu", weights_only=True
        )
        if (
            frozen_payload["receipt"] != frozen
            or frozen_payload["receipt_sha256"] != digest(frozen)
            or tensor_digest(frozen_payload["parameters"]) != prior_critic
        ):
            raise ValueError("Actual frozen critic tensor snapshot differs")
        stats = update["statistics"]
        if (
            stats["optimizer_steps"] != 1
            or stats["action_coefficient"] != ACTION_COEFFICIENTS[arm]
            or stats["coefficient"] != 1.0
            or stats["anchor_weight"] != 0.05
            or stats["model_before_sha256"] != prior_model
            or update["model_before_sha256"] != prior_model
            or stats["model_after_sha256"] != update["model_after_sha256"]
            or fit["model_before_and_after_sha256"] != update["model_after_sha256"]
            or stats["model_optimizer_before_sha256"] != prior_model_optimizer
            or stats["critic_snapshot_sha256"] != digest(frozen)
            or stats["numeric_loss_byte_identical"] is not True
            or stats["single_scalar_objective_gradient"] is not True
            or stats["critic_frozen_unchanged"] is not True
            or stats["same_batch_critic_fit"] is not False
            or stats["action_state_detached"] is not False
            or stats["objective_replaced_by_critic"] is not False
            or stats["action_nodes"] != fit["nodes"]
        ):
            raise ValueError("The complete action-CV objective/update identity differs")
        supervision = torch.load(
            root / "CRITIC_SUPERVISION.pt", map_location="cpu", weights_only=True
        )
        supervision_rows = [
            {key: value for key, value in row.items() if key != "features"}
            | {"features_sha256": tensor_digest(row["features"])}
            for row in supervision
        ]
        if (
            supervision_rows != fit["supervision_rows"]
            or len(supervision_rows) != fit["nodes"]
        ):
            raise ValueError(
                "Retained critic supervision differs from the exact fitted population"
            )
        expected_node_keys = []
        for episode in stats["action_episodes"]:
            for node in episode["nodes"]:
                expected_node_keys.append(
                    (episode["case_id"], node["action_index"], node["action"])
                )
        if [
            (row["case_id"], row["action_index"], row["action"]) for row in supervision
        ] != expected_node_keys:
            raise ValueError("A stochastic training node was omitted or replaced")
        expected_progress = {
            "completed_batches": progress["completed_batches"] + 1,
            "optimizer_steps": progress["optimizer_steps"] + int(bool(supervision)),
            "supervised_nodes": progress["supervised_nodes"] + len(supervision),
            "history_sha256": digest(
                {
                    "prior": progress["history_sha256"],
                    "snapshot": digest(frozen),
                    "rows": supervision_rows,
                }
            ),
        }
        if fit["progress_after"] != expected_progress or fit["optimizer_steps"] != int(
            bool(supervision)
        ):
            raise ValueError(
                "Critic optimizer/progress does not match complete detached node history"
            )
        for row in supervision:
            if (
                row["features"].shape != (1, 12120)
                or row["features"].requires_grad
                or not bool(torch.isfinite(row["features"]).all())
                or row["baseline"] != float(snapshot.mean)
                or row["F_used"] != row["F_raw"] - row["baseline"]
                or row["critic_snapshot_sha256"] != digest(frozen)
            ):
                raise ValueError(
                    "Critic supervision used changed features, labels or baseline"
                )
        for position, (row, case) in enumerate(
            zip(rows, update_cases(ancestor, arm, replicate, index), strict=True)
        ):
            episode_dir = root / f"episode-{position:02d}"
            record = pinned_json(
                episode_dir / "TRAJECTORY.json", row["trajectory_sha256"]
            )
            close = pinned_json(
                episode_dir / "AUDIT_CLOSE.json", row["audit_close_sha256"]
            )
            _verify_actual_record(episode_dir, record)
            if (
                record.get("schema") != TRAJECTORY_SCHEMA
                or record["failure"] is not None
                or record["parameter_snapshot_sha256"] != prior_model
                or record["learning_baseline_receipt"] != snapshot.receipt()
                or record["learning_baseline_sha256"] != digest(snapshot.receipt())
                or record["seeds"]["policy"] != case.seed
                or record["source_id"] != case.source_id
                or record["observer_snapshot"]["namespace"] != case.namespace
                or record["budget"]["initial_service_credits"] != case.budget
                or record["service_only_return"] != row["service_only_return"]
                or close["net_with_audit_close"] != row["net_with_audit_close"]
                or len(record["core_trace_files"]) != row["content_transitions"]
                or [r["selected_action"] for r in record["actions"]] != row["actions"]
            ):
                raise ValueError(
                    "Actual training files differ from their admitted source/stream/model/baseline"
                )
        values = update["committed_history_values"]
        if (
            values != stats["canonical_text_rb_risks"]
            or len(values) != BATCH_SIZE
            or not all(math.isfinite(value) for value in values)
        ):
            raise ValueError(
                "Historical values are not the complete canonical actual risk estimates"
            )
        historical.commit(snapshot, values)
        if historical.state() != update["history"]:
            raise ValueError("Complete historical baseline arithmetic differs")
        progress = fit["progress_after"]
        prior_model = update["model_after_sha256"]
        prior_model_optimizer = stats["model_optimizer_after_sha256"]
        prior_critic = fit["critic_after_sha256"]
        prior_critic_optimizer = fit["optimizer_after_sha256"]
        prefix.append({"update": index, "sha256": sha(root / "UPDATE.json")})
    final = result["final_checkpoint"]
    optimizer_journal = [
        json.loads(line)
        for line in (directory / "OPTIMIZER_EVENTS.jsonl").read_text().splitlines()
    ]
    expected_events = []
    for update in result["updates"]:
        expected_events.extend(
            [
                (update["update"], "model", "started"),
                (update["update"], "model", "returned"),
            ]
        )
        if update["statistics"]["action_nodes"]:
            expected_events.extend(
                [
                    (update["update"], "critic", "started"),
                    (update["update"], "critic", "returned"),
                ]
            )
    if [
        (row["update"], row["owner"], row["event"]) for row in optimizer_journal
    ] != expected_events:
        raise ValueError(
            "Actual model/critic optimizer events are missing, reordered or duplicated"
        )
    counts = {
        "model_started": 0,
        "model_returned": 0,
        "critic_started": 0,
        "critic_returned": 0,
    }
    for row in optimizer_journal:
        counts[row["owner"] + "_" + row["event"]] += 1
        if row["counts"] != counts:
            raise ValueError("Optimizer event counts differ from the original journal")
    if (
        counts != result["optimizer_events"]
        or counts["model_returned"] != UPDATES
        or counts["critic_returned"] != progress["optimizer_steps"]
    ):
        raise ValueError("Final optimizer return counts differ from committed progress")
    if (
        historical.state() != result["history"]
        or progress != result["critic_progress"]
        or final["binding"] != binding
        or final["completed_updates"] != UPDATES
        or final["exported"] is not True
        or Path(final["path"]).name != final["path"]
        or final["model_sha256"] != prior_model
        or result["final_model_sha256"] != prior_model
        or final["optimizer_sha256"] != prior_model_optimizer
        or final["critic_sha256"] != prior_critic
        or final["critic_optimizer_sha256"] != prior_critic_optimizer
        or final["critic_progress"] != progress
        or final["complete_update_prefix_sha256"] != digest(prefix)
    ):
        raise ValueError(
            "Final model/double-Adam/critic/history is not the complete committed endpoint"
        )
    return binding, prefix


def build_registry(
    collection_path,
    collection_sha256,
    historical_registry_path,
    source_manifest,
    source_sha256,
    qualification_path,
    qualification_sha256,
    output,
):
    source = verify_source(source_manifest, source_sha256)
    validate_training_qualification(
        qualification_path, qualification_sha256, source_sha256
    )
    historical = read_historical_inputs(historical_registry_path)
    initial_entries = {
        row["ancestor"]: row for row in historical["models"] if row["kind"] == "initial"
    }
    collection = pinned_json(collection_path, collection_sha256)
    if (
        collection.get("schema") != COLLECTION_SCHEMA
        or collection.get("source_sha256") != source_sha256
        or collection.get("qualification_sha256") != qualification_sha256
    ):
        raise ValueError("Complete new training collection binding differs")
    discovered = {}
    for descriptor in collection["shards"]:
        root = Path(descriptor["root"]).resolve()
        report = pinned_json(root / "RESULTS.json", descriptor["results_sha256"])
        if (
            report.get("schema") != WORKER_SCHEMA
            or report.get("status") != "complete_assigned_runs"
            or report.get("source_sha256") != source_sha256
            or report.get("runtime") != runtime_identity()
            or report.get("protocol_sha256") != identity(protocol())
            or report.get("qualification") is not False
            or report.get("qualification_sha256") != qualification_sha256
            or report.get("failed_or_missing_runs_filtered") is not False
        ):
            raise ValueError(
                "A partial/failed/mixed-runtime shard cannot enter the complete registry"
            )
        named = []
        for row in report["runs"]:
            identifier = run_id(row["ancestor"], row["arm"], row["replicate"])
            if identifier in discovered:
                raise ValueError("Duplicate trained endpoint")
            run_root = root / identifier
            actual = json.loads((run_root / "RESULTS.json").read_bytes())
            if actual != row:
                raise ValueError("Run summary is not its original retained result")
            discovered[identifier] = (run_root, actual)
            named.append(identifier)
        if named != report["assigned_run_ids"] or report["completed_runs"] != len(
            named
        ):
            raise ValueError("Shard assignment/order/completion count differs")
    expected = [run_id(*row) for row in all_runs()]
    if set(discovered) != set(expected) or len(discovered) != 16:
        raise ValueError(
            "All sixteen registered endpoints, including any failure, are required"
        )
    output = Path(output)
    output.mkdir(parents=True, exist_ok=False)
    models = []
    for descriptor in model_population():
        initial_entry = initial_entries[descriptor["ancestor"]]
        model, groups, imported = import_historical_endpoint(
            historical_registry_path, initial_entry
        )
        initial_frozen = frozen_digest(model)
        history = HistoricalResidualBaseline(strength=1.0)
        critic = ActionValueCritic()
        optimizer, critic_optimizer = (
            make_optimizer(groups),
            make_critic_optimizer(critic),
        )
        progress = critic_progress()
        if descriptor["kind"] == "initial":
            provenance = {
                "initial_import": imported,
                "new_auxiliary_critic_initial_sha256": tensor_digest(
                    critic.state_dict()
                ),
            }
        else:
            directory, result = discovered[descriptor["model_id"]]
            initial_state = {
                "model_sha256": tensor_digest(model.state_dict()),
                "optimizer_sha256": tensor_digest(optimizer.state_dict()),
                "critic_sha256": tensor_digest(critic.state_dict()),
                "critic_optimizer_sha256": tensor_digest(critic_optimizer.state_dict()),
            }
            binding, prefix = _validate_run(
                directory,
                result,
                initial_entry,
                source_sha256,
                qualification_sha256,
                initial_state,
            )
            final = result["final_checkpoint"]
            restored, progress = restore_checkpoint(
                directory / "checkpoints" / final["path"],
                final["sha256"],
                model,
                optimizer,
                critic,
                critic_optimizer,
                history,
                binding,
                prefix,
            )
            if restored != UPDATES or history.state() != result["history"]:
                raise ValueError("Complete endpoint restoration failed")
            provenance = {
                "training_result_sha256": sha(directory / "RESULTS.json"),
                "full_checkpoint": final,
                "run_id": descriptor["model_id"],
                "all_32_actual_updates_and_160_requests_verified": True,
                "both_Adam_states_and_auxiliary_critic_strictly_restored": True,
            }
        if frozen_digest(model) != initial_frozen:
            raise ValueError("A registered frozen model critic changed")
        payload = {
            "schema": PACKET_SCHEMA,
            "source_sha256": source_sha256,
            "protocol_sha256": identity(protocol()),
            "qualification_sha256": qualification_sha256,
            "runtime": runtime_identity(),
            "descriptor": descriptor,
            "config": model.config,
            "model": model.state_dict(),
            "model_sha256": tensor_digest(model.state_dict()),
            "history": history.state(),
            "critic_progress": progress,
            "auxiliary_critic_sha256": tensor_digest(critic.state_dict()),
            "auxiliary_critic_used_in_deployed_policy": False,
            "execution_snapshot": model_execution_snapshot(model),
            "provenance": provenance,
        }
        filename = descriptor["model_id"] + ".pt"
        pin = save_torch(output / filename, payload)
        models.append(
            {
                **descriptor,
                "packet": filename,
                "packet_sha256": pin,
                "packet_bytes": (output / filename).stat().st_size,
                "model_sha256": payload["model_sha256"],
                "history": payload["history"],
                "critic_progress": progress,
                "auxiliary_critic_sha256": payload["auxiliary_critic_sha256"],
                "provenance": provenance,
            }
        )
    validate_models(models)
    registry = {
        "schema": SCHEMA,
        "source_sha256": source_sha256,
        "source": source,
        "protocol_sha256": identity(protocol()),
        "qualification_sha256": qualification_sha256,
        "runtime": runtime_identity(),
        "historical_registry_sha256": HISTORICAL_REGISTRY,
        "training_collection_sha256": collection_sha256,
        "models": models,
        "qualification": False,
        "historical_trained_models_are_formal_controls": False,
    }
    write_json(output / "MODEL_REGISTRY.json", registry)
    registry_path = output / "MODEL_REGISTRY.json"
    for entry in models:
        loaded, restored_history = load_model(registry_path, entry, source_sha256)
        if (
            tensor_digest(loaded.state_dict()) != entry["model_sha256"]
            or restored_history != entry["history"]
        ):
            raise ValueError("New evaluation packet roundtrip differs")
    result = {
        "status": "complete",
        "registry_sha256": sha(registry_path),
        "models": 20,
        "complete_training_endpoints": 16,
        "training_requests_verified": 2560,
        "all_packets_strictly_restored": True,
        "new_scientific_requests": 0,
    }
    write_json(output / "RESULTS.json", result)
    return result


def read_registry(
    path, pin, source_sha256, *, qualification=False, require_execution_runtime=True
):
    registry = pinned_json(path, pin)
    if (
        qualification is not False
        or registry.get("schema") != SCHEMA
        or registry.get("source_sha256") != source_sha256
        or registry.get("protocol_sha256") != identity(protocol())
        or registry.get("qualification") is not False
        or registry.get("historical_registry_sha256") != HISTORICAL_REGISTRY
        or registry.get("historical_trained_models_are_formal_controls") is not False
        or (require_execution_runtime and registry.get("runtime") != runtime_identity())
    ):
        raise ValueError(
            "The complete twenty-model new source/runtime registry is required"
        )
    validate_models(registry["models"])
    return registry


def load_model(registry_path, entry, source_sha256, *, qualification=False):
    if qualification is not False or Path(entry["packet"]).name != entry["packet"]:
        raise ValueError("Unregistered evaluation-model packet path or role")
    path = Path(registry_path).parent / entry["packet"]
    if (
        sha(path) != entry["packet_sha256"]
        or path.stat().st_size != entry["packet_bytes"]
    ):
        raise ValueError("Evaluation model packet bytes changed")
    registry = json.loads(Path(registry_path).read_bytes())
    value = torch.load(path, map_location="cpu", weights_only=True)
    if (
        value.get("schema") != PACKET_SCHEMA
        or value["source_sha256"] != source_sha256
        or value["protocol_sha256"] != identity(protocol())
        or value["qualification_sha256"] != registry["qualification_sha256"]
        or value["runtime"] != registry["runtime"]
        or value["descriptor"] != {key: entry[key] for key in DESCRIPTOR_KEYS}
        or value["history"] != entry["history"]
        or value["critic_progress"] != entry["critic_progress"]
        or value["auxiliary_critic_sha256"] != entry["auxiliary_critic_sha256"]
        or value["provenance"] != entry["provenance"]
        or value["model_sha256"] != entry["model_sha256"]
        or tensor_digest(value["model"]) != entry["model_sha256"]
    ):
        raise ValueError("Evaluation packet source/run/model/history binding changed")
    model, _ = _new_model(value["config"])
    model.load_state_dict(value["model"], strict=True)
    if (
        tensor_digest(model.state_dict()) != entry["model_sha256"]
        or model_execution_snapshot(model) != value["execution_snapshot"]
    ):
        raise ValueError(
            "Evaluation-model complete execution snapshot restoration differs"
        )
    return model, value["history"]
