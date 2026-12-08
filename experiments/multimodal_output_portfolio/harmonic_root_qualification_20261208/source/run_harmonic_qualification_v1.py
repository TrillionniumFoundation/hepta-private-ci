"""Independent, sealed harmonic-generator qualification; no temporal gate.

Scientific modes are components and ancestor. The pure-file collect_profile
function admits one complete runtime profile only, without loading Torch or
running a model. Provider submission, recovery and archive transport stay with
the outer execution owner; this CLI never retries or contacts a provider.
"""

import argparse
import copy
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import re
import sys
import time
import traceback


SCHEMA = "hepta.harmonic-real-generator.independent-qualification.v1"
BASE_SOURCE_SHA = "88a34c7a19a33822247e8279d18f667c84107774d0892f962fde89951ef5c433"
BASE_ARCHIVE_SHA = "794903b909a9e09e8f0893d42759dae2e10b1e2e09acf56111299cc0b1267f3d"
ANCESTOR_MANIFEST_SHA = "8c9886d38db879fe86a6904e1c19ba19f5ed604d5db89231ef9adf4d5277c9e0"
LOCKED_MODULES = {
    "harmonic_q_gradient_v1.py": "7c46bb68101f73ac37395d5f83044461cb8ed3648a94237250622804682dd82a",
    "qualify_harmonic_q_v1.py": "4147b86ef7d9324160c5a41a5bd6e5bd1638b6ea9644f659b0418a967d778a9e",
    "harmonic_gradient_multiplier_v1.py": "ddc46be47534fc3c101a0cffaad88ad469f71b2c05117ce78884fa174f31dbfb",
}
ANCESTORS = ("hepta-17-32", "ordinary-17-32", "hepta-29-32", "ordinary-29-32")
COUNTS = {"main_D_particles": 8, "normalizer_particles": 24, "target_only_replay_particles": 2,
          "actual_generator_particles": 34, "actual_core_transitions": 68, "actual_media_files": 136}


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
    require(type(pin) is str and re.fullmatch("[0-9a-f]{64}", pin) is not None
            and sha(path) == pin, "Pinned file bytes changed")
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
            and value["base"]["archive_sha256"] == BASE_ARCHIVE_SHA
            and value["base"]["archive_bytes"] == 279759
            and value["ancestor_manifest_sha256"] == ANCESTOR_MANIFEST_SHA,
            "Frozen generator/ancestor ancestry changed")
    require(set(value["runtime_profiles"]) == {"colab", "ai395"}, "Only the two preregistered profiles are admissible")
    for row in value["runtime_profiles"].values():
        require(len(row["environment"]) == 18 and identity(row["environment"]) == row["environment_sha256"],
                "An exact independently observed runtime is missing")
    require(value["source_files"] == {**LOCKED_MODULES, Path(__file__).name: sha(__file__)},
            "A reviewed scientific module or this runner changed")
    require(value["population"]["ancestors"] == list(ANCESTORS)
            and value["population"]["per_ancestor"] == COUNTS
            and value["population"]["per_profile"] == {key: 4 * n for key, n in COUNTS.items()}
            and value["population"]["cases"] == [{"source_id": 0, "subset": 9, "schedule": ["shared"]},
                {"source_id": 1, "subset": 15, "schedule": ["shared"] * 3}]
            and value["population"]["D_per_case"] == 4 and value["population"]["normalizer_per_case"] == 12
            and value["population"]["draw_id"] == 0
            and value["optimizer_updates"] == 0 and value["formal_TRAIN_or_TEST_consumed"] is False
            and value["cross_profile_scientific_gate_composition_allowed"] is False,
            "The fixed independent qualification population changed")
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
    require(actual == set(manifest["files"]), "Source contains missing or undeclared files")


