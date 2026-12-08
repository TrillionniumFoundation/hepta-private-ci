"""Pure-file admission for four original ordered-initial-state tasks."""

import hashlib
import json
import math
import os
from pathlib import Path, PurePosixPath


PROFILE = "hepta.ordered-public-initial-state.native-qualification.v1"
MODEL_PROFILE = "hepta.joint-generation.ordered-public-initial-state.v1"
QUALIFICATION_PROFILE = "hepta.ordered-public-initial-state.recorded-interface-qualification.v1"
STREAM_PROFILE = "hepta.ordered-public-initial-state.fixed-innovation-pairs.v1"
ANCESTORS = ("hepta-17-32", "ordinary-17-32", "hepta-29-32", "ordinary-29-32")
STUDY_SEEDS = dict(zip(ANCESTORS, range(2026120861, 2026120865), strict=True))
BASE_SOURCE = "88a34c7a19a33822247e8279d18f667c84107774d0892f962fde89951ef5c433"
BASE_ARCHIVE = "794903b909a9e09e8f0893d42759dae2e10b1e2e09acf56111299cc0b1267f3d"
ANCESTOR_MANIFEST = "8c9886d38db879fe86a6904e1c19ba19f5ed604d5db89231ef9adf4d5277c9e0"
PUBLIC_SOURCES = "216b5e3c513b5d46a6b14284bb675e731a1c9443102355d21bc071783f26d147"
ENVIRONMENT = "7ac453e7d60281a7e9f9a085cff1c0be9e8ffcb0cc936ed4ed870830a0213e2d"
PROBE_FILE = "60fc3b68cb6d6e700d1952e09f675624f25d810ef23f87cd58baef125ab2ff13"
LOCKED_MODULES = {
    "paired_global_objective_v1.py": "4886dbf2ca08d8cc6df071ed04e0206cc891882a1c335dd1e222e6092937d4b9",
    "ordered_public_initial_v1.py": "c6d0c0387f06b9e46ce9f5115179864418198103526a999375d85ce142a4a0f9",
    "ordered_initial_trajectory_v1.py": "af2dd9f51f8fc66c63000f46913eeb219bba3697d61a7934d4df8bdf1cebba98",
    "qualify_ordered_initial_v1.py": "684c7304bd47f62c88bbf68c52657c1c470edc9524d20baa4489049bcedbd72d"}
NEW_MODULES = ("ordered_initial_qualification_contract_v1.py", "run_ordered_initial_qualification_v1.py")
RESOURCES = {"provider_job_seconds": 600, "input_and_science_seconds": 480, "retention_reserve_seconds": 120,
    "complete_export_max_bytes": 128 * 2**20, "complete_export_max_files": 32, "archive_part_max_bytes": 8 * 2**20,
    "local_raw_archives_copies_max_bytes": 2 * 2**30, "dispatch_free_disk_min_bytes": 8 * 2**30,
    "one_logical_task_per_provider_job": True, "maximum_concurrent_provider_jobs_across_studies": 2,
    "same_account_official_collect_artifacts_fetch_must_be_serial": True}
COUNTS = {"source_calls": 1, "tensor_task_calls": 1, "base_encode_calls": 6, "adapter_evaluations": 4,
    "initial_slots_evaluations": 10, "core_initial_state_evaluations": 10, "generator_paths": 4,
    "core_transitions": 8, "generator_output_calls": 4, "emission_particles": 4, "actual_media_files": 16,
    "adapter_context_autograd_calls": 1, "actor_forward_calls": 0, "native_core_gradient_representations": 0,
    "optimizer_updates": 0, "manual_declared_parameter_assignments": 1}
