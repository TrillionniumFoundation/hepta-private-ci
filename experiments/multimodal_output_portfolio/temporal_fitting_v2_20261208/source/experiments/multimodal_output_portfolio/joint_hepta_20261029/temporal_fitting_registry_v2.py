"""Read-only complete temporal checkpoint chains and the fixed 28-model registry.

No model, optimizer or generator is instantiated. Full checkpoint bytes are
read with weights_only, and their tensors, buffers, execution flags, Adam and
history identities are checked without replaying any scientific request.
"""

import hashlib
import io
import json
import math
from pathlib import Path

import torch

from .contract import digest
from .model import tensor_digest
from .proper_fitting_worker_v4 import (
    HEAD_PREFIXES,
    PROFILE,
    completed_history,
    initial_history,
    validate_history,
    write_json,
)
from .temporal_fitting_contract_v2 import (
    read_pinned,
    relative_file,
    require,
    require_kernel_qualification_summary,
    valid_sha,
    verify_inventory,
)
from .temporal_fitting_plan_v2 import (
    ANCESTORS,
    ANCESTOR_MANIFEST_SHA256,
    ARM,
    REPLICATES,
    SCHEMA,
    all_runs,
    checkpoint_updates,
    identity,
    model_entries,
    protocol,
    run_id,
    training_cases,
    validate_chunk,
)


SCIENTIFIC_COMPONENTS = ("model", "buffers", "execution", "optimizer", "history")


def expected_binding(run, source_sha, protocol_pins, qualification_sha, environment):
    """Bind the actual qualified execution environment, not the collector host."""
    return {
        "schema": SCHEMA + ".training-binding",
        "source_manifest_sha256": source_sha,
        **protocol_pins,
        "qualification_sha256": qualification_sha,
        "role": "TRAIN",
        "original_ancestor_manifest_sha256": ANCESTOR_MANIFEST_SHA256,
        "ancestor": run["ancestor"],
        "ancestor_file_sha256": dict(ANCESTORS)[run["ancestor"]],
        "condition": run["condition"],
        "replicate": run["replicate"],
        "run_id": run["run_id"],
        "total_updates": run["updates"],
        "environment": environment,
        "runtime_payload_sha256": identity(environment),
    }


