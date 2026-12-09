"""Build an unexecutable scientific draft; stdlib only, no provider or model."""
import ast
import gzip
import io
import json
from pathlib import Path
import sys
import tarfile

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
DESTINATION = HERE / "actor_training_draft_v2_bundle"
sys.dont_write_bytecode = True
sys.path.insert(0, str(HERE / "source"))
import actor_training_admission_v1 as a
import actor_training_contract_v1 as c


def exact_copy(source, target, pin=None):
    if pin is not None:
        c.require(c.sha(source) == pin, "A fixed input changed before draft assembly")
    target.parent.mkdir(parents=True, exist_ok=True)
    with target.open("xb") as stream:
        stream.write(Path(source).read_bytes())
    c.require(c.sha(source) == c.sha(target), "Draft copy is not byte-exact")


def main():
    DESTINATION.mkdir(exist_ok=False)
    source, inputs = DESTINATION / "source", DESTINATION / "inputs"
    source.mkdir(); inputs.mkdir()
    fixed = ROOT / "dynamic_actor_qualification_candidate/dynamic_actor_qualification_v1_bundle/source"
    import_paths = []
    for name in sorted(a.SOURCE_NAMES):
        original = fixed / name if name in c.DEPENDENCIES else HERE / "source" / name
        exact_copy(original, source / name, c.DEPENDENCIES.get(name))
        tree = ast.parse((source / name).read_bytes())
        for node in ast.walk(tree):
            if isinstance(node, ast.ImportFrom) and node.module and node.module.startswith("experiments."):
                module = ROOT / "temporal_v2_candidate/source" / node.module.replace(".", "/")
                path = module.with_suffix(".py") if module.with_suffix(".py").is_file() else module / "__init__.py"
                c.require(path.is_file(), "A new source import points outside the actual frozen base: " + node.module)
                import_paths.append({"source": name, "module": node.module, "file_sha256": c.sha(path)})
    files = a.inventory(source)
    manifest_path = source / "ACTOR_TRAINING_SOURCE_MANIFEST_V1.json"
    c.write_json(manifest_path, {"schema": c.PROFILE + ".source-manifest", "files": files})
    old_inputs = ROOT / "finite_catalog_native_candidate/finite_catalog_qualification_v1_bundle/inputs"
    for name, pin in a.FIXED_INPUTS.items():
        exact_copy(old_inputs / name, inputs / name, pin)
    qualification = ROOT / "cloud_evidence/dynamic_actor_operations_v1/full_original_collection"
    for name, pin in a.PARENT_QUALIFICATION.items():
        relative = "scientific_files/" + name if name == "SCIENTIFIC_FILES_QUALIFIED.json" else name
        exact_copy(qualification / relative, inputs / "qualification" / name, pin)
    for index in range(2):
        original = ROOT / f"cloud_evidence/dynamic_actor_operations_v1/task-{index:02d}/retained_original_small/raw/scientific_result"
        for name in ("TASK.json", "QUALIFICATION.json"):
            exact_copy(original / name, inputs / f"qualification/task-{index:02d}" / name)
    probe = json.loads((inputs / "KAGGLE_ENVIRONMENT_PROBE.json").read_bytes())
    original_protocol = json.loads((old_inputs.parent / "FINITE_CATALOG_PROTOCOL_V1.json").read_bytes())
    protocol = {"schema": c.PROFILE + ".protocol", "status": "draft_not_sealed_not_executable",
        "scientific": a.scientific_spec(), "resources": a.RESOURCES,
        "runtime_profile": "kaggle-qiqian", "environment": probe["environment"], "environment_sha256": c.ENVIRONMENT_SHA,
        "source_manifest_sha256": c.sha(manifest_path), "source_files": files, "input_files": a.inventory(inputs),
        "base_source_sha256": c.BASE_SOURCE_SHA, "base": original_protocol["base"],
        "ancestor_inputs": [row for row in json.loads((inputs / "CHECKPOINTS.json").read_bytes())["checkpoints"] if row["label"] in c.ANCESTORS],
        "parent_qualification": a.PARENT_QUALIFICATION,
        "population": {"original_update_tasks": 16, "original_readout_tasks": 6, "independent_train_estimates": 32,
            "training_pair_minimum": 32, "training_pair_maximum": 256, "fixed_readout_pairs": 48,
            "all_pair_minimum": 80, "all_pair_maximum": 304, "core_transition_maximum": 1824,
            "media_file_maximum": 2432, "optimizer_updates": 16, "validation_after_all_original_updates_only": True},
        "transport_contract": {"first_updates_use_pinned_public_original_ancestors": True,
            "continuations_use_exact_original_owner_slug_version_1": True,
            "actual_complete_mount_inventory_including_extra_Kaggle_system_files_retained_and_charged": True,
            "registered_original_artifact_bytes_must_all_match": True,
            "controller_admission_and_cohort_receipts_are_exact_pinned_bytes_not_claimed_mounted_files": True,
            "parent_full_outputs_retained_independently_not_recursively_exported": True,
            "first_cold_input_actual_admission_in_original_task_before_neural_not_a_separate_probe": True,
            "input_and_science_share_absolute_480_second_deadline": True,
            "full_failed_prefixes_retained_no_trimming_to_fit_budget": True,
            "first_readonly_collect_max_bytes_explicit": 128*2**20,
            "source_protocol_finalization_does_not_authorize_provider_dispatch": True},
        "claim_boundaries": {"terminal_proper_pair_Phi8_not_positive_flow_recursive_NDU": True,
            "restricted_frozen_generator_actor_family_not_universal_conditional_law_recovery": True,
            "four_changing_theta_steps_not_gradient_variance_replicates": True,
            "same_root_three_vectors_not_three_independent_samples": True,
            "diagnostic_q_mean_not_unbiased_reciprocal_H": True,
            "training_superiority_generalization_or_optimal_physical_budget_claimed": False,
            "finite_PRNG_independence_or_binary64_exact_unbiasedness_claimed": False},
        "executed_at_draft_assembly": {"Torch_imports": 0, "data_constructors": 0, "models": 0, "optimizers": 0, "providers": 0}}
    protocol_path = DESTINATION / "ACTOR_TRAINING_PROTOCOL_V1.json"
    c.write_json(protocol_path, protocol); protocol_sha = c.sha(protocol_path)
    plan = {"schema": c.PROFILE + ".execution-plan", "protocol_sha256": protocol_sha,
            "source_manifest_sha256": c.sha(manifest_path), "tasks": c.task_rows(protocol_sha)}
    c.write_json(DESTINATION / "EXECUTION_PLAN.json", plan)
    (DESTINATION / "README.md").write_text("# Actor SGD 16 + 6 scientific draft\n\nUnsealed and unexecutable. Two ancestors, two gradient arms, four SGD updates per chain; two independent H3/N8 estimates per update. Six fixed eight-pair validation readouts open only after all sixteen original updates are admitted. No local model or provider execution occurred.\n")
    a.verify_source(manifest_path, protocol); a.verify_inputs(inputs, protocol)
    try:
        a.read_protocol(protocol_path, protocol_sha)
    except ValueError as error:
        c.require(str(error) == "Draft protocols cannot execute", "Draft rejected for an unexpected reason")
    else:
        raise AssertionError("Draft execution was not refused")
    archive = HERE / "actor_training_draft_v2.tar.gz"
    with archive.open("xb") as raw, gzip.GzipFile(filename="", mode="wb", fileobj=raw, mtime=0) as zipped, tarfile.open(fileobj=zipped, mode="w") as tar:
        for row in a.inventory(DESTINATION):
            data = (DESTINATION / row["path"]).read_bytes()
            info = tarfile.TarInfo("actor-training-v1/" + row["path"]); info.size = len(data); info.mode = 0o644; info.mtime = 0
            tar.addfile(info, io.BytesIO(data))
    expected = a.inventory(DESTINATION)
    with tarfile.open(archive, "r:gz") as tar:
        members = tar.getmembers()
        c.require(len(members) == len(expected) == 29 and all(member.isfile() for member in members), "Draft archive membership changed")
        for member, row in zip(members, expected, strict=True):
            c.require(member.name == "actor-training-v1/" + row["path"]
                      and tar.extractfile(member).read() == (DESTINATION / row["path"]).read_bytes(), "Draft archive bytes differ")
    c.require("torch" not in sys.modules, "Draft assembly imported Torch")
    result = {"schema": c.PROFILE + ".draft-static-admission", "status": "draft_refuses_execution",
        "source_manifest_sha256": c.sha(manifest_path), "protocol_sha256": protocol_sha,
        "execution_plan_sha256": c.sha(DESTINATION / "EXECUTION_PLAN.json"),
        "archive_sha256": c.sha(archive), "archive_bytes": archive.stat().st_size,
        "archive_regular_members": len(expected), "scientific_sources": len(files), "input_members": len(protocol["input_files"]),
        "actual_base_import_paths_checked": import_paths, "full_source_inputs_tar_bytes_checked": True,
        "draft_execution_refused": True, "Torch_imports": 0, "data_constructor_calls": 0,
        "native_calls": 0, "optimizer_updates": 0, "provider_calls": 0, "files": expected}
    c.write_json(HERE / "DRAFT_BUNDLE_V2_STATIC_ADMISSION.json", result)
    print(json.dumps({key: value for key, value in result.items() if key not in ("files", "actual_base_import_paths_checked")}, sort_keys=True))


if __name__ == "__main__":
    main()