def _negative_admissions(conditions, normalizers):
    import harmonic_q_gradient_v1 as q

    d, n = conditions[0]["gradient_result"], normalizers[0]
    bad_x = {**n, "X": list(n["X"])}
    bad_x["X"][0] = .5 if bad_x["X"][0] != .5 else .75
    bad_d = {**d, "D": dict(d["D"])}
    name = next(name for name, value in d["D"].items() if value is not None)
    value = d["D"][name].contiguous().clone()
    value.view(-1)[0] = 0. if value.view(-1)[0].item() != 0. else 1.
    bad_d["D"][name] = value
    bad_receipt = {**n, "receipt": copy.deepcopy(n["receipt"])}
    bad_receipt["receipt"]["status"] = "partial"
    cases = (("wrong_role_same_D_packet", d, d),
             ("different_complete_condition", d, normalizers[1]),
             ("returned_X_tamper", d, bad_x), ("returned_D_tamper", bad_d, n),
             ("unsealed_partial_receipt_tamper", d, bad_receipt))
    rows = []
    for label, left, right in cases:
        try:
            q.check_independent_packets(left, right)
        except ValueError as exc:
            rows.append({"case": label, "expected_rejection_observed": True,
                         "exception": type(exc).__name__, "message": str(exc)})
        else:
            raise AssertionError("A declared invalid packet was admitted: " + label)
    q.check_independent_packets(d, n)
    return {"cases": rows, "actual_generator_particles": 0,
            "original_artifacts_or_returned_tensors_modified": False}


def _trace_counts(root):
    import torch

    counts = {"layer_trace_records": 0, "active_coordinates": 0, "hit_coordinates": 0,
              "survivor_coordinates": 0, "rare_log_complement_coordinates": 0,
              "training_representation_layer_records": 0, "inference_representation_layer_records": 0}
    for path in sorted(Path(root).rglob("STEP-*-TRACE.pt")):
        for trace in torch.load(path, map_location="cpu", weights_only=True):
            active, hits = trace["active"], trace["hit"].bool() & trace["active"]
            counts["layer_trace_records"] += 1
            counts["active_coordinates"] += int(active.sum())
            counts["hit_coordinates"] += int(hits.sum())
            counts["survivor_coordinates"] += int((active & ~hits).sum())
            counts["rare_log_complement_coordinates"] += int(trace["rare_log_complement_domain"].sum())
            key = "training_representation_layer_records" if trace["training_gradient_representation_available"] else "inference_representation_layer_records"
            counts[key] += 1
    return counts


