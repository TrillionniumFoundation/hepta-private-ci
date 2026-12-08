"""Bind every evaluation model to its actual complete training endpoint.

Export small model-only packets; retain source checkpoint and result identities.
These exports do not replace the full optimizer/history training archives.
"""

import argparse
import hashlib
import json
from pathlib import Path

import torch

from .model import tensor_digest
from .sampled_branch_worker_v3 import load_sampled_ancestor, verify_source
from .sampled_model_v3 import SampledJointGeneratorV3
from .sampled_training_checkpoint_v3 import save_torch, write_json
from .sampled_training_evaluation_plan_v3 import (
    TRAINING_SOURCE_SHA256,
    model_population,
)
from .sampled_training_plan_v3 import (
    ANCESTORS,
    ANCESTOR_MANIFEST_SHA256,
    BATCH_SIZE,
    UPDATES,
    all_runs,
    identity,
    protocol,
    run_id,
)
from .sampled_training_update_v3 import parameter_groups
from .sampled_training_worker_v3 import runtime_identity
from .predictable_baseline_v3 import HistoricalResidualBaseline


SCHEMA = "hepta.sampled-service-training-model-registry.v3"


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def pinned_json(path, pin):
    if sha(path) != pin:
        raise ValueError("Declared JSON input differs from its byte identity")
    return json.loads(Path(path).read_text())


def _ancestor_entries(checkpoint_manifest):
    path = Path(checkpoint_manifest).resolve()
    manifest = pinned_json(path, ANCESTOR_MANIFEST_SHA256)
    entries = {entry["label"]: entry for entry in manifest["checkpoints"]}
    if {name: entry["file_sha256"] for name, entry in entries.items()} != dict(
        ANCESTORS
    ):
        raise ValueError("Original ancestor population differs")
    return path.parent, entries


def _complete_training_runs(collection_path, collection_sha256):
    collection = pinned_json(collection_path, collection_sha256)
    if collection.get("schema") != "hepta.sampled-service-training-shard-collection.v3":
        raise ValueError("Unknown training shard collection")
    found, shard_pins = {}, []
    expected_order = [run_id(*row) for row in all_runs()]
    observed_order = []
    for descriptor in collection["shards"]:
        directory = Path(descriptor["root"]).resolve()
        report = pinned_json(directory / "RESULTS.json", descriptor["results_sha256"])
        plan = pinned_json(directory / "PLAN.json", descriptor["plan_sha256"])
        if (
            report.get("role") != "TRAIN"
            or report.get("status") != "complete_assigned_shard"
            or report.get("source_sha256") != TRAINING_SOURCE_SHA256
            or report.get("protocol_sha256") != identity(protocol())
            or report.get("runtime") != runtime_identity()
            or plan.get("role") != "TRAIN"
            or plan.get("source", {}).get("manifest_sha256") != TRAINING_SOURCE_SHA256
            or plan.get("protocol_sha256") != identity(protocol())
            or plan.get("assigned_run_ids") != report.get("assigned_run_ids")
            or plan.get("qualification_sha256") != collection["qualification_sha256"]
        ):
            raise ValueError(
                "A training shard lacks its complete same-source/runtime qualification binding"
            )
        named = [
            run_id(row["ancestor"], row["arm"], row["replicate"])
            for row in report["runs"]
        ]
        if named != report["assigned_run_ids"] or report["completed_runs"] != len(
            named
        ):
            raise ValueError("Training shard run order or completeness differs")
        for summary, name in zip(report["runs"], named, strict=True):
            if name in found:
                raise ValueError("A training run was repeated or replaced")
            result_path = directory / name / "RESULTS.json"
            result = json.loads(result_path.read_text())
            if any(result.get(key) != value for key, value in summary.items()):
                raise ValueError(
                    "Full per-run result differs from the sealed shard summary"
                )
            if (
                result.get("status") != "complete"
                or result.get("complete_formal_endpoint") is not True
                or result.get("completed_updates") != UPDATES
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
                or result.get("frozen_critics_unchanged") is not True
                or len(result.get("updates", [])) != UPDATES
            ):
                raise ValueError(
                    "An incomplete or failed run cannot become a formal evaluation endpoint"
                )
            previous = result["initial_model_sha256"]
            for index, update in enumerate(result["updates"]):
                population = update["population"]
                if (
                    update["update"] != index
                    or update["completed_updates"] != index + 1
                    or update["model_before_sha256"] != previous
                    or population
                    != {
                        "expected": 5,
                        "observed": 5,
                        "failures": 0,
                        "success_filter_used": False,
                    }
                    or update["statistics"]["critic_frozen_unchanged"] is not True
                ):
                    raise ValueError(
                        "Training update chain is incomplete or inconsistent"
                    )
                previous = update["model_after_sha256"]
            receipt = result["final_checkpoint"]
            expected_binding = {
                "schema": "hepta.sampled-service-training-worker.v3",
                "run_id": name,
                "source_sha256": TRAINING_SOURCE_SHA256,
                "protocol_sha256": identity(protocol()),
                "ancestor_file_sha256": dict(ANCESTORS)[result["ancestor"]],
                "qualification": False,
                "runtime": runtime_identity(),
            }
            if (
                result["binding"] != expected_binding
                or receipt["binding"] != expected_binding
                or receipt["completed_updates"] != UPDATES
                or receipt["exported"] is not True
                or receipt["path"] != "CHECKPOINT-0032.pt"
                or previous != result["final_model_sha256"]
                or receipt["model_sha256"] != previous
                or result["history"] != receipt["history"]
            ):
                raise ValueError(
                    "Final training checkpoint identity differs from the complete update chain"
                )
            checkpoint = directory / name / "checkpoints" / receipt["path"]
            if sha(checkpoint) != receipt["sha256"]:
                raise ValueError("Final training checkpoint bytes differ")
            found[name] = {
                "checkpoint": checkpoint,
                "result": result,
                "result_sha256": sha(result_path),
                "shard_results_sha256": descriptor["results_sha256"],
            }
            observed_order.append(name)
        shard_pins.append(
            {
                "results_sha256": descriptor["results_sha256"],
                "plan_sha256": descriptor["plan_sha256"],
            }
        )
    if observed_order != expected_order:
        raise ValueError(
            "The complete 32-run preregistered order is required, without replacement"
        )
    return found, shard_pins, collection


