"""Fixed-registry TEST execution and complete read-only artifact collection."""

from pathlib import Path
import shutil
import time

from .contract import digest
from .model import tensor_digest
from .proper_fitting_worker_v4 import sha, validate_model, write_json
from .temporal_fitting_analysis_v1 import MODEL_KEYS, analyze
from .temporal_fitting_contract_v1 import (
    read_pinned,
    require,
    seal_inventory,
    validate_runtime,
)
from .temporal_fitting_evaluate_v1 import evaluate_cohort, verify_cohort
from .temporal_fitting_plan_v1 import (
    EVALUATION_HORIZONS,
    REPLICATES,
    SCHEMA,
    TEST_SOURCE_BLOCKS,
    identity,
    model_entries,
    run_id,
)
from .temporal_fitting_worker_v1 import restore_checkpoint


def load_registry(path, pin, *, common, qualification_sha):
    registry = read_pinned(path, pin)
    require(
        registry.get("schema") == SCHEMA + ".registry"
        and registry.get("status") == "complete"
        and registry.get("all_training_complete") is True
        and registry.get("source_manifest_sha256") == common["source_manifest_sha256"]
        and registry.get("protocol_sha256") == common["protocol_sha256"]
        and registry.get("protocol_file_sha256") == common["protocol_file_sha256"]
        and registry.get("qualification_sha256") == qualification_sha,
        "TEST requires the exact completed new training registry",
    )
    expected = model_entries()
    require(
        len(registry["models"]) == len(expected),
        "Incomplete 28-model temporal registry",
    )
    for actual, model in zip(registry["models"], expected, strict=True):
        require(
            identity({key: actual.get(key) for key in MODEL_KEYS}) == identity(model),
            "Registered endpoint population changed",
        )
        receipt = actual["checkpoint_receipt"]
        owner_condition = "H1-U24" if model["kind"] == "initial" else model["condition"]
        owner_replicate = (
            REPLICATES[0] if model["kind"] == "initial" else model["replicate"]
        )
        owner_id = run_id(model["ancestor"], owner_condition, owner_replicate)
        require(
            receipt["completed_updates"] == model["completed_updates"]
            and receipt["bindings"]["ancestor"] == model["ancestor"]
            and receipt["bindings"]["role"] == "TRAIN"
            and receipt["bindings"]["condition"] == owner_condition
            and receipt["bindings"]["replicate"] == owner_replicate
            and receipt["bindings"]["run_id"] == owner_id
            and actual["checkpoint_owner_run_id"] == owner_id
            and receipt["bindings"]["source_manifest_sha256"]
            == common["source_manifest_sha256"]
            and receipt["bindings"]["protocol_sha256"] == common["protocol_sha256"]
            and receipt["bindings"]["protocol_file_sha256"]
            == common["protocol_file_sha256"]
            and receipt["bindings"]["qualification_sha256"] == qualification_sha
            and receipt["bindings"]["environment"] == registry["environment"],
            "A TEST endpoint changed its checkpoint or qualified runtime binding",
        )
    require(
        registry["runtime_payload_sha256"] == identity(registry["environment"]),
        "Registry runtime payload identity changed",
    )
    return registry


def evaluation_binding(common, qualification_sha, registry_sha, entry, environment):
    return {
        "schema": SCHEMA + ".evaluation-binding",
        **common,
        "qualification_sha256": qualification_sha,
        "registry_sha256": registry_sha,
        "model_id": entry["model_id"],
        "checkpoint_file_sha256": entry["checkpoint_receipt"]["file_sha256"],
        "checkpoint_scientific_payload_sha256": entry["scientific_payload_sha256"],
        "environment": environment,
        "runtime_payload_sha256": identity(environment),
        "role": "TEST",
        "all_training_decisions_complete_before_TEST": True,
    }