def read_checkpoint(directory, item, binding):
    path = relative_file(directory, item["path"])
    receipt_path = relative_file(directory, item["receipt_path"])
    receipt = json.loads(receipt_path.read_bytes())
    require(
        receipt == item["receipt"],
        "Checkpoint receipt differs from its complete chunk record",
    )
    require(
        receipt.get("schema") == PROFILE + ".checkpoint-receipt"
        and receipt.get("arm") == ARM
        and receipt.get("bindings") == binding
        and receipt.get("optimizer_and_history_retained") is True,
        "Checkpoint belongs to a different source, run, objective or execution profile",
    )
    require(
        type(receipt.get("completed_updates")) is int
        and valid_sha(receipt.get("file_sha256"))
        and valid_sha(receipt.get("payload_sha256")),
        "Incomplete checkpoint receipt",
    )
    raw = path.read_bytes()
    require(
        type(receipt.get("bytes")) is int
        and len(raw) == receipt["bytes"]
        and hashlib.sha256(raw).hexdigest() == receipt["file_sha256"],
        "Checkpoint file bytes changed",
    )
    payload = torch.load(io.BytesIO(raw), map_location="cpu", weights_only=True)
    require(
        type(payload) is dict
        and set(payload)
        == {
            "schema",
            "arm",
            "completed_updates",
            "model",
            "buffers",
            "execution",
            "optimizer",
            "history",
            "bindings",
            "randomness",
        },
        "Checkpoint omits or adds execution-state fields",
    )
    require(
        payload["schema"] == PROFILE + ".checkpoint"
        and payload["arm"] == ARM
        and payload["bindings"] == binding
        and payload["completed_updates"] == receipt["completed_updates"]
        and tensor_digest(payload) == receipt["payload_sha256"],
        "Complete checkpoint payload identity changed",
    )
    require(
        payload["randomness"]
        == "all_core_and_emission_streams_owned_by_predeclared_case_seed; no_persistent_training_RNG",
        "The checkpoint does not preserve the declared owned-randomness rule",
    )
    validate_history(payload["history"], receipt["completed_updates"])
    execution, state, buffers = (
        payload["execution"],
        payload["model"],
        payload["buffers"],
    )
    require(
        digest(execution) == receipt["model_execution_sha256"]
        and execution["parameter_state_sha256"] == tensor_digest(state),
        "Weights and execution snapshot disagree",
    )
    metadata = execution["parameter_metadata"]
    buffer_metadata = execution["buffers"]
    persistent = {name for name, row in buffer_metadata.items() if row["persistent"]}
    require(
        set(state) == set(metadata) | persistent
        and set(buffers) == set(buffer_metadata),
        "Persistent or nonpersistent checkpoint state is missing",
    )
    for name, info in metadata.items():
        value = state[name]
        require(
            torch.is_tensor(value)
            and value.device.type == "cpu"
            and value.dtype == torch.float64
            and bool(torch.isfinite(value).all())
            and list(value.shape) == info["shape"]
            and str(value.dtype) == info["dtype"]
            and info["requires_grad"] is (not name.startswith(HEAD_PREFIXES)),
            "Generator/frozen-head parameter layout, numeric domain or flags changed",
        )
    for name, info in buffer_metadata.items():
        value = buffers[name]
        require(
            torch.is_tensor(value)
            and value.device.type == "cpu"
            and bool(torch.isfinite(value).all())
            and list(value.shape) == info["shape"]
            and str(value.dtype) == info["dtype"]
            and tensor_digest(value) == info["tensor_sha256"],
            "Full buffer payload differs from the execution snapshot",
        )
        if name in persistent:
            require(
                tensor_digest(state[name]) == tensor_digest(value),
                "Persistent buffer differs between checkpoint views",
            )
    require(
        all(row["training"] is False for row in execution["modules"].values()),
        "Training/evaluation execution flags changed",
    )
    environment = binding["environment"]
    require(
        execution["torch_version"] == environment["torch"]
        and execution["torch_num_threads"] == environment["torch_threads"]
        and execution["torch_num_interop_threads"]
        == environment["torch_interop_threads"]
        and execution["torch_deterministic_algorithms"]
        == environment["deterministic_algorithms"],
        "Checkpoint execution settings differ from the qualified runtime",
    )
    optimizer = payload["optimizer"]
    require(
        type(optimizer) is dict
        and set(optimizer) == {"state", "param_groups"}
        and len(optimizer["param_groups"]) == 1,
        "Checkpoint does not contain one generator-only Adam group",
    )
    group = optimizer["param_groups"][0]
    generator_names = [
        name
        for name in state
        if name in metadata and not name.startswith(HEAD_PREFIXES)
    ]
    require(
        group.get("params") == list(range(len(generator_names)))
        and group.get("lr") == 0.001
        and tuple(group.get("betas", ())) == (0.9, 0.999)
        and group.get("eps") == 1e-8
        and group.get("weight_decay") == 0.0
        and all(
            group.get(key, False) is False
            for key in (
                "amsgrad",
                "maximize",
                "capturable",
                "differentiable",
                "decoupled_weight_decay",
            )
        )
        and group.get("foreach") is None
        and group.get("fused") is None,
        "Adam membership/order, hyperparameters or update semantics changed",
    )
    require(
        all(
            type(key) is int and 0 <= key < len(generator_names)
            for key in optimizer["state"]
        ),
        "Adam contains an unknown parameter or a frozen-head state",
    )
    for parameter_id, adam in optimizer["state"].items():
        require(
            type(adam) is dict and set(adam) == {"step", "exp_avg", "exp_avg_sq"},
            "Incomplete Adam parameter state",
        )
        step = adam["step"]
        require(
            torch.is_tensor(step)
            and step.numel() == 1
            and bool(torch.isfinite(step).all())
            and float(step) == int(float(step))
            and 0 <= float(step) <= payload["completed_updates"],
            "Adam step counter is outside the complete update prefix",
        )
        parameter = state[generator_names[parameter_id]]
        for name in ("exp_avg", "exp_avg_sq"):
            value = adam[name]
            require(
                torch.is_tensor(value)
                and value.device.type == "cpu"
                and value.dtype == parameter.dtype
                and tuple(value.shape) == tuple(parameter.shape)
                and bool(torch.isfinite(value).all()),
                "Adam moment tensor has the wrong parameter layout or numeric domain",
            )
        require(
            bool((adam["exp_avg_sq"] >= 0).all()),
            "Adam second moment contains a negative value",
        )
    components = {key: tensor_digest(payload[key]) for key in SCIENTIFIC_COMPONENTS}
    scientific = tensor_digest({key: payload[key] for key in SCIENTIFIC_COMPONENTS})
    require(
        components == item["scientific_component_sha256"]
        and scientific == item["scientific_payload_sha256"],
        "Model/buffers/execution/Adam/history scientific payload identity mismatch",
    )
    return {
        "checkpoint_path": str(path.resolve()),
        "receipt_path": str(receipt_path.resolve()),
        "checkpoint_receipt": receipt,
        "scientific_payload_sha256": scientific,
        "scientific_component_sha256": components,
        "history": payload["history"],
        "model_state_sha256": execution["parameter_state_sha256"],
        "model_execution_sha256": receipt["model_execution_sha256"],
        "optimizer_sha256": components["optimizer"],
        "history_sha256": components["history"],
        "frozen_heads_sha256": tensor_digest(
            {
                name: value
                for name, value in state.items()
                if name.startswith(HEAD_PREFIXES)
            }
        ),
        "completed_updates": receipt["completed_updates"],
        "registered_checkpoint": item["registered_checkpoint"],
    }


