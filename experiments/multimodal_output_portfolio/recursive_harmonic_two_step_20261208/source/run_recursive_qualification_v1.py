"""Independent two-step recursive qualification; sealed protocol required.

No provider access or automatic retry. Components and ancestors execute only
under one selected exact runtime profile. verify_task/collect_profile use pure
stdlib, verify every retained file, and never import Torch or execute a model.
Common file-admission patterns follow the previously sealed harmonic v1 runner.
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


SCHEMA = "hepta.harmonic-real-generator.two-step-capped12.independent-qualification.v1"
BASE_SOURCE_SHA = "88a34c7a19a33822247e8279d18f667c84107774d0892f962fde89951ef5c433"
BASE_ARCHIVE_SHA = "794903b909a9e09e8f0893d42759dae2e10b1e2e09acf56111299cc0b1267f3d"
ANCESTOR_MANIFEST_SHA = "8c9886d38db879fe86a6904e1c19ba19f5ed604d5db89231ef9adf4d5277c9e0"
LOCKED_MODULES = {
    "recursive_q_gradient_v1.py": "bbad55f56117b6347fbac371d79c2ee4ac3e6cd2cefbc29a2a77b3917ee17af4",
    "qualify_recursive_q_v1.py": "7f0dd1bb6faabc01348badfc9f90d331460db6c28d0fdbed0fa133156991e8bb",
    "recursive_harmonic_two_step_reference_v2.py": "1069ccd4e7da8347ad8dfa51568753a24331af3449bd58fcfd0e97dc77a2dc67",
    "harmonic_q_gradient_v1.py": "7c46bb68101f73ac37395d5f83044461cb8ed3648a94237250622804682dd82a",
}
ANCESTORS = ("hepta-17-32", "ordinary-17-32", "hepta-29-32", "ordinary-29-32")
FIXED = {"main_D_trees": 4, "normalizer_trees": 12, "target_replay_trees": 1, "actual_encoded_prefixes": 17}
VARIABLE = ("actual_terminal_emissions", "actual_core_transitions", "actual_media_files")
COUNT_KEYS = tuple(FIXED) + VARIABLE


def require(condition, message):
    if not condition:
        raise ValueError(message)


def sha(path):
    with Path(path).open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def identity(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()).hexdigest()


def write_json(path, value):
    with Path(path).open("x") as stream:
        json.dump(value, stream, sort_keys=True, indent=2, allow_nan=False); stream.write("\n")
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
    protocol = read_pinned(path, pin)
    require(protocol["schema"] == SCHEMA and protocol["status"] == "sealed_before_scientific_execution",
            "A draft cannot execute or qualify science")
    dependencies = protocol["immutable_dependencies"]
    require(dependencies["base_source_manifest_sha256"] == BASE_SOURCE_SHA
            and dependencies["base_archive_sha256"] == BASE_ARCHIVE_SHA
            and dependencies["base_archive_bytes"] == 279759
            and dependencies["ancestor_index"]["sha256"] == ANCESTOR_MANIFEST_SHA
            and dependencies["leaf_module_sha256"] == LOCKED_MODULES["harmonic_q_gradient_v1.py"],
            "Frozen base, ancestor or leaf dependency changed")
    require(protocol["source_files"] == {**LOCKED_MODULES, Path(__file__).name: sha(__file__)},
            "A reviewed scientific module or runner changed")
    require(set(protocol["runtime_profiles"]) == {"colab", "ai395"}
            and protocol["selected_complete_cohort_profile"] in protocol["runtime_profiles"],
            "Select exactly one complete predeclared runtime cohort before science")
    for row in protocol["runtime_profiles"].values():
        require(len(row["environment"]) == 18 and identity(row["environment"]) == row["environment_sha256"],
                "An observed exact runtime identity is missing")
    objective, population = protocol["objective"], protocol["population"]
    require(objective["instant"] == objective["beta"] == ["1/2", "1/2"]
            and objective["inner_J"] == objective["root_K"] == 12
            and objective["finite_primitive_is_normalized_certainty_equivalent"] is False,
            "Recursive preference or finite approximation changed")
    require(protocol["cases"] == [{"source_id": 0, "subset": 9,
                "namespace": "hepta-two-step-positive-harmonic-20261208-v1/qualification",
                "schedule": ["shared", "shared"], "draw_id": 0}]
            and [entry["label"] for entry in dependencies["ancestors"]] == list(ANCESTORS)
            and population["component_tasks"] == 1 and population["ancestor_tasks"] == 4
            and population["cases_per_ancestor"] == 1 and population["D_trees_per_case"] == 4
            and population["normalizer_trees_per_case"] == 12 and population["target_replay_trees_per_case"] == 1
            and population["total_encoded_prefixes"] == 68 and population["main_prefixes"] == 64
            and population["replayed_prefixes"] == 4 and population["planned_leaf_count_min"] == 68
            and population["planned_leaf_count_max"] == 816 and population["planned_core_transition_count_min"] == 136
            and population["planned_core_transition_count_max"] == 884 and population["planned_actual_media_file_count_min"] == 272
            and population["planned_actual_media_file_count_max"] == 3264
            and population["target_replay_role"] == "D" and population["target_replay_draw_id"] == 0
            and population["target_replay_matches_main_D_tree_index"] == 0 and population["coin_values_generated_per_tree"] == 11
            and population["target_replay_enters_any_mean_or_normalizer"] is False
            and population["N_depends_on_prefix_or_leaf_outcomes"] is False,
            "The independent qualification population changed")
    require(protocol["gradient_contract"]["optimizer_updates"] == 0
            and all(protocol["data_policy"][name] is False for name in ("TRAIN_consumed", "DEV_consumed", "TEST_consumed"))
            and protocol["runtime_policy"]["cross_profile_parts_may_be_combined"] is False,
            "Training, evaluation data or mixed-profile work is outside this qualification")
    return protocol


def verify_source(manifest_path, protocol):
    manifest_path = Path(manifest_path).resolve()
    manifest = read_pinned(manifest_path, protocol["source_manifest_sha256"])
    require(manifest["schema"] == SCHEMA+".source" and manifest["files"] == protocol["source_files"]
            and Path(__file__).resolve().parent == manifest_path.parent, "Runner is outside its sealed source")
    for name, pin in manifest["files"].items():
        require(sha(regular_file(manifest_path.parent, name)) == pin, "A source member changed")
    actual = {p.relative_to(manifest_path.parent).as_posix() for p in manifest_path.parent.rglob("*")
              if p.is_file() and p.resolve() != manifest_path}
    require(actual == set(manifest["files"]), "Source has missing, undeclared or cached bytecode files; run with -B")


def validate_counts(counts, *, components=False, ancestors=1):
    require(set(counts) == set(COUNT_KEYS) and all(type(value) is int and value >= 0 for value in counts.values()),
            "Invalid exact integer population")
    if components:
        require(all(value == 0 for value in counts.values()), "Components cannot generate neural media")
        return
    require(all(counts[key] == ancestors*n for key, n in FIXED.items()), "Fixed prefix population changed")
    prefixes, leaves = counts["actual_encoded_prefixes"], counts["actual_terminal_emissions"]
    require(prefixes <= leaves <= 12*prefixes and counts["actual_core_transitions"] == prefixes+leaves
            and counts["actual_media_files"] == 4*leaves, "Realized leaf, transition or codec counts disagree")


def _trace_counts(root):
    import torch

    result = {"prefix_layer_records": 0, "suffix_layer_records": 0, "active_coordinates": 0,
        "hit_coordinates": 0, "survivor_coordinates": 0, "rare_log_complement_coordinates": 0,
        "training_representation_layer_records": 0, "inference_representation_layer_records": 0}
    paths = sorted(set(Path(root).rglob("PREFIX_TRACE.pt")) | set(Path(root).rglob("TRACE.pt")))
    for path in paths:
        for trace in torch.load(path, map_location="cpu", weights_only=True):
            active, hits = trace["active"], trace["hit"].bool() & trace["active"]
            result["prefix_layer_records" if path.name == "PREFIX_TRACE.pt" else "suffix_layer_records"] += 1
            result["active_coordinates"] += int(active.sum()); result["hit_coordinates"] += int(hits.sum())
            result["survivor_coordinates"] += int((active & ~hits).sum())
            result["rare_log_complement_coordinates"] += int(trace["rare_log_complement_domain"].sum())
            result["training_representation_layer_records" if trace["training_gradient_representation_available"]
                   else "inference_representation_layer_records"] += 1
    return result


def _ancestor(args, root):
    import recursive_q_gradient_v1 as q
    from qualify_recursive_q_v1 import qualify_ancestor
    from experiments.multimodal_output_portfolio.joint_hepta_20261029.proper_fitting_worker_v4 import configure
    from experiments.multimodal_output_portfolio.joint_hepta_20261029.sampled_branch_worker_v3 import load_sampled_ancestor

    entries = read_pinned(args.ancestor_manifest, ANCESTOR_MANIFEST_SHA)["checkpoints"]
    require([row["label"] for row in entries] == list(ANCESTORS), "Original ancestor population changed")
    entry = next(row for row in entries if row["label"] == args.ancestor)
    model, imported = load_sampled_ancestor(args.ancestor_root, entry)
    configure(model)
    before = q.digest(q.leaf.validate_model(model))
    write_json(root / "ANCESTOR_IMPORT.json", imported)
    qualified = qualify_ancestor(model, args.ancestor, args.base_source_manifest, root / "RECURSIVE")
    require(q.digest(q.leaf.validate_model(model)) == before and all(p.grad is None for p in model.parameters()),
            "Qualification changed model state, flags or None gradients")
    counts = {key: qualified[key] for key in COUNT_KEYS}
    validate_counts(counts)
    return {"counts": counts, "realized_leaf_counts": qualified["realized_leaf_counts"],
        "qualification_result_sha256": sha(root / "RECURSIVE" / "RESULT.json"),
        "trace_coverage": _trace_counts(root), "ancestor_file_sha256": entry["file_sha256"],
        "ancestor_model_sha256": entry["model_sha256"],
        "imported_parameters_do_not_restore_old_mean_execution_law": True}


def _seal_task(root, receipt):
    files = {}
    for path in sorted(root.rglob("*")):
        require(not path.is_symlink(), "Scientific tree contains a symlink")
        if path.is_file():
            files[path.relative_to(root).as_posix()] = {"sha256": sha(path), "bytes": path.stat().st_size}
    receipt["all_files_sha256"] = write_json(root / "ALL_FILES.json", {"schema": SCHEMA+".inventory", "files": files})
    return write_json(root / "TASK.json", receipt)


def verify_task(root, pin, protocol, protocol_pin, profile):
    root = Path(root).resolve()
    task = read_pinned(root / "TASK.json", pin)
    inventory = read_pinned(root / "ALL_FILES.json", task["all_files_sha256"])
    require(profile == protocol["selected_complete_cohort_profile"] and task["runtime_profile"] == profile
            and task["schema"] == SCHEMA+".task" and task["status"] == "complete"
            and task["protocol_sha256"] == protocol_pin and task["source_manifest_sha256"] == protocol["source_manifest_sha256"]
            and task["base_source_manifest_sha256"] == BASE_SOURCE_SHA and task["base_archive_sha256"] == BASE_ARCHIVE_SHA
            and task["environment"] == protocol["runtime_profiles"][profile]["environment"]
            and task["environment_sha256"] == protocol["runtime_profiles"][profile]["environment_sha256"]
            and task["optimizer_updates"] == 0 and task["formal_TRAIN_DEV_TEST_consumed"] is False
            and task["global_torch_rng_before_sha256"] == task["global_torch_rng_after_sha256"]
            and task["global_RNG_unchanged_owned_streams_consumed"] is True
            and task["logical_task_id"] == identity({"protocol_sha256": protocol_pin, "profile": profile,
                "mode": task["mode"], "ancestor": task["ancestor"]}), "Different or incomplete scientific task")
    require(task["mode"] in ("components", "ancestor")
            and (task["ancestor"] in ANCESTORS if task["mode"] == "ancestor" else task["ancestor"] is None),
            "Unknown task population")
    require(inventory["schema"] == SCHEMA+".inventory", "Wrong complete inventory")
    files = inventory["files"]
    require(not any(PurePosixPath(name).name == "FAILED.json" for name in files), "Failed prefix cannot qualify")
    require({p.relative_to(root).as_posix() for p in root.rglob("*") if p.is_file()}
            == set(files) | {"ALL_FILES.json", "TASK.json"}, "Missing or undeclared scientific files")
    for name, item in files.items():
        path = regular_file(root, name)
        require(sha(path) == item["sha256"] and path.stat().st_size == item["bytes"], "Scientific bytes changed")
    counts = task["counts"]
    validate_counts(counts, components=task["mode"] == "components")
    leaves, prefixes = counts["actual_terminal_emissions"], counts["actual_encoded_prefixes"]
    for filename in ("image.png", "audio.wav", "video.apng", "text.txt"):
        require(sum(PurePosixPath(name).name == filename for name in files) == leaves,
                "Actual terminal media files disagree with realized leaves")
    require(sum(PurePosixPath(name).name == "PREFIX_TRACE.pt" for name in files) == prefixes
            and sum(PurePosixPath(name).name == "TRACE.pt" for name in files) == leaves,
            "Actual prefix/suffix trace population differs")
    if task["mode"] == "ancestor":
        qualified = read_pinned(root / "RECURSIVE" / "RESULT.json", task["qualification_result_sha256"])
        require(qualified["status"] == "qualified" and {key: qualified[key] for key in COUNT_KEYS} == counts,
                "Task differs from complete recursive qualification")
        realized = task["realized_leaf_counts"]
        require(realized == qualified["realized_leaf_counts"] and set(realized) == {"D", "NORMALIZER", "TARGET_REPLAY"}
                and [len(realized[name]) for name in ("D", "NORMALIZER", "TARGET_REPLAY")] == [4, 12, 1]
                and all(type(n) is int and 1 <= n <= 12 for values in realized.values() for n in values)
                and sum(sum(values) for values in realized.values()) == leaves, "Realized N plans disagree")
    else:
        components = json.loads((root / "COMPONENTS" / "RESULT.json").read_bytes())
        require(components["status"] == "qualified" and components["generator_calls"] == 0
                and components["actual_media_files"] == components["random_draws"] == components["optimizer_updates"] == 0
                and components["core_sha256"] == LOCKED_MODULES["recursive_q_gradient_v1.py"]
                and components["independent_oracle_sha256"] == LOCKED_MODULES["recursive_harmonic_two_step_reference_v2.py"]
                and [row["cap"] for row in components["finite_tree_rows"]] == [1, 2, 3, 4]
                and sum(row["finite_outcome_trees"] for row in components["finite_tree_rows"]) == 104,
                "New-interface component qualification is incomplete")
    return task


def collect_profile(protocol_path, protocol_pin, profile, tasks, output):
    """Whole original five-task cohort, all bytes; no Torch import or model calls."""
    protocol = read_protocol(protocol_path, protocol_pin)
    require(profile == protocol["selected_complete_cohort_profile"] and len(tasks) == 5, "One complete selected cohort only")
    rows = [verify_task(row["directory"], row["task_sha256"], protocol, protocol_pin, profile) for row in tasks]
    require({(row["mode"], row["ancestor"]) for row in rows} == {("components", None), *(("ancestor", a) for a in ANCESTORS)}
            and len({row["logical_task_id"] for row in rows}) == len({row["execution_key"] for row in rows}) == 5,
            "Repeated, absent or substituted task")
    counts = {key: sum(row["counts"][key] for row in rows) for key in COUNT_KEYS}
    validate_counts(counts, ancestors=4)
    root = Path(output).resolve()
    require(all(not root.is_relative_to(Path(row["directory"]).resolve()) for row in tasks), "Collection cannot mutate task trees")
    root.mkdir(parents=True, exist_ok=False)
    receipt = {"schema": SCHEMA+".profile-qualified", "status": "qualified", "runtime_profile": profile,
        "protocol_sha256": protocol_pin, "source_manifest_sha256": protocol["source_manifest_sha256"],
        "environment_sha256": protocol["runtime_profiles"][profile]["environment_sha256"], "tasks": tasks,
        "logical_task_ids": sorted(row["logical_task_id"] for row in rows), "counts": counts,
        "optimizer_updates": 0, "formal_TRAIN_DEV_TEST_consumed": False, "cross_profile_composition_used": False,
        "exact_recursive_NDU_gradient_claimed": False, "training_or_dynamic_controller_benefit_claimed": False,
        "collector_source_sha256": sha(__file__), "collector_executed_generator": False}
    write_json(root / "QUALIFIED.json", receipt)
    return receipt


def main():
    began, cpu = time.perf_counter(), time.process_time()
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--mode", choices=("components", "ancestor"), required=True)
    parser.add_argument("--runtime-profile", choices=("colab", "ai395"), required=True)
    for name in ("protocol", "protocol-sha256", "source-manifest", "base-archive", "base-source-manifest", "ancestor-manifest", "execution-key", "output"):
        parser.add_argument("--"+name, required=True)
    parser.add_argument("--ancestor", choices=ANCESTORS); parser.add_argument("--ancestor-root")
    args = parser.parse_args()
    require(bool(args.execution_key.strip()) and ((args.mode == "ancestor" and args.ancestor and args.ancestor_root)
            or (args.mode == "components" and args.ancestor is None)), "Explicit task/ancestor identity is required")
    root = Path(args.output).resolve()
    for immutable in (Path(args.source_manifest).resolve().parent, Path(args.base_source_manifest).resolve().parent,
                      Path(args.ancestor_root).resolve() if args.ancestor_root else Path(args.ancestor_manifest).resolve().parent):
        require(not root.is_relative_to(immutable), "Output cannot mutate a sealed input/source")
    root.mkdir(parents=True, exist_ok=False)
    claim = {"schema": SCHEMA+".claim", "mode": args.mode, "ancestor": args.ancestor,
        "runtime_profile": args.runtime_profile, "protocol_sha256": args.protocol_sha256,
        "execution_key": args.execution_key, "automatic_retry": False, "optimizer_updates": 0}
    write_json(root / "CLAIM.json", claim)
    try:
        protocol = read_protocol(args.protocol, args.protocol_sha256)
        require(args.runtime_profile == protocol["selected_complete_cohort_profile"], "Changed preselected complete cohort")
        verify_source(args.source_manifest, protocol)
        require(sha(args.base_archive) == BASE_ARCHIVE_SHA and Path(args.base_archive).stat().st_size == 279759,
                "Exact immutable base archive required")
        require(sha(args.ancestor_manifest) == ANCESTOR_MANIFEST_SHA, "Original ancestor manifest changed")
        for key in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS"):
            os.environ[key] = "1"
        sys.dont_write_bytecode = True
        sys.path.insert(0, str(Path(args.base_source_manifest).resolve().parent))
        import torch
        torch.set_num_threads(1); torch.set_num_interop_threads(1); torch.use_deterministic_algorithms(True)
        import recursive_q_gradient_v1 as q
        from qualify_recursive_q_v1 import qualify_components
        q.leaf.verify_source(args.base_source_manifest, BASE_SOURCE_SHA)
        environment = q.leaf.runtime_identity()
        expected = protocol["runtime_profiles"][args.runtime_profile]
        require(environment == expected["environment"] and identity(environment) == expected["environment_sha256"],
                "Exact selected runtime mismatch")
        global_rng = torch.get_rng_state().clone()
        write_json(root / "ENVIRONMENT.json", {"environment": environment, "environment_sha256": identity(environment)})
        logical = identity({"protocol_sha256": args.protocol_sha256, "profile": args.runtime_profile,
                            "mode": args.mode, "ancestor": args.ancestor})
        if args.mode == "components":
            qualify_components(root / "COMPONENTS")
            scientific = {"counts": {key: 0 for key in COUNT_KEYS}}
        else:
            scientific = _ancestor(args, root)
        require(torch.equal(global_rng, torch.get_rng_state()) and q.leaf.runtime_identity() == environment,
                "Scientific task changed global RNG or runtime")
        verify_source(args.source_manifest, protocol); q.leaf.verify_source(args.base_source_manifest, BASE_SOURCE_SHA)
        receipt = {"schema": SCHEMA+".task", "status": "complete", "mode": args.mode, "ancestor": args.ancestor,
            "runtime_profile": args.runtime_profile, "logical_task_id": logical, "execution_key": args.execution_key,
            "protocol_sha256": args.protocol_sha256, "source_manifest_sha256": protocol["source_manifest_sha256"],
            "base_source_manifest_sha256": BASE_SOURCE_SHA, "base_archive_sha256": BASE_ARCHIVE_SHA,
            "environment": environment, "environment_sha256": identity(environment), **scientific,
            "optimizer_updates": 0, "formal_TRAIN_DEV_TEST_consumed": False,
            "global_torch_rng_before_sha256": q.tensor_digest(global_rng),
            "global_torch_rng_after_sha256": q.tensor_digest(torch.get_rng_state()),
            "global_RNG_unchanged_owned_streams_consumed": True,
            "qualified_gate_requires_all_five_same_profile_tasks": True,
            "cpu_seconds": time.process_time()-cpu, "wall_seconds_before_seal": time.perf_counter()-began}
        pin = _seal_task(root, receipt)
        print(json.dumps({"status": "complete", "logical_task_id": logical, "task_sha256": pin, "counts": receipt["counts"]}))
    except BaseException as exc:
        write_json(root / "FAILED.json", {**claim, "status": "failed", "exception": type(exc).__name__,
            "message": str(exc), "traceback": traceback.format_exc(), "partial_population_admissible": False,
            "failed_prefix_must_be_retained": True, "formal_TRAIN_DEV_TEST_consumed": False,
            "cpu_seconds": time.process_time()-cpu, "wall_seconds": time.perf_counter()-began})
        raise


if __name__ == "__main__":
    main()