PATHS = ("PATH_BASE_A", "PATH_ZERO_A", "PATH_WITNESS_A", "PATH_WITNESS_B")
EXPERIMENT = {"model_profile": MODEL_PROFILE, "source_id": 0, "observed_subset": 15,
    "namespace": "hepta-ordered-initial-qualification-20261208-v1", "schedule": ["shared", "image"],
    "tokens_A": [1, 2] + [0] * 14, "tokens_B": [2, 1] + [0] * 14,
    "manual_adapter_assignment": {"weight_row": 0, "weight_column": 9729, "value": .25},
    "base_parameters_frozen": True, "optimizer_updates": 0,
    "context_gradient_scalar": "initial_context[0,0]",
    "context_absolute_tolerance": "64*float64_epsilon*(1+max_base_context_abs+0.25*tanh(0.25))",
    "gradient_absolute_tolerance": "512*float64_epsilon*max(1,max_abs_complete_public_feature)",
    "all_actual_zero_pair_values_trace_rng_media_equal_required": True,
    "zero_pair_state_byte_parity_reported_separately": True,
    "witness_media_difference_or_quality_improvement_required": False,
    "same_innovation_pairs_are_not_independent_samples": True,
    "source_constructor_target_retained_but_not_used_in_witness_or_gradient": True}


def require(value, message):
    if not value:
        raise ValueError(message)


def sha(path):
    with Path(path).open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def identity(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()).hexdigest()


def write_json(path, value):
    with Path(path).open("x") as stream:
        json.dump(value, stream, indent=2, sort_keys=True, allow_nan=False); stream.write("\n")
        stream.flush(); os.fsync(stream.fileno())
    descriptor = os.open(Path(path).parent, os.O_RDONLY | os.O_DIRECTORY)
    try:
        os.fsync(descriptor)
    finally:
        os.close(descriptor)
    return sha(path)


def regular(root, name):
    root, relative = Path(root).resolve(), PurePosixPath(name)
    require(type(name) is str and name and "\\" not in name and not relative.is_absolute()
            and ".." not in relative.parts and str(relative) == name and name != ".", "Unsafe relative path")
    path = root / relative
    require(path.is_file() and not path.is_symlink() and path.resolve().is_relative_to(root)
            and not any(p.is_symlink() for p in path.parents if p.is_relative_to(root)), "Missing or escaping file")
    return path


def read_pinned(path, pin):
    require(type(pin) is str and len(pin) == 64 and sha(path) == pin, "Pinned original bytes changed")
    return json.loads(Path(path).read_bytes())


def inventory(root):
    root, files = Path(root).resolve(), {}
    def fail(error):
        raise error
    for directory, dirs, names in os.walk(root, onerror=fail, followlinks=False):
        require(not any((Path(directory) / n).is_symlink() for n in dirs + names), "Symlink in original tree")
        for name in names:
            path = Path(directory) / name
            require(path.is_file(), "Nonregular original member")
            files[path.relative_to(root).as_posix()] = {"sha256": sha(path), "bytes": path.stat().st_size}
    return dict(sorted(files.items()))


def population():
    return {"ancestors": list(ANCESTORS), "logical_tasks": 4, "study_seeds": STUDY_SEEDS,
            "counts_per_ancestor": COUNTS, "counts_all_four": {k: 4 * v for k, v in COUNTS.items()},
            "additional_adaptive_samples": 0, "TRAIN_DEV_TEST_opened": False}


def streams(ancestor):
    return {pair: {role + "_seed": int(identity([STREAM_PROFILE, STUDY_SEEDS[ancestor], pair, role])[:16], 16) % 2**63
                   for role in ("core", "emission")} for pair in ("zero_parity", "ordered_witness")}


def task_rows(protocol_pin):
    return [{"ancestor": ancestor, "mode": "ancestor", "runtime_profile": "kaggle-qiqian",
        "logical_task_id": identity({"protocol_sha256": protocol_pin, "ancestor": ancestor}),
        "execution_key": f"ndu-ordered-initial-88bf-{protocol_pin[:12]}-{i:02d}"}
        for i, ancestor in enumerate(ANCESTORS)]


