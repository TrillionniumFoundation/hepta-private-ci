"""Independent paired/global-data qualification, with pure-file collection.

Scientific execution accepts one sealed Kaggle profile and never submits to a
provider. Raw trees must live in a new task-owned /tmp directory. The execution
owner archives all success or failure bytes; /kaggle/working is only transport.
No optimizer, diagnostic TRAIN, DEV or TEST is executed by this qualification.
"""

import argparse
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import re
import sys
import time
import traceback


SCHEMA = "hepta.proper-pair.global-data-law-independent-qualification.v1"
BASE_SOURCE_SHA = "88a34c7a19a33822247e8279d18f667c84107774d0892f962fde89951ef5c433"
BASE_ARCHIVE_SHA = "794903b909a9e09e8f0893d42759dae2e10b1e2e09acf56111299cc0b1267f3d"
ANCESTOR_MANIFEST_SHA = "8c9886d38db879fe86a6904e1c19ba19f5ed604d5db89231ef9adf4d5277c9e0"
ENVIRONMENT_SHA = "7ac453e7d60281a7e9f9a085cff1c0be9e8ffcb0cc936ed4ed870830a0213e2d"
PROBE_FILE_SHA = "60fc3b68cb6d6e700d1952e09f675624f25d810ef23f87cd58baef125ab2ff13"
LOCKED_MODULES = {
    "paired_global_objective_v1.py": "4886dbf2ca08d8cc6df071ed04e0206cc891882a1c335dd1e222e6092937d4b9",
    "paired_global_multiplier_v1.py": "e4daef2ccf1aaa1d7cc7dc967dbbcc395aaa6d2def0a00fbe0f45f4d55e18700",
    "qualify_paired_global_v1.py": "ffb2b8b88b73e80f6e847d5cd538c9d9b8254fc17d94dab7a52af70f3c6b4c36",
}
ANCESTORS = ("hepta-17-32", "ordinary-17-32", "hepta-29-32", "ordinary-29-32")
CASES = [[s, m] for s in (0, 1) for m in (1, 2, 8, 15)]
COUNTS = {"main_D_particles": 8, "normalizer_particles": 24, "baseline_particles": 32,
          "target_only_replay_particles": 2, "no_grad_replay_particles": 2, "active_graph_particles": 18,
          "actual_generator_particles": 68, "actual_core_transitions": 204, "actual_media_files": 272,
          "owned_data_case_index_draws": 20, "source_constructor_calls": 20}
COMPONENT_COUNTS = {**{key: 0 for key in COUNTS}, "owned_data_case_index_draws": 24}
TOTAL_COUNTS = {key: 4 * n + COMPONENT_COUNTS[key] for key, n in COUNTS.items()}


def require(condition, message):
    if not condition:
        raise ValueError(message)


def sha(path):
    with Path(path).open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def identity(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()).hexdigest()


def fsync_directory(path):
    descriptor = os.open(Path(path), os.O_RDONLY | os.O_DIRECTORY)
    try:
        os.fsync(descriptor)
    finally:
        os.close(descriptor)


def write_json(path, value):
    with Path(path).open("x") as stream:
        json.dump(value, stream, sort_keys=True, indent=2, allow_nan=False); stream.write("\n")
        stream.flush(); os.fsync(stream.fileno())
    fsync_directory(Path(path).parent)
    return sha(path)


def read_pinned(path, pin):
    require(type(pin) is str and re.fullmatch("[0-9a-f]{64}", pin) is not None and sha(path) == pin,
            "Pinned file bytes changed")
    return json.loads(Path(path).read_bytes())


def regular_file(root, name):
    root, relative = Path(root).resolve(), PurePosixPath(name)
    require(type(name) is str and name and not relative.is_absolute() and ".." not in relative.parts
            and str(relative) == name, "Invalid relative scientific path")
    path = root / relative
    require(path.is_file() and not path.is_symlink() and path.resolve().is_relative_to(root)
            and not any(parent.is_symlink() for parent in path.parents if parent.is_relative_to(root)),
            "Missing, symlinked or escaping scientific file")
    return path