def run_evaluation(
    source_manifest,
    source_sha,
    inputs,
    protocol_path,
    qualification_path,
    qualification_sha,
    registry_path,
    registry_sha,
    model_index,
    horizon,
    source_block,
    output,
    *,
    checkpoint_override=None,
):
    from .temporal_fitting_run_v1 import admit_qualification, source_admission

    common = source_admission(source_manifest, source_sha, inputs, protocol_path)
    qualification = admit_qualification(
        qualification_path, qualification_sha, common, require_same_runtime=True
    )
    registry = load_registry(
        registry_path, registry_sha, common=common, qualification_sha=qualification_sha
    )
    require(
        registry["environment"] == qualification["environment"] == validate_runtime(),
        "TEST runtime differs from the exact qualified training profile",
    )
    require(
        type(model_index) is int and 0 <= model_index < len(registry["models"]),
        "Unknown TEST model index",
    )
    require(
        type(horizon) is int
        and horizon in EVALUATION_HORIZONS
        and type(source_block) is int
        and source_block in range(len(TEST_SOURCE_BLOCKS)),
        "A declared H1/H3 source block is required",
    )
    entry = registry["models"][model_index]
    receipt = entry["checkpoint_receipt"]
    path = (
        entry["checkpoint_path"] if checkpoint_override is None else checkpoint_override
    )
    model, optimizer, history = restore_checkpoint(
        path, receipt, bindings=receipt["bindings"]
    )
    scientific = {
        "model": model.state_dict(),
        "buffers": dict(model.named_buffers()),
        "execution": validate_model(model),
        "optimizer": optimizer.state_dict(),
        "history": history,
    }
    require(
        tensor_digest(scientific) == entry["scientific_payload_sha256"]
        and digest(validate_model(model)) == receipt["model_execution_sha256"],
        "Actual restored TEST state differs from its unselected registry endpoint",
    )
    del optimizer, history, scientific
    binding = evaluation_binding(
        common, qualification_sha, registry_sha, entry, registry["environment"]
    )
    # The only optional path override transports the identical pinned bytes;
    # it cannot substitute a different checkpoint, model or training history.
    result = evaluate_cohort(
        model,
        entry["model_id"],
        horizon,
        source_block,
        output,
        checkpoint_receipt=receipt,
        bindings=binding,
    )
    require(
        validate_runtime() == registry["environment"],
        "Evaluation changed the qualified runtime",
    )
    from .sampled_branch_worker_v3 import verify_source

    verify_source(source_manifest, source_sha)
    return result