def read_protocol(path, pin):
    value = read_pinned(path, pin)
    require(value["schema"] == PROFILE and value["status"] == "sealed_before_scientific_execution",
            "A draft cannot execute or qualify science")
    require(value["population"] == population() and value["resources"] == RESOURCES
            and value["experiment"] == EXPERIMENT, "Scientific population, experiment or resources changed")
    runtime = value["runtime"]
    require(runtime["profile"] == "kaggle-qiqian" and len(runtime["environment"]) == 18
            and identity(runtime["environment"]) == runtime["environment_sha256"] == ENVIRONMENT
            and runtime["probe_file_sha256"] == PROBE_FILE, "Observed 18-field runtime changed")
    require(value["parents"] == {"base_source_sha256": BASE_SOURCE, "base_archive_sha256": BASE_ARCHIVE,
        "ancestor_manifest_sha256": ANCESTOR_MANIFEST, "public_sources_sha256": PUBLIC_SOURCES}, "Immutable ancestry changed")
    require(set(value["source_files"]) == set(LOCKED_MODULES) | set(NEW_MODULES)
            and all(value["source_files"][name] == pin for name, pin in LOCKED_MODULES.items())
            and value["source_files"][Path(__file__).name] == sha(__file__), "Reviewed source changed")
    require(value["optimizer_updates"] == 0 and value["TRAIN_DEV_TEST_opened"] is False
            and value["automatic_scientific_retry"] is False and value["old_or_other_study_results_reused"] is False,
            "Qualification scope changed")
    return value


def verify_source(manifest_path, protocol):
    path = Path(manifest_path).resolve(); manifest = read_pinned(path, protocol["source_manifest_sha256"])
    require(manifest["schema"] == PROFILE + ".source" and manifest["files"] == protocol["source_files"]
            and path.parent == Path(__file__).resolve().parent, "Code is outside sealed source")
    actual = inventory(path.parent)
    require(set(actual) == set(manifest["files"]) | {path.name}
            and all(actual[name]["sha256"] == pin for name, pin in manifest["files"].items()), "Source set or bytes changed")


def verify_inputs(root, protocol):
    require(inventory(root) == protocol["input_files"], "Sealed input set or bytes changed")
    require(read_pinned(regular(root, "KAGGLE_ENVIRONMENT_PROBE.json"), PROBE_FILE)["environment"]
            == protocol["runtime"]["environment"], "Original runtime probe changed")
    entries = read_pinned(regular(root, "CHECKPOINTS.json"), ANCESTOR_MANIFEST)["checkpoints"]
    sources = read_pinned(regular(root, "PUBLIC_SOURCES.json"), PUBLIC_SOURCES)["checkpoints"]
    require(entries == protocol["ancestor_inputs"] and [row["label"] for row in entries] == list(ANCESTORS)
            and all(all(row[k] == original[k] for k in ("label", "file_sha256", "model_sha256", "path"))
                    for row, original in zip(entries, sources, strict=True)), "Original public ancestors changed")
    require(sha(regular(root, "BASE_SOURCE_MANIFEST.json")) == BASE_SOURCE, "Base source manifest changed")


