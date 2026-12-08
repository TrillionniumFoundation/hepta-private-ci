"""Complete 36 original plus eight new endpoint registry, with strict restore."""

import json
import math
from pathlib import Path
import shutil

import torch

from .model import tensor_digest
from .predictable_baseline_v3 import HistoricalResidualBaseline
from .sampled_branch_worker_v3 import verify_source
from .sampled_model_v3 import SampledJointGeneratorV3
from .sampled_training_checkpoint_v3 import restore_checkpoint, save_torch, write_json
from .sampled_training_registry_v3 import (
    load_model as load_old_model,
    read_registry as read_old_registry,
)
from .sampled_training_update_v3 import frozen_digest, make_optimizer, parameter_groups
from .sampled_media_cv_training_plan_v5 import (
    ANCESTORS,
    ARM,
    BATCH_SIZE,
    CV_ANALYSIS_SHA256,
    INITIAL_MODEL_SHA256,
    ORIGINAL_REGISTRY_SHA256,
    REPLICATES,
    UPDATES,
    all_runs,
    identity,
    model_population,
    protocol,
    run_id,
    validate_update_population,
)
from .sampled_media_cv_training_worker_v5 import (
    SCHEMA as WORKER_SCHEMA,
    runtime_identity,
    sha,
)


SCHEMA = "hepta.sampled-media-cv-training-model-registry.v5"
PACKET_SCHEMA = "hepta.sampled-media-cv-training-evaluation-model.v5"
DESCRIPTOR_KEYS = ("model_id", "ancestor", "arm", "replicate", "kind")


def pinned_json(path, pin):
    if sha(path) != pin:
        raise ValueError("Pinned JSON file changed")
    return json.loads(Path(path).read_bytes())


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
    with torch.random.fork_rng(devices=[]):
        torch.manual_seed(0)
        model = SampledJointGeneratorV3(**{key: config[key] for key in keys})
    groups = parameter_groups(model)
    if model.config != config:
        raise ValueError("Constructor cannot reproduce the saved sampled profile")
    return model, groups


