"""Exact executing sources and complete same-environment qualification gates."""

import platform

from common import read, require, sha, verify_source
from plan import identity, jobs, population, protocol, runs


def dependencies(args, root):
    p = protocol()
    own = verify_source(root, "SOURCE_MANIFEST.json")
    registration = read(root / "REGISTRATION.json")
    require(registration["protocol_sha256"] == sha(root / "PROTOCOL.json")
            and registration["population_sha256"] == identity(population()), "The original full registration differs")
    return {"source_manifest_sha256": own, "protocol_sha256": sha(root / "PROTOCOL.json"),
            "population_sha256": identity(population()),
            "parent_manifest_sha256": verify_source(args.source, p["parent_manifest_file"], p["parent_manifest_sha256"]),
            "cv_manifest_sha256": verify_source(args.cv_source, "SOURCE_MANIFEST.json", p["cv_manifest_sha256"]),
            "dynamic_manifest_sha256": verify_source(args.dynamic_source, "SOURCE_MANIFEST.json", p["dynamic_manifest_sha256"]),
            "training_manifest_sha256": verify_source(args.training_source, "SOURCE_MANIFEST.json", p["training_manifest_sha256"])}


def environment():
    import numpy as np
    import torch
    return {"python": platform.python_version(), "torch": torch.__version__, "numpy": np.__version__,
            "device": "cpu", "dtype": "float64", "threads": torch.get_num_threads()}


def preceding_dynamic(directory, p):
    names = ("RESULTS.json", "ADMISSION.json", "DYNAMIC_COMPONENTS.json", "ALL_FIXED_WORDS.json")
    result, admitted, component, fixed = [read(directory / name) for name in names]
    pins = result["source_pins"]
    require(result["status"] == "complete_dynamic_fixed_parameter_qualification"
            and result["complete_paths"] == 296 and result["media_files"] == 1184
            and result["paired_full_gradient_vectors"] == 144 and result["all_actual_autograd_calls"] == 145
            and result["optimizer_updates"] == result["clipping_calls"] == 0
            and len(result["completed"]) == 72 and len(result["summaries"]) == 9,
            "The original complete same-runtime dynamic qualification is required")
    require(pins == admitted["source_pins"] and pins["candidate_manifest_sha256"] == p["dynamic_manifest_sha256"]
            and pins["parent_manifest_sha256"] == p["parent_manifest_sha256"]
            and pins["cv_manifest_sha256"] == p["cv_manifest_sha256"] and pins["environment"] == environment()
            and result["model_unchanged_sha256"] == admitted["model_sha256"] == p["ancestor_full_imported_state_sha256"]
            and component["status"] == "passed" and component["exact_four_particle_worlds"] == 1250
            and {int(k): len(v) for k, v in fixed.items()} == {65: 1, 115: 23, 190: 247},
            "Preceding dynamic source, environment, initialization or whole population differs")
    return {name: sha(directory / name) for name in names}


def study_qualification(directory, pins):
    result, admitted = read(directory / "RESULTS.json"), read(directory / "ADMISSION.json")
    component, restored = read(directory / "COMPONENTS.json"), read(directory / "ZERO_UPDATE_RESTORE.json")
    require(result["status"] == "complete_actor_information_qualification"
            and result["source_pins"] == admitted["source_pins"] == pins
            and result["complete_paths"] == 18 and result["media_files"] == 72
            and result["actual_actor_gradient_vectors"] == 6 and result["optimizer_updates"] == 0
            and result["original_live_path_parity_pairs"] == 3
            and result["input_history_four_particle_cases"] == 3
            and result["zero_update_actual_actor_optimizer_restore_passed"]
            and result["zero_update_restore_receipt_sha256"] == sha(directory / "ZERO_UPDATE_RESTORE.json")
            and admitted["environment"] == environment(), "The full new actor-information qualification is required")
    require(result["model_unchanged_sha256"] == protocol()["ancestor_full_imported_state_sha256"],
            "The new qualification did not preserve the complete common ancestor")
    require(component["status"] == "passed" and component["actual_neural_calls"] == component["optimizer_updates"] == 0
            and component["equal_cost_action_order_distinguished"]
            and restored["actor_parameter_blocks"] == 4 and len(restored["optimizer_step_counts"]) == 4
            and set(restored["optimizer_step_counts"].values()) == {0}
            and restored["full_model_buffers_and_optimizer_restored_in_second_instance"],
            "The information negative controls or actual empty-Adam restoration is incomplete")
    return {name: sha(directory / name) for name in ("RESULTS.json", "ADMISSION.json", "COMPONENTS.json", "ZERO_UPDATE_RESTORE.json")}


def verify_barrier(directory, pins):
    value = read(directory / "FROZEN.json")
    require(value["status"] == "all_fixed_candidates_and_actor_endpoints_frozen"
            and value["source_pins"] == pins and value["complete_fixed_candidates"] == 247
            and len(value["trained_endpoints"]) == 4 and value["actual_optimizer_updates"] == 480
            and [row["run_id"] for row in value["trained_endpoints"]] == [row["run_id"] for row in runs()]
            and set(value["all_preconfirmation_shards"]) == {j["job_id"] for j in jobs() if j["role"] != "CONFIRMATION"}
            and value["before_any_confirmation"] and value["selection_used_confirmation"] is False,
            "All fixed candidates and four complete actor endpoints must freeze before confirmation")
    require(sha(directory / "FIT_SELECTION.json") == value["fit_selection_sha256"], "Frozen FIT selection changed")
    selection = read(directory / "FIT_SELECTION.json")
    require(selection["status"] == "complete_FIT_selection" and selection["candidate_count"] == 247
            and selection["complete_cases_per_candidate"] == 30 and len(selection["all_fit_mean_joint_risks"]) == 247
            and selection["selection_used_TEST"] is False, "The full fixed-family selection is incomplete")
    return value, selection