def read_protocol(path, pin):
    value = read_pinned(path, pin)
    require(value["schema"] == SCHEMA and value["status"] == "sealed_before_scientific_execution",
            "An unsealed protocol cannot execute or collect science")
    require(value["base"]["source_manifest_sha256"] == BASE_SOURCE_SHA
            and value["base"]["archive_sha256"] == BASE_ARCHIVE_SHA and value["base"]["archive_bytes"] == 279759
            and value["ancestor_manifest_sha256"] == ANCESTOR_MANIFEST_SHA, "Frozen generator/ancestor ancestry changed")
    require(set(value["runtime_profiles"]) == {"kaggle-qiqian"}, "No substitute runtime profile")
    environment = value["runtime_profiles"]["kaggle-qiqian"]
    require(len(environment["environment"]) == 18
            and identity(environment["environment"]) == environment["environment_sha256"] == ENVIRONMENT_SHA
            and environment["probe_file_sha256"] == PROBE_FILE_SHA, "The independently observed runtime changed")
    require(value["source_files"] == {**LOCKED_MODULES, Path(__file__).name: sha(__file__)},
            "A reviewed scientific module or this runner changed")
    population = value["population"]
    require(population["ancestors"] == list(ANCESTORS)
            and population["per_ancestor"] == COUNTS and population["components"] == COMPONENT_COUNTS
            and population["complete_profile"] == TOTAL_COUNTS and population["cases"] == CASES
            and population["schedule"] == ["shared"] * 3 and population["study_seed"] == 2026120806
            and population["counter"] == 0 and population["roles"] == {"D": [4, 2, 2], "NORMALIZER": [12, 2, 0], "BASELINE": [4, 8, 2]}
            and value["optimizer_updates"] == 0 and value["formal_TRAIN_DEV_TEST_consumed"] is False
            and value["cross_profile_scientific_gate_composition_allowed"] is False,
            "The fixed independent qualification population changed")
    require([entry["label"] for entry in value["ancestor_inputs"]] == list(ANCESTORS), "Different ancestor ordering")
    return value


def verify_source(manifest_path, protocol):
    manifest_path = Path(manifest_path).resolve()
    manifest = read_pinned(manifest_path, protocol["source_manifest_sha256"])
    require(manifest["schema"] == SCHEMA + ".source" and manifest["files"] == protocol["source_files"]
            and Path(__file__).resolve().parent == manifest_path.parent, "Executing runner is outside its sealed source")
    for name, pin in manifest["files"].items():
        require(sha(regular_file(manifest_path.parent, name)) == pin, "A source member changed")
    actual = {p.relative_to(manifest_path.parent).as_posix() for p in manifest_path.parent.rglob("*")
              if p.is_file() and "__pycache__" not in p.parts and p.resolve() != manifest_path}
    require(actual == set(manifest["files"]), "Missing or undeclared execution source files")


def _trace_counts(root):
    import torch

    counts = {"step_trace_files": 0, "layer_records": 0, "active_coordinates": 0, "hit_coordinates": 0,
              "survivor_coordinates": 0, "rare_log_complement_coordinates_in_training_only": 0,
              "training_representation_layer_records": 0, "inference_representation_layer_records": 0}
    for path in sorted(Path(root).rglob("STEP-*-TRACE.pt")):
        counts["step_trace_files"] += 1
        for trace in torch.load(path, map_location="cpu", weights_only=True):
            active, hits = trace["active"], trace["hit"].bool() & trace["active"]
            counts["layer_records"] += 1
            counts["active_coordinates"] += int(active.sum()); counts["hit_coordinates"] += int(hits.sum())
            counts["survivor_coordinates"] += int((active & ~hits).sum())
            counts["rare_log_complement_coordinates_in_training_only"] += int(trace["rare_log_complement_domain"].sum())
            name = "training_representation_layer_records" if trace["training_gradient_representation_available"] else "inference_representation_layer_records"
            counts[name] += 1
    return counts