def _validate_new_run(directory, result, source_sha256, *, qualification):
    steps = 2 if qualification else UPDATES
    name = run_id(result["ancestor"], result["arm"], result["replicate"])
    binding = {
        "schema": WORKER_SCHEMA,
        "run_id": name,
        "source_sha256": source_sha256,
        "protocol_sha256": identity(protocol()),
        "original_registry_sha256": ORIGINAL_REGISTRY_SHA256,
        "prior_cv_analysis_sha256": CV_ANALYSIS_SHA256,
        "ancestor_file_sha256": dict(ANCESTORS)[result["ancestor"]],
        "qualification": qualification,
        "runtime": runtime_identity(),
    }
    if (
        result.get("status") != "complete"
        or result.get("binding") != binding
        or result.get("completed_updates") != steps
        or result.get("planned_updates") != steps
        or result.get("initial_model_sha256")
        != INITIAL_MODEL_SHA256[result["ancestor"]]
        or any(
            result.get(key) != steps * BATCH_SIZE
            for key in (
                "planned_requests",
                "attempted_requests",
                "returned_requests",
                "committed_update_requests",
            )
        )
        or result.get("failure_count") != 0
        or result.get("frozen_critics_unchanged") is not True
        or result.get("complete_formal_endpoint") is not (not qualification)
        or len(result.get("updates", [])) != steps
    ):
        raise ValueError("Incomplete new run cannot be exported as an endpoint")
    previous = result["initial_model_sha256"]
    history = HistoricalResidualBaseline(strength=1.0)
    for index, update in enumerate(result["updates"]):
        destination = directory / "updates" / f"update-{index:04d}"
        rows = json.loads((destination / "ROWS.json").read_bytes())
        population = validate_update_population(
            rows,
            result["ancestor"],
            ARM,
            result["replicate"],
            index,
            qualification=qualification,
        )
        saved = json.loads((destination / "UPDATE.json").read_bytes())
        values = update["committed_history_values"]
        statistics = update["statistics"]
        if (
            saved != update
            or update["update"] != index
            or update["completed_updates"] != index + 1
            or update["population"] != population
            or population["failures"] != 0
            or update["model_before_sha256"] != previous
            or statistics["critic_frozen_unchanged"] is not True
            or statistics["single_scalar_objective_gradient"] is not True
            or statistics["coefficient"] != 1.0
            or statistics["anchor_weight"] != 0.05
            or values != statistics["canonical_text_rb_risks"]
            or len(values) != BATCH_SIZE
            or not all(math.isfinite(value) for value in values)
            or statistics["actual_service_returns"]
            != [row["service_only_return"] for row in rows]
            or sha(destination / "RAW_CORE_GRADIENTS.pt")
            != update["raw_core_gradient_sha256"]
        ):
            raise ValueError("New update/case/gradient/history chain changed")
        snapshot = history.begin_update(index, BATCH_SIZE)
        if statistics["historical_baseline"] != snapshot.receipt():
            raise ValueError("New run baseline was not its completed own history")
        history.commit(snapshot, values)
        if update["history"] != history.state():
            raise ValueError("New run historical risk chain is inconsistent")
        previous = update["model_after_sha256"]
    receipt = result["final_checkpoint"]
    if (
        receipt["binding"] != binding
        or receipt["completed_updates"] != steps
        or receipt["exported"] is not True
        or receipt["path"] != f"CHECKPOINT-{steps:04d}.pt"
        or receipt["model_sha256"] != previous
        or result["final_model_sha256"] != previous
        or receipt["history"] != history.state()
        or result["history"] != history.state()
    ):
        raise ValueError(
            "New final checkpoint does not seal the complete update prefix"
        )
    path = directory / "checkpoints" / receipt["path"]
    if sha(path) != receipt["sha256"]:
        raise ValueError("New checkpoint bytes changed")
    payload = torch.load(path, map_location="cpu", weights_only=True)
    if (
        payload.get("schema") != "hepta.sampled-service-training-checkpoint.v3"
        or payload["binding"] != binding
        or payload["completed_updates"] != steps
        or payload["history"] != history.state()
        or tensor_digest(payload["model"]) != previous
        or tensor_digest(payload["optimizer"]) != receipt["optimizer_sha256"]
    ):
        raise ValueError("New model/Adam/history checkpoint payload differs")
    model, groups = _new_model(payload["config"])
    optimizer = make_optimizer(groups)
    restored_history = HistoricalResidualBaseline(strength=1.0)
    with torch.random.fork_rng(devices=[]):
        restored_updates = restore_checkpoint(
            path, receipt["sha256"], model, optimizer, restored_history, binding
        )
    if (
        restored_updates != steps
        or tensor_digest(model.state_dict()) != previous
        or restored_history.state() != history.state()
        or tensor_digest(optimizer.state_dict()) != receipt["optimizer_sha256"]
    ):
        raise ValueError("Strict full-state endpoint restore changed values")
    initial_path = directory / "checkpoints" / "CHECKPOINT-0000.pt"
    initial_receipt = json.loads(
        initial_path.with_name(initial_path.name + ".json").read_bytes()
    )
    if sha(initial_path) != initial_receipt["sha256"]:
        raise ValueError("Initial new-run checkpoint bytes changed")
    initial = torch.load(initial_path, map_location="cpu", weights_only=True)
    if (
        initial.get("schema") != "hepta.sampled-service-training-checkpoint.v3"
        or initial["binding"] != binding
        or initial["completed_updates"] != 0
        or initial["config"] != model.config
        or tensor_digest(initial["model"]) != INITIAL_MODEL_SHA256[result["ancestor"]]
    ):
        raise ValueError(
            "Initial checkpoint no longer binds the original sampled import"
        )
    initial_critic = tensor_digest(
        {
            name: value
            for name, value in initial["model"].items()
            if name.startswith(("critic.", "delivery_critic."))
        }
    )
    if frozen_digest(model) != initial_critic:
        raise ValueError("New endpoint critic changed from its pinned initial state")
    model.eval()
    return model, history.state(), receipt


