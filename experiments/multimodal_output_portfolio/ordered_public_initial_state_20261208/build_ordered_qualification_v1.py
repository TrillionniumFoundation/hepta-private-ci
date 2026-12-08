"""Build a draft or seal reviewed metadata using only exact source files."""

import argparse
import ast
import gzip
import hashlib
import importlib.util
import io
import json
from pathlib import Path
import sys
import tarfile


HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
PREFIX = "ordered-initial-qualification-v1/"


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def write(path, value):
    with Path(path).open("x") as stream:
        json.dump(value, stream, sort_keys=True, indent=2, allow_nan=False); stream.write("\n")


def load(path, name):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec); spec.loader.exec_module(module)
    assert "torch" not in sys.modules
    return module


def copy(source, destination, pin=None):
    if pin is not None:
        assert sha(source) == pin
    destination.parent.mkdir(parents=True, exist_ok=True)
    with destination.open("xb") as stream:
        stream.write(source.read_bytes())
    assert sha(source) == sha(destination)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--seal-reviewed-metadata", action="store_true")
    parser.add_argument("--review", type=Path)
    parser.add_argument("--review-sha256")
    args = parser.parse_args()
    c = load(HERE / "ordered_initial_qualification_contract_v1.py", "ordered_draft_contract")
    draft = HERE / "ordered_initial_qualification_draft_v1_bundle"
    name = "ordered_initial_qualification_v1" if args.seal_reviewed_metadata else "ordered_initial_qualification_draft_v1"
    destination, archive = HERE / (name + "_bundle"), HERE / (name + ".tar.gz")
    if args.seal_reviewed_metadata:
        assert args.review is not None and sha(args.review) == args.review_sha256
        review = json.loads(args.review.read_bytes())
        assert review["status"] == "approved_for_metadata_seal"
        assert review["draft_protocol_sha256"] == sha(draft / "ORDERED_INITIAL_PROTOCOL_V1.json")
        assert review["draft_source_manifest_sha256"] == sha(draft / "source/ORDERED_INITIAL_SOURCE_MANIFEST_V1.json")
    else:
        assert args.review is None and args.review_sha256 is None
    destination.mkdir(exist_ok=False)
    for filename in (*c.LOCKED_MODULES, *c.NEW_MODULES):
        source = (draft / "source" / filename if args.seal_reviewed_metadata else
                  ROOT / "harmonic_propriety_candidate/paired_global_objective_v1.py" if filename == "paired_global_objective_v1.py"
                  else HERE / filename)
        copy(source, destination / "source" / filename, c.LOCKED_MODULES.get(filename))
        ast.parse((destination / "source" / filename).read_bytes())
    source_files = {path.name: sha(path) for path in sorted((destination / "source").glob("*.py"))}
    manifest = destination / "source/ORDERED_INITIAL_SOURCE_MANIFEST_V1.json"
    write(manifest, {"schema": c.PROFILE + ".source", "files": source_files})
    parent = ROOT / "dynamic_actor_qualification_candidate/dynamic_actor_qualification_v1_bundle"
    for filename in ("BASE_SOURCE_MANIFEST.json", "CHECKPOINTS.json", "PUBLIC_SOURCES.json", "KAGGLE_ENVIRONMENT_PROBE.json"):
        copy((draft if args.seal_reviewed_metadata else parent) / "inputs" / filename,
             destination / "inputs" / filename)
    if args.seal_reviewed_metadata:
        protocol = json.loads((draft / "ORDERED_INITIAL_PROTOCOL_V1.json").read_bytes())
        assert protocol["source_files"] == source_files and protocol["source_manifest_sha256"] == sha(manifest)
        protocol["status"] = "sealed_before_scientific_execution"
    else:
        previous = json.loads((parent / "DYNAMIC_ACTOR_PROTOCOL_V1.json").read_bytes())
        protocol = {"schema": c.PROFILE, "status": "draft_not_authorized_for_scientific_execution",
            "source_files": source_files, "source_manifest_sha256": sha(manifest),
            "input_files": c.inventory(destination / "inputs"), "population": c.population(),
            "runtime": previous["runtime"], "resources": c.RESOURCES, "experiment": c.EXPERIMENT,
            "base": previous["base"], "ancestor_inputs": previous["ancestor_inputs"],
            "parents": {"base_source_sha256": c.BASE_SOURCE, "base_archive_sha256": c.BASE_ARCHIVE,
                "ancestor_manifest_sha256": c.ANCESTOR_MANIFEST, "public_sources_sha256": c.PUBLIC_SOURCES},
            "owned_streams": {"profile": c.STREAM_PROFILE,
                "binding": ["profile", "study_seed", "pair_kind", "core_or_emission"],
                "pairs": ["zero_parity", "ordered_witness"], "full_streams": {a: c.streams(a) for a in c.ANCESTORS},
                "same_seed_within_declared_pair_is_intentional": True,
                "data_target_model_parameters_and_score_excluded_from_seeds": True},
            "qualification_gates": {
                "all_four_original_ancestors_and_all_original_files_required": True,
                "only_observed_zero_pair_numeric_and_media_parity_claimed": True,
                "full_input_order_residual_and_context_gradient_reconstruction_checked": True,
                "all_original_public_target_model_trace_rng_and_media_bytes_retained": True,
                "base_parameters_buffers_flags_and_None_gradients_fixed_after_explicit_freeze": True,
                "one_manual_parameter_assignment_is_not_an_optimizer_update": True,
                "complete_context_gradient_is_not_a_full_generation_objective_gradient": True,
                "partial_call_ledgers_never_certify_zero_or_complete_failed_work": True,
                "all_actual_initial_slots_and_adapter_module_calls_observed": True,
                "core_initial_state_count_uses_completed_encodes_and_verified_source_fanout": True,
                "loader_call_count_is_not_an_internal_module_constructor_count": True},
            "operational": {"raw_output": "new_task_owned_tmp_tree_outside_immutable_inputs",
                "private_predecessor_mount_required": False, "official_plan_internet": True,
                "owned_input_and_child_absolute_deadline_seconds": 480,
                "first_readonly_collect_max_bytes": 134217728,
                "all_extra_provider_outputs_and_router_metadata_retained_and_metered": True,
                "over_budget_or_incomplete_export_not_qualified": True,
                "old_failed_or_UNKNOWN_scientific_keys_never_replayed": True,
                "scientific_file_and_original_provider_ledger_gates_separate": True,
                "science_seal_is_not_provider_dispatch": True},
            "claims_excluded": ["all_sequence_sufficient_statistic", "long_context_architecture", "quality_improvement",
                "full_generation_objective_gradient", "trained_adapter", "global_neural_optimum", "full_scale_multimodal_LLM"],
            "optimizer_updates": 0, "TRAIN_DEV_TEST_opened": False, "automatic_scientific_retry": False,
            "old_or_other_study_results_reused": False}
    protocol_path = destination / "ORDERED_INITIAL_PROTOCOL_V1.json"; write(protocol_path, protocol)
    pin = sha(protocol_path)
    write(destination / "EXECUTION_PLAN.json", {"schema": c.PROFILE + ".execution-plan", "protocol_sha256": pin,
        "source_manifest_sha256": sha(manifest), "tasks": c.task_rows(pin)})
    (destination / "README.md").write_text(
        "# Ordered public initial-state interface qualification\n\n"
        + ("Status: sealed scientific metadata; provider envelope admission remains separate.\n\n"
           if args.seal_reviewed_metadata else "Status: unexecuted draft; scientific execution is refused.\n\n")
        + "Four exact ancestors each retain one complete source and run four original fixed-action paths. "
        "A zero adapter is compared with the base under the same innovations. A declared one-weight assignment "
        "then tests two public token orders under a second paired stream. All actual outputs are retained. "
        "An independent analytic context-gradient check covers all adapter weights and bias.\n\n"
        "The base is explicitly frozen. No actor is called and no optimizer runs. The 6 base encodes, 4 adapter "
        "evaluations, 10 slots and 10 core initializations include the wrapper's duplicate initialization. "
        "Each ancestor executes 8 native core transitions and writes 16 actual modality files. Module construction, "
        "validation, hashes, serialization, codec and transport remain actual additional work.\n\n"
        "Same-innovation pairs are qualification comparisons, not independent observations. No sufficient-statistic, "
        "long-context, full training-objective gradient or quality claim follows. All failures, extra provider files, "
        "raw models and complete traces must be retained; old failed or UNKNOWN studies are unchanged.\n")
    files = c.inventory(destination); assert len(files) == 14
    with archive.open("xb") as output:
        with gzip.GzipFile(fileobj=output, mode="wb", mtime=0, filename="") as compressor:
            with tarfile.open(fileobj=compressor, mode="w|", format=tarfile.USTAR_FORMAT) as handle:
                for filename in files:
                    data = (destination / filename).read_bytes(); member = tarfile.TarInfo(PREFIX + filename)
                    member.size = len(data); member.mode = 0o644; member.mtime = 0
                    handle.addfile(member, io.BytesIO(data))
    with tarfile.open(archive, "r:gz") as handle:
        members = handle.getmembers()
        assert len(members) == 14 and all(member.isfile() for member in members)
        assert {member.name for member in members} == {PREFIX + name for name in files}
        assert all(handle.extractfile(member).read() == (destination / member.name.removeprefix(PREFIX)).read_bytes()
                   for member in members)
    bundled = load(destination / "source/ordered_initial_qualification_contract_v1.py", "bundled_ordered_contract")
    bundled.verify_source(manifest, protocol); bundled.verify_inputs(destination / "inputs", protocol)
    if args.seal_reviewed_metadata:
        bundled.read_protocol(protocol_path, pin)
    else:
        try:
            bundled.read_protocol(protocol_path, pin)
        except ValueError as error:
            assert str(error) == "A draft cannot execute or qualify science"
        else:
            raise AssertionError("The draft incorrectly admitted scientific execution")
    assert "torch" not in sys.modules
    receipt = {"schema": c.PROFILE + ".preparation", "status": protocol["status"],
        "protocol_sha256": pin, "source_manifest_sha256": sha(manifest),
        "execution_plan_sha256": sha(destination / "EXECUTION_PLAN.json"),
        "archive_sha256": sha(archive), "archive_bytes": archive.stat().st_size, "archive_regular_members": 14,
        "files": files, "all_source_input_and_archive_bytes_verified": True, "Torch_imports": 0,
        "neural_calls": 0, "data_constructor_calls": 0, "provider_calls": 0, "optimizer_updates": 0,
        "review_sha256": args.review_sha256}
    write(HERE / ("ORDERED_FINAL_SCIENCE_SEAL.json" if args.seal_reviewed_metadata else "ORDERED_DRAFT_STATIC_ADMISSION.json"), receipt)
    print(json.dumps({key: value for key, value in receipt.items() if key != "files"}, sort_keys=True))


if __name__ == "__main__":
    main()