def verify_update(directory, summary, binding, history, update):
    path = relative_file(directory, summary["directory"] + "/UPDATE.json")
    receipt = read_pinned(path, summary["result_sha256"])
    horizon = 3 if binding["condition"] == "H3-U24" else 1
    require(
        receipt.get("schema") == "hepta.temporal-complete-generator-update.v2"
        and receipt.get("bindings") == binding
        and receipt.get("condition") == binding["condition"]
        and receipt.get("replicate") == binding["replicate"]
        and receipt.get("update") == update
        and receipt.get("completed_masks") == 15
        and receipt.get("actual_latent_particle_paths") == 60
        and receipt.get("actual_core_transitions") == 60 * horizon,
        "Complete update identity or actual work population changed",
    )
    require(
        receipt.get("None_gradients_written_as_zero") is False
        and receipt.get("Adam_skips_actual_unused_parameters") is True
        and receipt.get("history_commit_after_complete_batch_and_step") is True
        and receipt.get("actor_and_critics_unchanged") is True,
        "An update violates the registered gradient, commit or frozen-head rules",
    )
    expected_cases = training_cases(update, binding["condition"], binding["replicate"])
    records = []
    for position, case in enumerate(expected_cases):
        actual = json.loads(
            relative_file(path.parent, f"CASE-{position:02d}.json").read_bytes()
        )
        require(
            identity(actual.get("case")) == identity(case)
            and actual.get("case_id") == identity(case)
            and actual.get("full_backward_completed") is True
            and actual.get("actual_latent_particle_paths") == 4
            and actual.get("actual_core_transitions") == 4 * horizon,
            "A mask, owned stream, latent path, actual core step or backward is missing",
        )
        require(
            type(actual.get("objective")) in (int, float)
            and math.isfinite(actual["objective"]),
            "A complete canonical task score is missing or nonfinite",
        )
        require(
            actual.get("baseline_history_mean")
            == validate_history(history, update)[case["subset"]],
            "Current objective used a different completed-past history",
        )
        records.append(actual)
    expected_history = completed_history(history, update, records)
    require(
        receipt["history_after"] == expected_history,
        "History does not commit all fifteen canonical mask scores",
    )
    mean = math.fsum(row["objective"] for row in records) / 15
    require(
        receipt["mean_objective"] == summary["mean_objective"] == mean
        and summary["update"] == update
        and summary["actual_tasks"] == 15
        and summary["actual_latent_paths"] == 60
        and summary["actual_core_transitions"] == 60 * horizon
        and summary["model_after_sha256"] == receipt["model_after_sha256"]
        and summary["optimizer_after_sha256"] == receipt["optimizer_after_sha256"]
        and summary["history_payload_sha256"] == tensor_digest(expected_history),
        "Chunk update summary differs from complete actual records",
    )
    return receipt, expected_history