def _runs_from_roots(descriptors, source_sha256, *, qualification):
    expected = [
        run_id(*row)
        for row in all_runs()
        if not qualification or row[2] == REPLICATES[0]
    ]
    observed, found, pins = [], {}, []
    qualification_pin = None
    for descriptor in descriptors:
        directory = Path(descriptor["root"]).resolve()
        report = pinned_json(directory / "RESULTS.json", descriptor["results_sha256"])
        plan = pinned_json(directory / "PLAN.json", descriptor["plan_sha256"])
        role = "QUALIFICATION" if qualification else "TRAIN"
        status = "qualified" if qualification else "complete_assigned_shard"
        if (
            report.get("schema") != WORKER_SCHEMA
            or report.get("role") != role
            or report.get("status") != status
            or report.get("source_sha256") != source_sha256
            or report.get("protocol_sha256") != identity(protocol())
            or report.get("runtime") != runtime_identity()
            or report.get("prior_cv_analysis_sha256") != CV_ANALYSIS_SHA256
            or plan.get("source", {}).get("manifest_sha256") != source_sha256
            or plan.get("runtime") != runtime_identity()
            or plan.get("protocol_sha256") != identity(protocol())
            or plan.get("role") != role
            or plan.get("assigned_run_ids") != report.get("assigned_run_ids")
        ):
            raise ValueError(
                "New training shard source/runtime/role/acceptance differs"
            )
        if not qualification:
            if qualification_pin is None:
                qualification_pin = plan["qualification_sha256"]
            if (
                not qualification_pin
                or plan["qualification_sha256"] != qualification_pin
            ):
                raise ValueError(
                    "New training shards did not use one complete qualification"
                )
        names = [
            run_id(row["ancestor"], row["arm"], row["replicate"])
            for row in report["runs"]
        ]
        if names != report["assigned_run_ids"] or report["completed_runs"] != len(
            names
        ):
            raise ValueError("New assigned run population changed")
        for name, summary in zip(names, report["runs"], strict=True):
            if name in found:
                raise ValueError("Duplicate new training endpoint")
            result_path = directory / name / "RESULTS.json"
            result = json.loads(result_path.read_bytes())
            if any(result.get(key) != value for key, value in summary.items()):
                raise ValueError("Full new run differs from its sealed shard summary")
            found[name] = {
                "directory": directory / name,
                "result": result,
                "result_sha256": sha(result_path),
                "shard_results_sha256": descriptor["results_sha256"],
            }
            observed.append(name)
        pins.append(
            {
                "plan_sha256": descriptor["plan_sha256"],
                "results_sha256": descriptor["results_sha256"],
            }
        )
    if observed != expected:
        raise ValueError(
            "Complete original new-run order is required, no selected subset"
        )
    return found, pins, qualification_pin


def build_registry(
    old_registry_path,
    source_manifest,
    source_sha256,
    output,
    *,
    collection_path=None,
    collection_sha256=None,
    qualification_root=None,
):
    torch.set_num_threads(1)
    verify_source(source_manifest, source_sha256)
    old_registry = read_old_registry(old_registry_path, ORIGINAL_REGISTRY_SHA256)
    qualification = qualification_root is not None
    if qualification:
        if collection_path is not None or collection_sha256 is not None:
            raise ValueError("Qualification cannot consume formal collection")
        qroot = Path(qualification_root)
        descriptors = [
            {
                "root": str(qroot),
                "results_sha256": sha(qroot / "RESULTS.json"),
                "plan_sha256": sha(qroot / "PLAN.json"),
            }
        ]
        collection = None
    else:
        if collection_path is None or collection_sha256 is None:
            raise ValueError(
                "Formal registry requires every one of eight complete new runs"
            )
        collection = pinned_json(collection_path, collection_sha256)
        if (
            collection.get("schema")
            != "hepta.sampled-media-cv-training-shard-collection.v5"
            or collection.get("source_sha256") != source_sha256
            or collection.get("protocol_sha256") != identity(protocol())
        ):
            raise ValueError("New training collection differs")
        descriptors = collection["shards"]
    runs, shard_pins, qualification_pin = _runs_from_roots(
        descriptors, source_sha256, qualification=qualification
    )
    if (
        collection is not None
        and collection["qualification_sha256"] != qualification_pin
    ):
        raise ValueError("Collection and new runs name different qualifications")
    output = Path(output)
    output.mkdir(parents=True, exist_ok=False)
    entries = []
    old_map = {entry["model_id"]: entry for entry in old_registry["models"]}
    original_critics = {}
    for descriptor in model_population(qualification=qualification):
        name = descriptor["model_id"]
        if descriptor["kind"] in {"initial", "trained"}:
            entry = old_map[name]
            model, _ = load_old_model(old_registry_path, entry)
            if descriptor["kind"] == "initial":
                original_critics[descriptor["ancestor"]] = frozen_digest(model)
            shutil.copyfile(
                Path(old_registry_path).parent / entry["packet"],
                output / entry["packet"],
            )
            if sha(output / entry["packet"]) != entry["packet_sha256"]:
                raise ValueError("Copying an old endpoint changed bytes")
            entries.append(entry)
            continue
        run = runs[name]
        model, history, receipt = _validate_new_run(
            run["directory"], run["result"], source_sha256, qualification=qualification
        )
        ancestor = descriptor["ancestor"]
        if not qualification and ancestor not in original_critics:
            initial = old_map[ancestor + "--initial"]
            original_model, _ = load_old_model(old_registry_path, initial)
            original_critics[ancestor] = frozen_digest(original_model)
        if not qualification and frozen_digest(model) != original_critics[ancestor]:
            raise ValueError("New endpoint critic differs from original frozen critic")
        provenance = {
            "training_checkpoint_sha256": receipt["sha256"],
            "training_result_sha256": run["result_sha256"],
            "shard_results_sha256": run["shard_results_sha256"],
            "training_binding": receipt["binding"],
            "initial_sampled_model_sha256": INITIAL_MODEL_SHA256[ancestor],
            "original_registry_sha256": ORIGINAL_REGISTRY_SHA256,
        }
        payload = {
            "schema": PACKET_SCHEMA,
            "descriptor": descriptor,
            "config": model.config,
            "model": model.state_dict(),
            "model_sha256": tensor_digest(model.state_dict()),
            "history": history,
            "provenance": provenance,
            "source_sha256": source_sha256,
            "protocol_sha256": identity(protocol()),
            "qualification": qualification,
        }
        packet = name + ".pt"
        pin = save_torch(output / packet, payload)
        entries.append(
            {
                **descriptor,
                "packet": packet,
                "packet_sha256": pin,
                "model_sha256": payload["model_sha256"],
                "history": history,
                "provenance": provenance,
            }
        )
    registry = {
        "schema": SCHEMA,
        "qualification": qualification,
        "source_sha256": source_sha256,
        "protocol_sha256": identity(protocol()),
        "runtime": runtime_identity(),
        "original_registry_sha256": ORIGINAL_REGISTRY_SHA256,
        "prior_cv_analysis_sha256": CV_ANALYSIS_SHA256,
        "training_collection_sha256": collection_sha256,
        "training_shards": shard_pins,
        "qualification_sha256": qualification_pin,
        "models": entries,
        "old_packet_bytes_preserved": True,
        "selected_endpoint": False,
    }
    write_json(output / "MODEL_REGISTRY.json", registry)
    return registry