def _ancestor(args, root, protocol):
    import torch
    import paired_global_objective_v1 as q
    from qualify_paired_global_v1 import qualify_ancestor
    from experiments.multimodal_output_portfolio.joint_hepta_20261029.proper_fitting_worker_v4 import configure
    from experiments.multimodal_output_portfolio.joint_hepta_20261029.sampled_branch_worker_v3 import load_sampled_ancestor

    entries = read_pinned(args.ancestor_manifest, ANCESTOR_MANIFEST_SHA)["checkpoints"]
    require(entries == protocol["ancestor_inputs"], "Original ancestor declarations changed")
    entry = next(row for row in entries if row["label"] == args.ancestor)
    model, imported = load_sampled_ancestor(args.ancestor_root, entry)
    configure(model)
    before = q.digest(q.validate_model(model))
    write_json(root / "ANCESTOR_IMPORT.json", imported)
    qualified = qualify_ancestor(model, args.ancestor, args.base_source_manifest, root / "QUALIFICATION")
    batches = {role: json.loads((root / "QUALIFICATION" / role / "RESULT.json").read_bytes()) for role in q.ROLES}
    counts = {"main_D_particles": batches["D"]["counts"]["generator_particles"],
        "normalizer_particles": batches["NORMALIZER"]["counts"]["generator_particles"],
        "baseline_particles": batches["BASELINE"]["counts"]["generator_particles"],
        "target_only_replay_particles": qualified["target_replay"]["generator_particles"],
        "no_grad_replay_particles": qualified["no_grad_replay"]["generator_particles"],
        "active_graph_particles": sum(b["counts"]["gradient_graphs"] for b in batches.values()) + 2,
        **{"actual_" + key: n for key, n in qualified["counts"].items()},
        "owned_data_case_index_draws": sum(b["sampling"]["data_draws"] for b in batches.values()),
        "source_constructor_calls": sum(len(b["groups"]) for b in batches.values())}
    trace = _trace_counts(root)
    require(counts == COUNTS and trace["step_trace_files"] == counts["actual_core_transitions"]
            and trace["training_representation_layer_records"] == 54 * model.config["depth"]
            and trace["inference_representation_layer_records"] == 150 * model.config["depth"],
            "Native cost or active/no-grad trace population differs")
    require(q.digest(q.validate_model(model)) == before and all(p.grad is None for p in model.parameters()),
            "Read-only qualification changed model state, flags or None gradients")
    return {"counts": counts, "trace_coverage": trace, "qualification_result_sha256": sha(root / "QUALIFICATION" / "RESULT.json"),
            "ancestor_file_sha256": entry["file_sha256"], "ancestor_model_sha256": entry["model_sha256"],
            "imported_parameters_do_not_restore_old_mean_execution_law": True}


def _seal_task(root, receipt):
    files = {}
    for path in sorted(root.rglob("*")):
        require(not path.is_symlink(), "Scientific tree contains a symlink")
        if path.is_file():
            files[path.relative_to(root).as_posix()] = {"sha256": sha(path), "bytes": path.stat().st_size}
    receipt["all_files_sha256"] = write_json(root / "ALL_FILES.json", {"schema": SCHEMA + ".inventory", "files": files})
    return write_json(root / "TASK.json", receipt)


def verify_task(root, pin, protocol, protocol_pin, profile):
    """Hash every original scientific byte; no Torch/model/provider call."""
    root = Path(root).resolve()
    task = read_pinned(root / "TASK.json", pin)
    inventory = read_pinned(root / "ALL_FILES.json", task["all_files_sha256"])
    require(profile in protocol["runtime_profiles"] and task["schema"] == SCHEMA + ".task"
            and task["status"] == "complete" and task["runtime_profile"] == profile
            and task["protocol_sha256"] == protocol_pin and task["source_manifest_sha256"] == protocol["source_manifest_sha256"]
            and task["base_source_manifest_sha256"] == BASE_SOURCE_SHA and task["base_archive_sha256"] == BASE_ARCHIVE_SHA
            and task["environment"] == protocol["runtime_profiles"][profile]["environment"]
            and task["environment_sha256"] == ENVIRONMENT_SHA and task["optimizer_updates"] == 0
            and task["formal_TRAIN_DEV_TEST_consumed"] is False
            and task["global_torch_rng_before_sha256"] == task["global_torch_rng_after_sha256"]
            and task["global_RNG_unchanged_owned_streams_consumed"] is True
            and task["logical_task_id"] == identity({"protocol_sha256": protocol_pin, "profile": profile,
                "mode": task["mode"], "ancestor": task["ancestor"]}), "Different study, runtime or incomplete task")
    require(inventory["schema"] == SCHEMA + ".inventory", "Wrong full-artifact inventory")
    files = inventory["files"]
    require(not any(PurePosixPath(name).name == "FAILED.json" for name in files), "Failed prefix cannot qualify")
    require({p.relative_to(root).as_posix() for p in root.rglob("*") if p.is_file()}
            == set(files) | {"ALL_FILES.json", "TASK.json"}, "Missing or undeclared collected scientific bytes")
    for name, item in files.items():
        path = regular_file(root, name)
        require(sha(path) == item["sha256"] and path.stat().st_size == item["bytes"], "Collected bytes changed")
    mode, ancestor = task["mode"], task["ancestor"]
    require((mode == "components" and ancestor is None) or (mode == "ancestor" and ancestor in ANCESTORS), "Wrong logical part")
    expected = COUNTS if mode == "ancestor" else COMPONENT_COUNTS
    require(task["counts"] == expected, "Declared actual task population differs")
    for filename in ("image.png", "audio.wav", "video.apng", "text.txt"):
        require(sum(PurePosixPath(name).name == filename for name in files) == expected["actual_generator_particles"],
                "Actual-media population differs from retained bytes")
    name = ("QUALIFICATION" if mode == "ancestor" else "COMPONENTS") + "/RESULT.json"
    result = read_pinned(regular_file(root, name), task["qualification_result_sha256"])
    require(result["status"] == "qualified" and result["optimizer_updates"] == 0
            and result["TRAIN_DEV_TEST_opened"] is False, "Incomplete internal scientific qualification")
    if mode == "ancestor":
        entry = next(row for row in protocol["ancestor_inputs"] if row["label"] == ancestor)
        require(task["ancestor_file_sha256"] == entry["file_sha256"] and task["ancestor_model_sha256"] == entry["model_sha256"]
                and result["ancestor"] == ancestor and result["no_grad_replay"]["bit_exact_content_media_RNG_passed"]
                and result["no_grad_replay"]["whole_H_log_mass_is_None_without_gradient"]
                and result["target_replay"]["absolute_X_difference"] > 1e-12
                and len(result["packet_negatives"]["cases"]) == 6
                and all(row["rejected"] for row in result["packet_negatives"]["cases"]), "Ancestor or focused gates differ")
    return task