def build_registry(
    checkpoint_manifest,
    output,
    *,
    collection_path=None,
    collection_sha256=None,
    qualification=False,
):
    torch.set_num_threads(1)
    root, ancestors = _ancestor_entries(checkpoint_manifest)
    if qualification:
        if collection_path is not None or collection_sha256 is not None:
            raise ValueError("Qualification imports only the original four models")
        runs, shard_pins, collection = {}, [], None
    else:
        if collection_path is None or collection_sha256 is None:
            raise ValueError(
                "Formal model registry requires every complete training run"
            )
        runs, shard_pins, collection = _complete_training_runs(
            collection_path, collection_sha256
        )
    output = Path(output)
    output.mkdir(parents=True, exist_ok=False)
    models = model_population()[:4] if qualification else model_population()
    initial = {}
    entries = []
    for descriptor in models:
        model, imported = load_sampled_ancestor(root, ancestors[descriptor["ancestor"]])
        parameter_groups(model)
        initial_digest = tensor_digest(model.state_dict())
        initial[descriptor["ancestor"]] = initial_digest
        provenance = {
            "ancestor_file_sha256": ancestors[descriptor["ancestor"]]["file_sha256"],
            "initial_sampled_model_sha256": initial_digest,
            "import": imported,
        }
        history = HistoricalResidualBaseline(strength=1.0).state()
        if descriptor["kind"] == "trained":
            run = runs[descriptor["model_id"]]
            payload = torch.load(
                run["checkpoint"], weights_only=True, map_location="cpu"
            )
            result = run["result"]
            if (
                payload["schema"] != "hepta.sampled-service-training-checkpoint.v3"
                or payload["binding"] != result["binding"]
                or payload["config"] != model.config
                or payload["completed_updates"] != UPDATES
                or payload["history"] != result["history"]
                or payload["requires_grad"]
                != {n: p.requires_grad for n, p in model.named_parameters()}
                or tensor_digest(payload["model"]) != result["final_model_sha256"]
                or tensor_digest(payload["optimizer"])
                != result["final_checkpoint"]["optimizer_sha256"]
                or result["initial_model_sha256"] != initial_digest
            ):
                raise ValueError(
                    "Trained packet differs from its authenticated complete run"
                )
            model.load_state_dict(payload["model"], strict=True)
            history = payload["history"]
            provenance.update(
                training_checkpoint_sha256=result["final_checkpoint"]["sha256"],
                training_result_sha256=run["result_sha256"],
                shard_results_sha256=run["shard_results_sha256"],
                training_binding=result["binding"],
            )
        if any(
            not bool(torch.isfinite(value).all())
            for value in model.state_dict().values()
        ):
            raise ValueError("An evaluation endpoint contains nonfinite values")
        packet = {
            "schema": "hepta.sampled-service-evaluation-model.v3",
            "descriptor": descriptor,
            "config": model.config,
            "model": model.state_dict(),
            "history": history,
            "model_sha256": tensor_digest(model.state_dict()),
            "provenance": provenance,
            "training_source_sha256": TRAINING_SOURCE_SHA256,
        }
        name = descriptor["model_id"] + ".pt"
        pin = save_torch(output / name, packet)
        entries.append(
            {
                **descriptor,
                "packet": name,
                "packet_sha256": pin,
                "model_sha256": packet["model_sha256"],
                "history": history,
                "provenance": provenance,
            }
        )
    registry = {
        "schema": SCHEMA,
        "qualification": qualification,
        "training_source_sha256": TRAINING_SOURCE_SHA256,
        "protocol_sha256": identity(protocol()),
        "runtime": runtime_identity(),
        "models": entries,
        "training_collection_sha256": collection_sha256,
        "training_shards": shard_pins,
        "qualification_sha256": None
        if collection is None
        else collection["qualification_sha256"],
        "selected_endpoint": False,
        "optimizer_training_archives_retained_separately": True,
    }
    write_json(output / "MODEL_REGISTRY.json", registry)
    return registry