def read_registry(
    path, pin, source_sha256, *, qualification=False, require_execution_runtime=True
):
    registry = pinned_json(path, pin)
    expected = model_population(qualification=qualification)
    if (
        registry.get("schema") != SCHEMA
        or registry.get("qualification") is not qualification
        or registry.get("source_sha256") != source_sha256
        or registry.get("protocol_sha256") != identity(protocol())
        or registry.get("original_registry_sha256") != ORIGINAL_REGISTRY_SHA256
        or registry.get("prior_cv_analysis_sha256") != CV_ANALYSIS_SHA256
        or (require_execution_runtime and registry.get("runtime") != runtime_identity())
        or [{key: row[key] for key in DESCRIPTOR_KEYS} for row in registry["models"]]
        != expected
    ):
        raise ValueError("New registry's complete population/source/runtime differs")
    return registry


def load_model(registry_path, entry, source_sha256, *, qualification=False):
    if entry["kind"] in {"initial", "trained"}:
        if qualification:
            raise ValueError("Qualification uses its four actual updated CV endpoints")
        return load_old_model(registry_path, entry)
    path = Path(registry_path).parent / entry["packet"]
    if (
        Path(entry["packet"]).name != entry["packet"]
        or sha(path) != entry["packet_sha256"]
    ):
        raise ValueError("New packet bytes or path changed")
    payload = torch.load(path, weights_only=True, map_location="cpu")
    if (
        payload.get("schema") != PACKET_SCHEMA
        or payload["source_sha256"] != source_sha256
        or payload["protocol_sha256"] != identity(protocol())
        or payload["qualification"] is not qualification
        or payload["descriptor"] != {key: entry[key] for key in DESCRIPTOR_KEYS}
        or payload["history"] != entry["history"]
        or payload["provenance"] != entry["provenance"]
        or payload["model_sha256"] != entry["model_sha256"]
        or tensor_digest(payload["model"]) != entry["model_sha256"]
    ):
        raise ValueError("New packet lost complete endpoint/source/history identity")
    model, _ = _new_model(payload["config"])
    model.load_state_dict(payload["model"], strict=True)
    model.eval()
    if tensor_digest(model.state_dict()) != entry["model_sha256"]:
        raise ValueError("New evaluation model restore changed tensors")
    return model, payload["history"]