def collect_profile(protocol_path, protocol_pin, profile, tasks, output):
    """One complete five-part cohort; official attempted-task ledger is separate."""
    protocol = read_protocol(protocol_path, protocol_pin)
    require(profile in protocol["runtime_profiles"] and len(tasks) == 5, "Collect one complete declared profile")
    rows = [verify_task(row["directory"], row["task_sha256"], protocol, protocol_pin, profile) for row in tasks]
    expected = {("components", None), *(("ancestor", name) for name in ANCESTORS)}
    require({(row["mode"], row["ancestor"]) for row in rows} == expected
            and len({row["logical_task_id"] for row in rows}) == 5 and len({row["execution_key"] for row in rows}) == 5,
            "Repeated, missing or substituted scientific task")
    counts = {key: sum(row["counts"][key] for row in rows) for key in COUNTS}
    require(counts == TOTAL_COUNTS, "Incomplete scientific population")
    root = Path(output).resolve()
    require(all(not root.is_relative_to(Path(row["directory"]).resolve()) for row in tasks), "Collection would alter input")
    root.mkdir(parents=True, exist_ok=False)
    receipt = {"schema": SCHEMA + ".profile-qualified", "status": "scientific_files_qualified_pending_official_ledger_admission",
        "runtime_profile": profile, "protocol_sha256": protocol_pin, "source_manifest_sha256": protocol["source_manifest_sha256"],
        "environment_sha256": ENVIRONMENT_SHA, "tasks": tasks, "counts": counts,
        "logical_task_ids": sorted(row["logical_task_id"] for row in rows), "optimizer_updates": 0,
        "formal_TRAIN_DEV_TEST_consumed": False, "cross_profile_composition_used": False,
        "provider_complete_population_reconciled_here": False, "overall_execution_qualification": False,
        "training_or_dynamic_controller_benefit_claimed": False, "collector_source_sha256": sha(__file__),
        "collector_executed_generator": False}
    write_json(root / "SCIENTIFIC_FILES_QUALIFIED.json", receipt)
    return receipt