def verify_qualification(root, pin, ancestor):
    root = Path(root); result = read_pinned(root / "QUALIFICATION.json", pin); actual = inventory(root)
    require(result["profile"] == QUALIFICATION_PROFILE and result["status"] == "qualified_recorded_interfaces"
            and result["model_profile"] == MODEL_PROFILE and result["counts"] == COUNTS
            and result["study_seed"] == STUDY_SEEDS[ancestor] and result["streams"] == streams(ancestor),
            "The original four-path qualification or stream population changed")
    require(set(actual) == set(result["files"]) | {"QUALIFICATION.json"}
            and all(actual[name] == row for name, row in result["files"].items())
            and not any(PurePosixPath(name).name in ("FAILED.json", "PARTIAL_MODEL_CALL_LEDGER.json") for name in actual),
            "Filtered, failed or incomplete original qualification")
    ledger = json.loads(regular(root, "MODEL_CALL_LEDGER.json").read_bytes())
    require(ledger["counts"] == COUNTS and [row["sequence"] for row in ledger["completed_calls"]]
            == list(range(len(ledger["completed_calls"]))), "Original invocation ledger changed")
    for name in ("adapter_evaluations", "initial_slots_evaluations", "actor_forward_calls"):
        require(sum(row.get("completed_module") == name for row in ledger["completed_calls"]) == COUNTS[name],
                "Observed module calls differ from their recorded count")
    encodes = [row for row in ledger["completed_calls"] if "completed_encode" in row]
    require(len(encodes) == 6 and sum(row["completed_encode"] == "ordered" for row in encodes) == 4
            and sum(row["core_initial_state_fanout_from_verified_source"] for row in encodes) == 10,
            "Completed initializations differ from the original source fanout")
    checks = ("all_initial_and_step_inner_values_equal", "all_complete_core_trace_values_equal",
        "all_raw_latents_equal", "complete_text_laws_equal", "initial_rng_equal", "final_rng_equal",
        "canonical_observation_identity_equal", "actual_media_byte_index_equal")
    require(all(result["zero_pair"][key] is True for key in checks)
            and result["zero_pair"]["same_innovations_not_independent_observations"] is True,
            "The zero adapter did not qualify its actual paired paths")
    for name, field in (("MODEL_ZERO.pt", "model_zero_packet"), ("WITNESS_ADAPTER.pt", "witness_adapter_packet"),
                        ("CONTEXT_GRADIENT_PROBE.pt", "context_gradient_packet")):
        packet = result[field]
        require(actual[name] == {"sha256": packet["file_sha256"], "bytes": packet["bytes"]}, "Original tensor packet changed")
    for name in ("model_zero", "model_assigned"):
        model = result[name]
        require(model["config"]["execution_profile"] == MODEL_PROFILE and model["all_accumulated_gradients_are_None"] is True
                and {n for n, flag in model["requires_grad"].items() if flag}
                == {"public_residual.weight", "public_residual.bias"}
                and not any(model["module_training"].values()), "Adapter scope, frozen base or module modes changed")
    require(len(result["context_gradient_max_errors"]) == 2
            and all(math.isfinite(error) and 0 <= error <= result["context_gradient_absolute_tolerance"]
                    for error in result["context_gradient_max_errors"])
            and 0 < result["context_gradient_absolute_tolerance"] < 1e-10,
            "The original full context-gradient algebra did not qualify")
    require(set(result["schema_rejections"]) == {"old_state_type", "old_state_dictionary", "private_public_field", "mutated_public_snapshot"}
            and all(row["exception"] == "ValueError" for row in result["schema_rejections"].values()), "Schema rejection scope changed")
    require(result["global_rng_unchanged"] is result["accumulated_gradients_remain_None"] is True
            and result["quality_or_full_training_gradient_qualified"] is result["TRAIN_DEV_TEST_opened"] is False,
            "Recorded qualification exceeds its scope")
    for index, name in enumerate(PATHS):
        path = json.loads(regular(root, name + "/PATH.json").read_bytes())
        selected = streams(ancestor)["zero_parity" if index < 2 else "ordered_witness"]
        require(path == result["paths"][index] and path["schedule"] == EXPERIMENT["schedule"]
                and all(path[k] == value for k, value in selected.items())
                and len(path["steps"]) == path["actual_core_transitions"] == 2
                and path["actual_media_files"] == 4 and path["actor_forward_calls"] == path["optimizer_updates"] == 0
                and path["native_H_score_is_None"] is True and path["private_target_read"] is path["external_feedback_read"] is False,
                "An original generation path or its scope changed")
        require(inventory(root / name / "MEDIA") == path["media_index"], "Actual complete media differ")
    require(len(result["paths"]) == 4 and sum(PurePosixPath(n).name == "GENERATION.pt" for n in actual) == 4
            and sum(n.endswith("-END.pt") for n in actual) == 8
            and all(sum(PurePosixPath(n).name == media for n in actual) == 4
                    for media in ("image.png", "audio.wav", "video.apng", "text.txt")), "Complete physical-output population differs")
    return result