def build_registry(
    collection_path,
    collection_sha,
    output,
    *,
    source_manifest_sha256,
    protocol_pins,
    qualification_path,
    qualification_sha256,
):
    require(
        valid_sha(source_manifest_sha256)
        and valid_sha(qualification_sha256)
        and set(protocol_pins) == {"protocol_sha256", "protocol_file_sha256"}
        and all(valid_sha(pin) for pin in protocol_pins.values())
        and protocol_pins["protocol_sha256"] == identity(protocol()),
        "Invalid frozen study identities",
    )
    qualification = read_pinned(qualification_path, qualification_sha256)
    common = {"source_manifest_sha256": source_manifest_sha256, **protocol_pins}
    require(
        qualification.get("schema") == SCHEMA + ".qualification"
        and qualification.get("status") == "qualified"
        and qualification.get("qualification_shards_complete") == 6
        and qualification.get("all_science_checks_passed") is True
        and all(qualification.get(k) == v for k, v in common.items()),
        "All six same-source/runtime qualification shards must precede formal training",
    )
    environment = qualification["environment"]
    require_kernel_qualification_summary(
        qualification, source_manifest_sha256, environment
    )
    require(
        qualification.get("runtime_payload_sha256") == identity(environment),
        "Qualified environment identity changed",
    )
    collection = read_pinned(collection_path, collection_sha)
    require(
        collection.get("schema") == SCHEMA + ".training-collection"
        and collection.get("qualification_sha256") == qualification_sha256
        and all(collection.get(k) == v for k, v in common.items()),
        "Training collection belongs to a different study",
    )
    runs = all_runs()
    require(
        type(collection.get("runs")) is list and len(collection["runs"]) == len(runs),
        "The full twenty-four-run population is required",
    )
    verified_runs, seen_chunks, seen_directories = {}, set(), set()
    totals = {
        "optimizer_updates": 0,
        "conditional_tasks": 0,
        "latent_particle_paths": 0,
        "core_transitions": 0,
        "verified_inventory_files": 0,
        "verified_inventory_bytes": 0,
    }
    checkpoint_count = 0
    for run_index, (assigned, run) in enumerate(
        zip(collection["runs"], runs, strict=True)
    ):
        require(
            assigned.get("run_id") == run["run_id"]
            and type(assigned.get("chunks")) is list
            and assigned["chunks"],
            "Run identity/order or its complete checkpoint chain is missing",
        )
        binding = expected_binding(
            run,
            source_manifest_sha256,
            protocol_pins,
            qualification_sha256,
            environment,
        )
        cursor, previous, previous_ref = 0, None, None
        history, checkpoints, chain, update_audit = initial_history(), {}, [], []
        initial_heads = None
        for ref in assigned["chunks"]:
            directory = Path(ref["directory"])
            require(
                directory.is_absolute()
                and directory.is_dir()
                and not directory.is_symlink(),
                "Chunk artifact directory must be an actual absolute directory",
            )
            directory_key = str(directory.resolve())
            pin = ref["chunk_sha256"]
            require(
                valid_sha(pin)
                and pin not in seen_chunks
                and directory_key not in seen_directories,
                "A scientific chunk or directory cannot be counted twice",
            )
            seen_chunks.add(pin)
            seen_directories.add(directory_key)
            chunk, inventory = verify_inventory(directory, "CHUNK.json", pin)
            require(
                chunk.get("schema") == SCHEMA + ".training-chunk"
                and chunk.get("status") == "complete"
                and chunk.get("bindings") == binding
                and chunk.get("run_index") == run_index
                and chunk.get("run_id") == run["run_id"]
                and chunk.get("ancestor") == run["ancestor"]
                and chunk.get("condition") == run["condition"]
                and chunk.get("replicate") == run["replicate"]
                and chunk.get("qualification_sha256") == qualification_sha256
                and chunk.get("new_TEST_consumed") is False
                and chunk.get("failed_or_partial_prefix_admitted") is False,
                "Incomplete, changed or wrong-source training chunk",
            )
            start, stop = chunk["start_update"], chunk["stop_update"]
            updates = validate_chunk(run["condition"], start, stop)
            require(
                start == cursor,
                "Training chunks skip, repeat or reorder completed updates",
            )
            plan = read_pinned(
                relative_file(directory, "PLAN.json"), chunk["plan_sha256"]
            )
            expected_cases = [
                case
                for u in updates
                for case in training_cases(u, run["condition"], run["replicate"])
            ]
            require(
                plan.get("schema") == SCHEMA + ".training-chunk.plan"
                and plan.get("bindings") == binding
                and plan.get("run_index") == run_index
                and plan.get("run") == run
                and plan.get("start_update") == start
                and plan.get("stop_update") == stop
                and plan.get("full_run_case_sha256")
                == protocol()["training_case_pins"][run["run_id"]]
                and identity(plan.get("cases")) == identity(expected_cases)
                and plan.get("checkpoint_updates")
                == list(checkpoint_updates(run["condition"]))
                and plan.get("new_TEST_consumed") is False,
                "The executed chunk plan differs from the predeclared complete run",
            )
            if previous is None:
                require(
                    start == 0
                    and chunk["predecessor"] is None
                    and plan.get("predecessor_receipt_sha256") is None
                    and chunk.get("import_receipt_path") == "IMPORT.json",
                    "Initial state was replaced by a continuation",
                )
                imported = json.loads(
                    relative_file(directory, "IMPORT.json").read_bytes()
                )
                require(
                    imported.get("entry", {}).get("label") == run["ancestor"]
                    and imported.get("entry", {}).get("file_sha256")
                    == dict(ANCESTORS)[run["ancestor"]]
                    and imported.get("head_initialization_seed") == 0
                    and imported.get("all_generator_fields_imported") is True,
                    "The original pinned generator/head initialization changed",
                )
            else:
                expected_predecessor = {
                    "receipt_sha256": previous_ref["chunk_sha256"],
                    "run_id": run["run_id"],
                    "start_update": previous["start_update"],
                    "stop_update": previous["stop_update"],
                    "final_checkpoint_file_sha256": previous["final_checkpoint"][
                        "receipt"
                    ]["file_sha256"],
                    "final_checkpoint_payload_sha256": previous["final_checkpoint"][
                        "receipt"
                    ]["payload_sha256"],
                }
                require(
                    chunk["predecessor"] == expected_predecessor
                    and plan.get("predecessor_receipt_sha256")
                    == previous_ref["chunk_sha256"]
                    and chunk.get("import_receipt_path") is None,
                    "Continuation provenance changed",
                )
                require(
                    read_pinned(
                        relative_file(directory, "PREDECESSOR.json"),
                        previous_ref["chunk_sha256"],
                    )
                    == previous,
                    "Retained predecessor bytes differ from the actual previous complete chunk",
                )
                resumed = json.loads(
                    relative_file(directory, "RESUME.json").read_bytes()
                )
                require(
                    resumed.get("predecessor") == expected_predecessor
                    and resumed.get("bindings") == binding
                    and resumed.get(
                        "complete_model_optimizer_history_buffers_execution_equal"
                    )
                    is True
                    and resumed.get("restored_scientific_payload_sha256")
                    == previous["final_checkpoint"]["scientific_payload_sha256"]
                    and resumed.get("checkpoint_source_bytes_sha256")
                    == expected_predecessor["final_checkpoint_file_sha256"],
                    "Actual checkpoint restoration does not close the scientific-state chain",
                )
            require(
                type(chunk.get("checkpoints")) is list
                and chunk["checkpoints"]
                and chunk["final_checkpoint"] == chunk["checkpoints"][-1],
                "Chunk final checkpoint is missing or inconsistent",
            )
            local_checkpoints = []
            for item in chunk["checkpoints"]:
                checked = read_checkpoint(directory, item, binding)
                at = checked["completed_updates"]
                require(
                    (start == 0 and at == 0) or start < at <= stop,
                    "Checkpoint is outside this completed chunk",
                )
                require(
                    at not in checkpoints
                    and (not local_checkpoints or at > local_checkpoints[-1]),
                    "Checkpoint updates are duplicated or out of order",
                )
                require(
                    type(checked["registered_checkpoint"]) is bool
                    and checked["registered_checkpoint"]
                    == (at in checkpoint_updates(run["condition"])),
                    "Registered checkpoint identity changed",
                )
                if initial_heads is None:
                    require(
                        at == 0 and checked["history"] == initial_history(),
                        "Run does not begin with its complete original state",
                    )
                    initial_heads = checked["frozen_heads_sha256"]
                require(
                    checked["frozen_heads_sha256"] == initial_heads,
                    "An actor or critic changed across a generator-only run",
                )
                checked.update(chunk_sha256=pin, chunk_directory=directory_key)
                checkpoints[at] = checked
                local_checkpoints.append(at)
                checkpoint_count += 1
            require(
                local_checkpoints[-1] == stop,
                "Chunk has no retained exact end-of-prefix checkpoint",
            )
            require(
                type(chunk.get("updates")) is list
                and len(chunk["updates"]) == len(updates),
                "Completed update summaries are incomplete",
            )
            for summary, update in zip(chunk["updates"], updates, strict=True):
                receipt, history = verify_update(
                    directory, summary, binding, history, update
                )
                at = update + 1
                if at in checkpoints:
                    cp = checkpoints[at]
                    require(
                        cp["history"] == history
                        and cp["model_execution_sha256"]
                        == receipt["model_after_sha256"]
                        and cp["optimizer_sha256"] == receipt["optimizer_after_sha256"],
                        "Retained checkpoint differs from the completed update's scientific state",
                    )
                update_audit.append(
                    {
                        "update": update,
                        "result_sha256": summary["result_sha256"],
                        "mean_objective": summary["mean_objective"],
                        "history_sha256": tensor_digest(history),
                    }
                )
            final = checkpoints[stop]
            require(
                chunk["history"] == history
                and chunk["final_history_sha256"] == tensor_digest(history)
                and chunk["final_execution_sha256"] == final["model_execution_sha256"]
                and chunk["final_optimizer_sha256"] == final["optimizer_sha256"]
                and chunk["actual_optimizer_updates"] == len(updates)
                and chunk["data_task_evaluations"] == 15 * len(updates)
                and chunk["actual_latent_particle_paths"] == 60 * len(updates)
                and chunk["actual_core_transitions"]
                == 60 * run["horizon"] * len(updates),
                "Final chunk state or actual work count differs from its complete records",
            )
            totals["optimizer_updates"] += len(updates)
            totals["conditional_tasks"] += 15 * len(updates)
            totals["latent_particle_paths"] += 60 * len(updates)
            totals["core_transitions"] += 60 * run["horizon"] * len(updates)
            totals["verified_inventory_files"] += len(inventory["files"])
            totals["verified_inventory_bytes"] += sum(
                item["bytes"] for item in inventory["files"].values()
            )
            chain.append(
                {
                    "directory": directory_key,
                    "chunk_sha256": pin,
                    "start_update": start,
                    "stop_update": stop,
                    "final_checkpoint_payload_sha256": final["checkpoint_receipt"][
                        "payload_sha256"
                    ],
                    "scientific_payload_sha256": final["scientific_payload_sha256"],
                    "cpu_seconds": chunk["cpu_seconds"],
                    "wall_seconds": chunk["wall_seconds_before_receipt"],
                }
            )
            cursor, previous, previous_ref = stop, chunk, ref
        require(
            cursor == run["updates"]
            and set(checkpoint_updates(run["condition"])) <= set(checkpoints),
            "A run is unfinished or a registered checkpoint was not retained",
        )
        verified_runs[run["run_id"]] = {
            "run": run,
            "bindings": binding,
            "checkpoints": checkpoints,
            "chain": chain,
            "training_chain_sha256": identity(chain),
            "update_audit": update_audit,
        }
    expected_counts = {
        "optimizer_updates": 960,
        "conditional_tasks": 14400,
        "latent_particle_paths": 57600,
        "core_transitions": 80640,
    }
    require(
        all(totals[key] == value for key, value in expected_counts.items()),
        "Complete scientific training population changed",
    )
    initialization_checks, paired_prefix_checks = [], []
    for ancestor, _ in ANCESTORS:
        cohort = [
            row for row in verified_runs.values() if row["run"]["ancestor"] == ancestor
        ]
        require(
            len(cohort) == 6,
            "An ancestor does not have all three conditions and two replicates",
        )
        initial = cohort[0]["checkpoints"][0]
        require(
            all(
                row["checkpoints"][0]["scientific_payload_sha256"]
                == initial["scientific_payload_sha256"]
                and row["checkpoints"][0]["scientific_component_sha256"]
                == initial["scientific_component_sha256"]
                for row in cohort
            ),
            "Matched initial model/buffers/Adam/history differ",
        )
        initialization_checks.append(
            {
                "ancestor": ancestor,
                "runs": 6,
                "initial_scientific_payload_sha256": initial[
                    "scientific_payload_sha256"
                ],
                "all_equal": True,
            }
        )
        for replicate in REPLICATES:
            left = verified_runs[run_id(ancestor, "H1-U24", replicate)]["checkpoints"][
                24
            ]
            right = verified_runs[run_id(ancestor, "H1-U72", replicate)]["checkpoints"][
                24
            ]
            require(
                left["scientific_payload_sha256"] == right["scientific_payload_sha256"]
                and left["scientific_component_sha256"]
                == right["scientific_component_sha256"],
                "H1-U24 and H1-U72 did not execute an identical first twenty-four-update scientific prefix",
            )
            paired_prefix_checks.append(
                {
                    "ancestor": ancestor,
                    "replicate": replicate,
                    "completed_updates": 24,
                    "scientific_payload_sha256": left["scientific_payload_sha256"],
                    "scientific_component_sha256": left["scientific_component_sha256"],
                    "all_five_scientific_components_equal": True,
                    "binding_metadata_or_serialized_file_bytes_required_equal": False,
                }
            )
    models = []
    for model in model_entries():
        owner = (
            run_id(model["ancestor"], "H1-U24", REPLICATES[0])
            if model["kind"] == "initial"
            else model["model_id"]
        )
        record = verified_runs[owner]
        cp = record["checkpoints"][model["completed_updates"]]
        models.append(
            {
                **model,
                **{
                    key: cp[key]
                    for key in (
                        "checkpoint_path",
                        "receipt_path",
                        "checkpoint_receipt",
                        "scientific_payload_sha256",
                        "scientific_component_sha256",
                        "model_state_sha256",
                        "model_execution_sha256",
                        "optimizer_sha256",
                        "history_sha256",
                        "chunk_sha256",
                    )
                },
                "checkpoint_owner_run_id": owner,
                "training_chain_sha256": record["training_chain_sha256"],
            }
        )
    result = {
        "schema": SCHEMA + ".registry",
        "status": "complete",
        "all_training_complete": True,
        **common,
        "qualification_sha256": qualification_sha256,
        "environment": environment,
        "runtime_payload_sha256": identity(environment),
        "training_collection_sha256": collection_sha,
        "training_collection_path": str(Path(collection_path).resolve()),
        "models": models,
        "model_count": len(models),
        "training_run_count": len(verified_runs),
        "complete_chunks": len(seen_chunks),
        "complete_checkpoints": checkpoint_count,
        "actual_training_population": totals,
        "initialization_checks": initialization_checks,
        "matched_H1_prefix_checks": paired_prefix_checks,
        "training_chains": [
            {
                "run_id": row["run"]["run_id"],
                "bindings": row["bindings"],
                "training_chain_sha256": row["training_chain_sha256"],
                "chunks": row["chain"],
                "updates": row["update_audit"],
                "retained_checkpoint_updates": sorted(row["checkpoints"]),
            }
            for row in verified_runs.values()
        ],
        "checkpoint_read_mode": "torch.load(weights_only=True) from independently hashed exact bytes",
        "all_inventory_members_and_checkpoint_scientific_components_verified": True,
        "failed_or_partial_training_prefixes_admitted": False,
        "neural_requests_optimizer_updates_or_model_instantiations_by_registry": 0,
        "TEST_consumed_or_endpoint_selected": False,
    }
    target = Path(output)
    require(
        target.parent.is_dir() and not target.exists(),
        "Registry output must be a new file in an existing directory",
    )
    write_json(target, result)
    return result