def main():
    began, cpu = time.perf_counter(), time.process_time()
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--mode", choices=("components", "ancestor"), required=True)
    parser.add_argument("--runtime-profile", choices=("kaggle-qiqian",), required=True)
    for name in ("protocol", "protocol-sha256", "source-manifest", "base-archive", "base-source-manifest",
                 "ancestor-manifest", "runtime-probe", "execution-key", "output"):
        parser.add_argument("--" + name, required=True)
    parser.add_argument("--ancestor", choices=ANCESTORS); parser.add_argument("--ancestor-root")
    args = parser.parse_args()
    require(bool(args.execution_key.strip()) and ((args.mode == "ancestor" and args.ancestor and args.ancestor_root)
            or (args.mode == "components" and args.ancestor is None)), "Explicit execution/ancestor identity required")
    root = Path(args.output).resolve()
    require(root != Path("/tmp") and root.is_relative_to(Path("/tmp")), "Raw scientific tree must be task-owned under /tmp")
    for immutable in (Path(args.source_manifest).resolve().parent, Path(args.base_source_manifest).resolve().parent,
                      Path(args.ancestor_root).resolve() if args.ancestor_root else Path(args.ancestor_manifest).resolve().parent):
        require(not root.is_relative_to(immutable), "Output cannot modify a sealed input/source tree")
    root.mkdir(parents=True, exist_ok=False)
    fsync_directory(root.parent); fsync_directory(root)
    claim = {"schema": SCHEMA + ".claim", "mode": args.mode, "ancestor": args.ancestor,
        "runtime_profile": args.runtime_profile, "protocol_sha256": args.protocol_sha256,
        "execution_key": args.execution_key, "automatic_retry": False, "optimizer_updates": 0}
    write_json(root / "CLAIM.json", claim)
    try:
        protocol = read_protocol(args.protocol, args.protocol_sha256); verify_source(args.source_manifest, protocol)
        require(sha(args.base_archive) == BASE_ARCHIVE_SHA and Path(args.base_archive).stat().st_size == 279759,
                "Exact original base archive is required")
        require(sha(args.ancestor_manifest) == ANCESTOR_MANIFEST_SHA, "Original ancestor manifest changed")
        probe = read_pinned(args.runtime_probe, PROBE_FILE_SHA)
        require(probe["environment"] == protocol["runtime_profiles"][args.runtime_profile]["environment"], "Probe bytes/environment differ")
        for key in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS"):
            os.environ[key] = "1"
        sys.dont_write_bytecode = True
        sys.path.insert(0, str(Path(args.base_source_manifest).resolve().parent))
        import torch
        torch.set_num_threads(1); torch.set_num_interop_threads(1); torch.use_deterministic_algorithms(True)
        import paired_global_objective_v1 as q
        from qualify_paired_global_v1 import qualify_components
        q.verify_source(args.base_source_manifest, BASE_SOURCE_SHA)
        environment = q.runtime_identity()
        require(environment == protocol["runtime_profiles"][args.runtime_profile]["environment"]
                and identity(environment) == ENVIRONMENT_SHA, "Exact preregistered runtime mismatch")
        global_rng = torch.get_rng_state().clone()
        write_json(root / "ENVIRONMENT.json", {"environment": environment, "environment_sha256": identity(environment)})
        logical = identity({"protocol_sha256": args.protocol_sha256, "profile": args.runtime_profile,
                            "mode": args.mode, "ancestor": args.ancestor})
        if args.mode == "components":
            result = qualify_components(root / "COMPONENTS")
            require(result["data_streams"]["owned_data_case_index_draws"] == 24, "Component data-index population changed")
            scientific = {"counts": COMPONENT_COUNTS, "qualification_result_sha256": sha(root / "COMPONENTS" / "RESULT.json")}
        else:
            scientific = _ancestor(args, root, protocol)
        require(torch.equal(global_rng, torch.get_rng_state()), "Scientific task polluted global Torch RNG")
        require(q.runtime_identity() == environment, "Runtime changed within one task")
        verify_source(args.source_manifest, protocol); q.verify_source(args.base_source_manifest, BASE_SOURCE_SHA)
        receipt = {"schema": SCHEMA + ".task", "status": "complete", "mode": args.mode, "ancestor": args.ancestor,
            "runtime_profile": args.runtime_profile, "logical_task_id": logical, "execution_key": args.execution_key,
            "protocol_sha256": args.protocol_sha256, "source_manifest_sha256": protocol["source_manifest_sha256"],
            "base_source_manifest_sha256": BASE_SOURCE_SHA, "base_archive_sha256": BASE_ARCHIVE_SHA,
            "environment": environment, "environment_sha256": identity(environment), **scientific,
            "optimizer_updates": 0, "formal_TRAIN_DEV_TEST_consumed": False,
            "global_torch_rng_before_sha256": q.tensor_digest(global_rng), "global_torch_rng_after_sha256": q.tensor_digest(torch.get_rng_state()),
            "global_RNG_unchanged_owned_streams_consumed": True, "qualified_gate_requires_all_five_same_profile_tasks": True,
            "cpu_seconds": time.process_time() - cpu, "wall_seconds_before_seal": time.perf_counter() - began}
        pin = _seal_task(root, receipt)
        print(json.dumps({"status": "complete", "logical_task_id": logical, "task_sha256": pin, "counts": receipt["counts"]}))
    except BaseException as exc:
        write_json(root / "FAILED.json", {**claim, "status": "failed", "exception": type(exc).__name__,
            "message": str(exc), "traceback": traceback.format_exc(), "partial_population_admissible": False,
            "failed_prefix_must_be_retained": True, "formal_TRAIN_DEV_TEST_consumed": False,
            "cpu_seconds": time.process_time() - cpu, "wall_seconds": time.perf_counter() - began})
        raise


if __name__ == "__main__":
    main()