def read_registry(path, pin, *, qualification=False, require_execution_runtime=True):
    path = Path(path).resolve()
    registry = pinned_json(path, pin)
    expected = model_population()[:4] if qualification else model_population()
    descriptors = [{key: row[key] for key in expected[0]} for row in registry["models"]]
    if (
        registry.get("schema") != SCHEMA
        or registry.get("qualification") is not qualification
        or registry.get("training_source_sha256") != TRAINING_SOURCE_SHA256
        or registry.get("protocol_sha256") != identity(protocol())
        or (require_execution_runtime and registry.get("runtime") != runtime_identity())
        or descriptors != expected
    ):
        raise ValueError("Evaluation model population, source, role or runtime differs")
    return registry


def load_model(registry_path, entry):
    root = Path(registry_path).resolve().parent
    path = root / entry["packet"]
    if (
        Path(entry["packet"]).name != entry["packet"]
        or sha(path) != entry["packet_sha256"]
    ):
        raise ValueError("Evaluation model packet bytes or path differ")
    payload = torch.load(path, weights_only=True, map_location="cpu")
    descriptor = {
        key: entry[key] for key in ("model_id", "ancestor", "arm", "replicate", "kind")
    }
    if (
        payload.get("schema") != "hepta.sampled-service-evaluation-model.v3"
        or payload["descriptor"] != descriptor
        or payload["training_source_sha256"] != TRAINING_SOURCE_SHA256
        or payload["model_sha256"] != entry["model_sha256"]
        or payload["history"] != entry["history"]
        or payload["provenance"] != entry["provenance"]
        or tensor_digest(payload["model"]) != entry["model_sha256"]
    ):
        raise ValueError("Evaluation packet lost its model/run/history binding")
    config = payload["config"]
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
    parameter_groups(model)
    if model.config != config:
        raise ValueError(
            "Evaluation constructor cannot restore the declared sampled profile"
        )
    model.load_state_dict(payload["model"], strict=True)
    model.eval()
    if tensor_digest(model.state_dict()) != entry["model_sha256"]:
        raise ValueError("Evaluation model restoration changed tensors")
    return model, payload["history"]


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--checkpoint-manifest", required=True)
    parser.add_argument("--output", required=True)
    parser.add_argument("--source-manifest", required=True)
    parser.add_argument("--source-sha256", required=True)
    parser.add_argument("--training-shards")
    parser.add_argument("--training-shards-sha256")
    parser.add_argument("--qualification", action="store_true")
    args = parser.parse_args()
    verify_source(args.source_manifest, args.source_sha256)
    result = build_registry(
        args.checkpoint_manifest,
        args.output,
        collection_path=args.training_shards,
        collection_sha256=args.training_shards_sha256,
        qualification=args.qualification,
    )
    print(
        json.dumps(
            {
                "models": len(result["models"]),
                "registry_sha256": sha(Path(args.output) / "MODEL_REGISTRY.json"),
            }
        ),
        flush=True,
    )


if __name__ == "__main__":
    main()