def _ancestor(args, root, protocol):
    import torch
    import harmonic_q_gradient_v1 as q
    from harmonic_gradient_multiplier_v1 import multiply_fixed12
    from qualify_harmonic_q_v1 import qualify_ancestor
    from experiments.multimodal_output_portfolio.joint_hepta_20261029.proper_fitting_worker_v4 import configure
    from experiments.multimodal_output_portfolio.joint_hepta_20261029.sampled_branch_worker_v3 import load_sampled_ancestor

    entries = read_pinned(args.ancestor_manifest, ANCESTOR_MANIFEST_SHA)["checkpoints"]
    require([row["label"] for row in entries] == list(ANCESTORS), "Original ancestor population changed")
    entry = next(row for row in entries if row["label"] == args.ancestor)
    model, imported = load_sampled_ancestor(args.ancestor_root, entry)
    configure(model)
    before = q.digest(q.validate_model(model))
    write_json(root / "ANCESTOR_IMPORT.json", imported)
    qualified = qualify_ancestor(model, args.ancestor, args.base_source_manifest, root / "D_QUALIFICATION")
    normalizers, products, normalizer_counts = [], [], {key: 0 for key in ("actual_generator_particles", "actual_core_transitions", "actual_media_files")}
    for index, condition in enumerate(qualified["conditions"]):
        normalizer = q.estimate_q(model, condition["public"], condition["target"], condition["schedule"],
            source_manifest=args.base_source_manifest, role="NORMALIZER", count=12, draw_id=0,
            output=root / f"CASE-{index}-NORMALIZER")
        normalizers.append(normalizer)
        product = multiply_fixed12(condition["gradient_result"], normalizer, root / f"CASE-{index}-G12")
        products.append({"case": index, "normalizer_result_sha256": normalizer["result_sha256"],
                         "G12_result_sha256": product["result_sha256"], "A12": product["receipt"]["A_K"]})
        for key in normalizer_counts:
            normalizer_counts[key] += normalizer["receipt"][key]
    write_json(root / "NEGATIVE_ADMISSIONS.json", _negative_admissions(qualified["conditions"], normalizers))
    require(q.digest(q.validate_model(model)) == before and all(p.grad is None for p in model.parameters()),
            "Read-only qualification changed model state, flags or None gradients")
    counts = {"main_D_particles": qualified["receipt"]["main_D_particles"],
              "normalizer_particles": normalizer_counts["actual_generator_particles"],
              "target_only_replay_particles": qualified["receipt"]["target_only_replay_particles"]}
    counts.update({key: qualified["receipt"][key] + normalizer_counts[key] for key in normalizer_counts})
    require(counts == COUNTS, "A scientific request or actual-media population is incomplete")
    return {"counts": counts, "products": products, "trace_coverage": _trace_counts(root),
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
    root = Path(root).resolve()
    task = read_pinned(root / "TASK.json", pin)
    inventory = read_pinned(root / "ALL_FILES.json", task["all_files_sha256"])
    require(task["schema"] == SCHEMA + ".task" and task["status"] == "complete"
            and task["runtime_profile"] == profile and task["protocol_sha256"] == protocol_pin
            and task["source_manifest_sha256"] == protocol["source_manifest_sha256"]
            and task["base_source_manifest_sha256"] == BASE_SOURCE_SHA and task["base_archive_sha256"] == BASE_ARCHIVE_SHA
            and task["environment"] == protocol["runtime_profiles"][profile]["environment"]
            and task["environment_sha256"] == protocol["runtime_profiles"][profile]["environment_sha256"]
            and task["optimizer_updates"] == 0 and task["formal_TRAIN_or_TEST_consumed"] is False
            and task["global_torch_rng_before_sha256"] == task["global_torch_rng_after_sha256"]
            and task["global_RNG_unchanged_owned_streams_consumed"] is True
            and task["logical_task_id"] == identity({"protocol_sha256": protocol_pin, "profile": profile,
                "mode": task["mode"], "ancestor": task["ancestor"]}),
            "Different study, runtime or incomplete scientific task")
    require(inventory["schema"] == SCHEMA + ".inventory", "Wrong full-artifact inventory")
    files = inventory["files"]
    require(not any(PurePosixPath(name).name == "FAILED.json" for name in files), "Failed scientific prefix cannot qualify")
    require({p.relative_to(root).as_posix() for p in root.rglob("*") if p.is_file()}
            == set(files) | {"ALL_FILES.json", "TASK.json"}, "Missing or undeclared collected scientific bytes")
    for name, item in files.items():
        path = regular_file(root, name)
        require(sha(path) == item["sha256"] and path.stat().st_size == item["bytes"], "Collected scientific bytes changed")
    expected = COUNTS if task["mode"] == "ancestor" else {key: 0 for key in COUNTS}
    require(task["counts"] == expected, "Declared task population differs")
    for filename in ("image.png", "audio.wav", "video.apng", "text.txt"):
        require(sum(PurePosixPath(name).name == filename for name in files) == expected["actual_generator_particles"],
                "An actual-media population differs from retained bytes")
    return task


def collect_profile(protocol_path, protocol_pin, profile, tasks, output):
    """Read all exact bytes of five original tasks; no scientific runtime needed.

    tasks contains directory/task_sha256 pairs from independently retained
    execution artifacts. It must include the whole attempted five-task profile;
    the execution owner separately reconciles its official submission ledger.
    """
    protocol = read_protocol(protocol_path, protocol_pin)
    require(profile in protocol["runtime_profiles"] and len(tasks) == 5, "Collect one complete profile only")
    rows = [verify_task(row["directory"], row["task_sha256"], protocol, protocol_pin, profile) for row in tasks]
    expected = {("components", None), *(("ancestor", name) for name in ANCESTORS)}
    require({(row["mode"], row["ancestor"]) for row in rows} == expected
            and len({row["logical_task_id"] for row in rows}) == len(rows)
            and len({row["execution_key"] for row in rows}) == len(rows), "Repeated, absent or substituted task")
    counts = {key: sum(row["counts"][key] for row in rows) for key in COUNTS}
    require(counts == protocol["population"]["per_profile"], "Incomplete profile population")
    root = Path(output).resolve()
    require(all(not root.is_relative_to(Path(row["directory"]).resolve()) for row in tasks),
            "Collection cannot modify an admitted task tree")
    root.mkdir(parents=True, exist_ok=False)
    receipt = {"schema": SCHEMA + ".profile-qualified", "status": "qualified", "runtime_profile": profile,
        "protocol_sha256": protocol_pin, "source_manifest_sha256": protocol["source_manifest_sha256"],
        "environment_sha256": protocol["runtime_profiles"][profile]["environment_sha256"],
        "tasks": tasks, "logical_task_ids": sorted(row["logical_task_id"] for row in rows), "counts": counts,
        "optimizer_updates": 0, "formal_TRAIN_or_TEST_consumed": False,
        "cross_profile_composition_used": False, "training_or_dynamic_controller_benefit_claimed": False,
        "collector_source_sha256": sha(__file__), "collector_executed_generator": False}
    write_json(root / "QUALIFIED.json", receipt)
    return receipt


def main():
    began, cpu = time.perf_counter(), time.process_time()
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--mode", choices=("components", "ancestor"), required=True)
    parser.add_argument("--runtime-profile", choices=("colab", "ai395"), required=True)
    for name in ("protocol", "protocol-sha256", "source-manifest", "base-archive", "base-source-manifest", "ancestor-manifest", "execution-key", "output"):
        parser.add_argument("--" + name, required=True)
    parser.add_argument("--ancestor", choices=ANCESTORS)
    parser.add_argument("--ancestor-root")
    args = parser.parse_args()
    require(bool(args.execution_key.strip()) and ((args.mode == "ancestor" and args.ancestor and args.ancestor_root)
            or (args.mode == "components" and args.ancestor is None)), "Explicit execution/ancestor identity required")
    root = Path(args.output).resolve()
    for immutable in (Path(args.source_manifest).resolve().parent, Path(args.base_source_manifest).resolve().parent,
                      Path(args.ancestor_root).resolve() if args.ancestor_root else Path(args.ancestor_manifest).resolve().parent):
        require(not root.is_relative_to(immutable), "Output cannot modify any sealed input/source tree")
    root.mkdir(parents=True, exist_ok=False)
    claim = {"schema": SCHEMA + ".claim", "mode": args.mode, "ancestor": args.ancestor,
        "runtime_profile": args.runtime_profile, "protocol_sha256": args.protocol_sha256,
        "execution_key": args.execution_key, "automatic_retry": False, "optimizer_updates": 0}
    write_json(root / "CLAIM.json", claim)
    try:
        protocol = read_protocol(args.protocol, args.protocol_sha256)
        verify_source(args.source_manifest, protocol)
        require(sha(args.base_archive) == BASE_ARCHIVE_SHA and Path(args.base_archive).stat().st_size == 279759,
                "Exact original base archive is required")
        require(sha(args.ancestor_manifest) == ANCESTOR_MANIFEST_SHA, "Original four-ancestor manifest changed")
        for key in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS"):
            os.environ[key] = "1"
        sys.dont_write_bytecode = True
        sys.path.insert(0, str(Path(args.base_source_manifest).resolve().parent))
        import torch
        torch.set_num_threads(1); torch.set_num_interop_threads(1); torch.use_deterministic_algorithms(True)
        import harmonic_q_gradient_v1 as q
        from qualify_harmonic_q_v1 import qualify_components
        q.verify_source(args.base_source_manifest, BASE_SOURCE_SHA)
        environment = q.runtime_identity()
        expected = protocol["runtime_profiles"][args.runtime_profile]
        require(environment == expected["environment"] and identity(environment) == expected["environment_sha256"],
                "Exact preregistered runtime mismatch; never substitute a different profile")
        global_rng = torch.get_rng_state().clone()
        write_json(root / "ENVIRONMENT.json", {"environment": environment, "environment_sha256": identity(environment)})
        logical = identity({"protocol_sha256": args.protocol_sha256, "profile": args.runtime_profile,
                            "mode": args.mode, "ancestor": args.ancestor})
        if args.mode == "components":
            qualify_components(root / "COMPONENTS")
            scientific = {"counts": {key: 0 for key in COUNTS}}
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
            "optimizer_updates": 0, "formal_TRAIN_or_TEST_consumed": False,
            "global_torch_rng_before_sha256": q.tensor_digest(global_rng),
            "global_torch_rng_after_sha256": q.tensor_digest(torch.get_rng_state()),
            "global_RNG_unchanged_owned_streams_consumed": True,
            "qualified_gate_requires_all_five_same_profile_tasks": True,
            "cpu_seconds": time.process_time() - cpu, "wall_seconds_before_seal": time.perf_counter() - began}
        pin = _seal_task(root, receipt)
        print(json.dumps({"status": "complete", "logical_task_id": logical, "task_sha256": pin, "counts": receipt["counts"]}))
    except BaseException as exc:
        write_json(root / "FAILED.json", {**claim, "status": "failed", "exception": type(exc).__name__,
            "message": str(exc), "traceback": traceback.format_exc(), "partial_population_admissible": False,
            "failed_prefix_must_be_retained": True, "formal_TRAIN_or_TEST_consumed": False,
            "cpu_seconds": time.process_time() - cpu, "wall_seconds": time.perf_counter() - began})
        raise


if __name__ == "__main__":
    main()