def collect_evaluation(
    source_manifest,
    source_sha,
    inputs,
    protocol_path,
    qualification_path,
    qualification_sha,
    registry_path,
    registry_sha,
    collection_path,
    collection_sha,
    output,
):
    from .temporal_fitting_run_v1 import (
        admit_qualification,
        new_output,
        source_admission,
    )

    started, cpu = time.perf_counter(), time.process_time()
    common = source_admission(source_manifest, source_sha, inputs, protocol_path)
    qualification = admit_qualification(
        qualification_path, qualification_sha, common, require_same_runtime=False
    )
    registry = load_registry(
        registry_path, registry_sha, common=common, qualification_sha=qualification_sha
    )
    require(
        registry["environment"] == qualification["environment"],
        "Registry qualification runtime differs",
    )
    collection = read_pinned(collection_path, collection_sha)
    require(
        collection.get("schema") == SCHEMA + ".evaluation-collection"
        and all(
            collection.get(key) == common[key]
            for key in (
                "source_manifest_sha256",
                "protocol_sha256",
                "protocol_file_sha256",
            )
        )
        and collection.get("qualification_sha256") == qualification_sha
        and collection.get("registry_sha256") == registry_sha,
        "TEST collection changed its exact source/protocol/qualification/registry binding",
    )
    expected = [
        (entry["model_id"], horizon, block)
        for entry in registry["models"]
        for horizon in EVALUATION_HORIZONS
        for block in range(len(TEST_SOURCE_BLOCKS))
    ]
    require(
        len(collection["cohorts"]) == len(expected) == 224,
        "Every declared model/horizon/source block must be present before analysis",
    )
    require(
        [
            (ref["model_id"], ref["horizon"], ref["source_block"])
            for ref in collection["cohorts"]
        ]
        == expected,
        "TEST collection has duplicated, reordered or replaced logical cohorts",
    )
    root = new_output(output, source_manifest)
    shutil.copyfile(collection_path, root / "COLLECTION.json")
    write_json(
        root / "PLAN.json",
        {
            "schema": SCHEMA + ".complete-TEST-collection-plan",
            **common,
            "qualification_sha256": qualification_sha,
            "registry_sha256": registry_sha,
            "collection_file_sha256": collection_sha,
            "expected_logical_cohorts": 224,
            "expected_tasks": 13440,
            "expected_media_files": 215040,
            "new_neural_requests_or_optimizer_updates": 0,
        },
    )
    lookup = {entry["model_id"]: entry for entry in registry["models"]}
    rows, verified = [], []
    for index, ref in enumerate(collection["cohorts"]):
        entry = lookup[ref["model_id"]]
        binding = evaluation_binding(
            common, qualification_sha, registry_sha, entry, registry["environment"]
        )
        result = verify_cohort(
            ref["directory"],
            ref["result_sha256"],
            model_id=ref["model_id"],
            horizon=ref["horizon"],
            source_block=ref["source_block"],
            checkpoint_receipt=entry["checkpoint_receipt"],
            bindings=binding,
        )
        for row in result["rows"]:
            rows.append(
                {
                    **row,
                    "directory": str(
                        (Path(ref["directory"]) / row["directory"]).resolve()
                    ),
                }
            )
        checked = {
            **ref,
            "verified_cases": result["complete_cases"],
            "actual_latent_paths": result["actual_latent_paths"],
            "actual_core_transitions": result["actual_core_transitions"],
            "actual_bundles": result["actual_bundles"],
            "actual_media_files": result["actual_media_files"],
            "all_files_sha256": result["all_files_sha256"],
        }
        write_json(root / f"VERIFIED-{index:03d}.json", checked)
        verified.append(checked)
        if (index + 1) % 8 == 0:
            print(
                f"temporal-TEST-collect cohorts={index + 1}/224 cases={len(rows)}/13440",
                flush=True,
            )
    binding = {
        "source_manifest_sha256": source_sha,
        "protocol_sha256": common["protocol_sha256"],
        "protocol_file_sha256": common["protocol_file_sha256"],
        "qualification_sha256": qualification_sha,
        "registry_sha256": registry_sha,
        "row_collection_sha256": identity(rows),
    }
    analysis = analyze(rows, registry["models"], bindings=binding)
    require(
        analysis["complete_rows"] == 13440
        and analysis["actual_latent_particle_paths"] == 53760
        and analysis["actual_core_transitions"] == 107520
        and analysis["actual_generation_media_files"] == 215040,
        "Complete TEST execution or inference denominator changed",
    )
    write_json(root / "ROWS.json", rows)
    write_json(root / "ANALYSIS.json", analysis)
    inventory_sha = seal_inventory(root, "RESULTS.json")
    result = {
        "schema": SCHEMA + ".complete-TEST-collection",
        "status": "complete",
        **binding,
        "collection_file_sha256": collection_sha,
        "logical_cohorts": 224,
        "complete_cases": len(rows),
        "rows_file_sha256": sha(root / "ROWS.json"),
        "analysis_file_sha256": sha(root / "ANALYSIS.json"),
        "all_files_sha256": inventory_sha,
        "verified_cohorts": verified,
        "actual_latent_particle_paths": 53760,
        "actual_core_transitions": 107520,
        "actual_four_modal_bundles": 53760,
        "actual_generation_media_files": 215040,
        "new_neural_requests_or_optimizer_updates": 0,
        "cpu_seconds": time.process_time() - cpu,
        "wall_seconds_before_receipt": time.perf_counter() - started,
    }
    write_json(root / "RESULTS.json", result)
    return result