def seal_task(root, receipt):
    receipt["all_files_sha256"] = write_json(Path(root) / "ALL_FILES.json", {"schema": PROFILE + ".inventory", "files": inventory(root)})
    return write_json(Path(root) / "TASK.json", receipt)


def verify_task(root, pin, protocol, protocol_pin):
    root = Path(root); task = read_pinned(root / "TASK.json", pin)
    require(task["schema"] == PROFILE + ".task" and task["status"] == "complete" and task["protocol_sha256"] == protocol_pin
            and task["source_manifest_sha256"] == protocol["source_manifest_sha256"]
            and task["environment"] == protocol["runtime"]["environment"] and task["environment_sha256"] == ENVIRONMENT,
            "Incomplete task or different source/runtime")
    planned = next(row for row in task_rows(protocol_pin) if row["ancestor"] == task["ancestor"])
    ancestor = next(row for row in protocol["ancestor_inputs"] if row["label"] == task["ancestor"])
    require(all(task[key] == value for key, value in planned.items()) and task["base_source_sha256"] == BASE_SOURCE
            and task["ancestor_file_sha256"] == ancestor["file_sha256"] and task["ancestor_model_sha256"] == ancestor["model_sha256"]
            and task["global_torch_rng_before_sha256"] == task["global_torch_rng_after_sha256"], "Original identity changed")
    original = read_pinned(root / "ALL_FILES.json", task["all_files_sha256"]); actual = inventory(root)
    require(original["schema"] == PROFILE + ".inventory" and set(actual) == set(original["files"]) | {"TASK.json", "ALL_FILES.json"}
            and all(actual[name] == row for name, row in original["files"].items())
            and not any(PurePosixPath(name).name == "FAILED.json" for name in actual), "Incomplete or failed original prefix")
    result = verify_qualification(root / "QUALIFY", task["qualification_sha256"], task["ancestor"])
    require(task["counts"] == result["counts"] and task["frozen_base_unchanged"] is True
            and task["adapter_changed_only_by_declared_assignment"] is True
            and task["optimizer_updates"] == 0 and task["TRAIN_DEV_TEST_opened"] is False,
            "Task misstates actual scientific scope")
    return task


def collect_profile(protocol_path, protocol_pin, tasks, output):
    protocol = read_protocol(protocol_path, protocol_pin)
    require(len(tasks) == 4, "All four newly executed original ancestors are required")
    rows = [verify_task(row["directory"], row["task_sha256"], protocol, protocol_pin) for row in tasks]
    require({row["ancestor"] for row in rows} == set(ANCESTORS)
            and len({row["execution_key"] for row in rows}) == len({row["logical_task_id"] for row in rows}) == 4,
            "Repeated or substituted original population")
    root = Path(output).resolve()
    require(all(not root.is_relative_to(Path(row["directory"]).resolve()) for row in tasks), "Collector would alter original files")
    root.mkdir(parents=True, exist_ok=False)
    result = {"schema": PROFILE + ".scientific-files", "status": "qualified_recorded_interfaces_pending_original_provider_ledger",
        "protocol_sha256": protocol_pin, "source_manifest_sha256": protocol["source_manifest_sha256"],
        "environment_sha256": ENVIRONMENT, "tasks": tasks, "counts": {k: sum(row["counts"][k] for row in rows) for k in COUNTS},
        "original_ancestor_loader_calls": 4, "optimizer_updates": 0, "TRAIN_DEV_TEST_opened": False,
        "overall_execution_qualification": False, "original_provider_ledger_verified_here": False,
        "quality_long_context_or_full_training_gradient_qualified": False, "collector_imported_Torch_or_executed_model": False}
    write_json(root / "SCIENTIFIC_FILES_QUALIFIED.json", result)
    return result
