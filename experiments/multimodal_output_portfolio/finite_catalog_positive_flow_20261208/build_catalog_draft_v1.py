"""Build a reviewable, deliberately non-executable catalog study draft.

Only stdlib source copying, AST parsing, hashes and archive admission occur.
No data constructor, Torch import, random draw, neural call or provider call.
"""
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
WORKSPACE = HERE.parent
DESTINATION = HERE / "finite_catalog_qualification_draft_v1_bundle"
ARCHIVE = HERE / "finite_catalog_qualification_draft_v1.tar.gz"
PREFIX = "finite-catalog-qualification-v1/"


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def write(path, value):
    with Path(path).open("x") as stream:
        json.dump(value, stream, indent=2, sort_keys=True, allow_nan=False); stream.write("\n")


def copy(source, destination, expected=None):
    if expected is not None:
        assert sha(source) == expected
    destination.parent.mkdir(parents=True, exist_ok=True)
    with destination.open("xb") as stream:
        stream.write(source.read_bytes())
    assert sha(destination) == sha(source)


def load_contract(path, name):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec); spec.loader.exec_module(module)
    assert "torch" not in sys.modules
    return module


def main():
    c = load_contract(HERE/"finite_catalog_qualification_contract_v1.py", "candidate_contract")
    DESTINATION.mkdir(exist_ok=False)
    for name in c.NEW_MODULES:
        copy(HERE/name, DESTINATION/"source"/name)
    for name, pin in c.LOCKED_MODULES.items():
        copy(HERE/"source_only_draft_v1/source"/name, DESTINATION/"source"/name, pin)
    source_files = {path.name: sha(path) for path in sorted((DESTINATION/"source").glob("*.py"))}
    for path in (DESTINATION/"source").glob("*.py"):
        ast.parse(path.read_bytes(), filename=str(path))
    source_manifest = DESTINATION/"source/FINITE_CATALOG_SOURCE_MANIFEST_V1.json"
    write(source_manifest, {"schema": c.PROFILE+".source", "files": source_files})
    previous_root = WORKSPACE/"dynamic_actor_qualification_candidate/dynamic_actor_qualification_v1_bundle"
    for name in ("BASE_SOURCE_MANIFEST.json","CHECKPOINTS.json","PUBLIC_SOURCES.json","KAGGLE_ENVIRONMENT_PROBE.json"):
        copy(previous_root/"inputs"/name, DESTINATION/"inputs"/name)
    previous = json.loads((previous_root/"DYNAMIC_ACTOR_PROTOCOL_V1.json").read_bytes())
    proof_names = ("FINITE_CATALOG_CONDITIONAL_ORACLE_AND_NATIVE_CONTRACT.zh-CN.md",
                   "GLOBAL_CATALOG_VIRTUAL_ROOT_TILTED_ACTOR.zh-CN.md")
    protocol = {"schema": c.PROFILE, "status": "draft_not_authorized_for_scientific_execution",
        "source_files": source_files, "source_manifest_sha256": sha(source_manifest),
        "input_files": c.inventory(DESTINATION/"inputs"), "population": c.population(),
        "runtime": previous["runtime"], "resources": c.RESOURCES, "objective": c.OBJECTIVE,
        "constructor_data_law": c.data_law(), "base": previous["base"], "ancestor_inputs": previous["ancestor_inputs"],
        "parents": {"base_source_sha256": c.BASE_SOURCE, "base_archive_sha256": c.BASE_ARCHIVE,
            "ancestor_manifest_sha256": c.ANCESTOR_MANIFEST, "public_sources_sha256": c.PUBLIC_SOURCES},
        "mathematical_documents": {name: sha(WORKSPACE/name) for name in proof_names},
        "catalog": {"complete_cases": c.CASES, "uniform_mass_per_complete_case": "1/240",
            "grouping": "full_actual_typed_public_bytes_including_field_names_dtypes_shapes_masks_order_and_payload",
            "hashes_only_index_candidates_full_bytes_are_compared": True,
            "class_order": "lexicographic_complete_public_bytes_excluding_target_and_member_identity",
            "duplicate_targets_preserve_all_original_case_prior_mass": True,
            "public_class_sampler": "owned_randrange(240)_partitioned_by_original_class_counts; no_private_member_at_root",
            "posterior_target_sampler": "fresh_owned_randrange(class_case_count)_after_complete_leaf_media_generation",
            "additional_neural_calls_during_catalog_creation_and_regrouping": 0,
            "per_case_original_source_constructor_and_tensor_task_calls": 1,
            "native_catalog_inspection": "inspect_catalog reloads all original tensors/typed bytes and exhausts posterior integer positions",
            "pure_file_collector": "full exact member set, bytes and regrouping of original typed public/target strings",
            "actual_collision_mixed_target_and_duplicate_counts_reported_not_presumed": True,
            "actual_public_input_legitimately_contains_declared_observed_target_components": True,
            "real_world_semantic_posterior_claimed": False,
            "legacy_constructor_law_labels_are_not_this_study_objective_definition": True},
        "owned_streams": {"profile": c.NATIVE_PROFILE,
            "binding": ["profile","study_seed","estimate_index","global_call_id","role","public_id_or_empty"],
            "seed_formula": "int(canonical_sorted_compact_JSON_SHA256(binding)[:16],16) modulo 2**63",
            "roles": ["public-class","action","core","emission","posterior-target","coin-leaf",
                      "coin-oracle_failure_stop","coin-outer_race"],
            "global_call_ids": "1..actual_shared_primitives_per_estimate; never_reset_inside_query_or_outer_path",
            "public_class_and_coin_roles_use_empty_public_id": True,
            "private_target_member_catalog_hash_model_value_and_physical_clocks_excluded": True,
            "all_actual_streams_retained_and_unique_within_and_across_eight_estimates": True,
            "seed_collision_is_original_failure_without_reseeding": True,
            "finite_PRNG_mathematical_independence_claimed": False},
        "actor": {"observation": "full_public", "actions": "first_five_original_content_actions_only",
            "horizon": 2, "learned_STOP_verification_or_feedback": False,
            "credits": "fixed_unit_action_credits; original_dt_0.5_and_slot_gain_0.25_unchanged",
            "observed_physical_elapsed_clocks": 0, "actual_cpu_and_wall_cost_recorded_only_in_ledger": True,
            "generator_encoder_core_and_emissions_frozen": True, "critic_unused": True, "first_actor_layer_frozen": True,
            "gradient_parameters": ["actor.2.weight","actor.2.bias"], "new_head_initialization_seed_from_original_loader": 0,
            "old_trained_actor_weights_transferred": False,
            "original_loader_heads_used_false_receipt_preserved_with_prior_scope": True},
        "qualification_gates": {"same_18_fields_for_all_four_original_tasks": True,
            "all_240_cases_rebuilt_and_fully_inspected_once_per_ancestor": True,
            "all_eight_predeclared_global_samples_complete_or_declared_whole_zero_cap": True,
            "ordinary_and_no_grad_entries_use_distinct_estimate_streams_not_same_seed_parity": True,
            "frozen_model_parameters_buffers_flags_and_None_accumulated_grads_unchanged": True,
            "process_global_Torch_RNG_unchanged_owned_streams_fully_retained": True,
            "all_no_grad_native_H_log_mass_is_None_not_a_fabricated_zero_logprobability": True,
            "outer_actor_autograd_equals_saved_independent_softmax_formula_when_observed": True,
            "analytic_score_tolerance": "rtol=0; atol=128*float64_epsilon per native decision",
            "only_returned_live_outer_tokens_contribute_to_negative_score_sum": True,
            "public_root_and_all_inner_or_rejected_edges_have_zero_final_gradient_contribution": True,
            "shared_cap_retains_accepted_prefix_but_whole_final_gradient_is_zero": True,
            "all_query_coin_raw_latent_target_and_canonical_media_files_retained": True,
            "coin_rechecked_from_original_integer_threshold_without_redrawing": True,
            "coverage_gate": "report_observed_outer_autograd_leaf_mixed_posterior_and_cap_per_estimate; never_add_draws",
            "unobserved_branch_or_entry_mode_is_not_claimed_natively_qualified": True,
            "inference_mode_target_intervention_or_same_seed_parity_experiments_claimed": False},
        "operational": {"raw_output": "new_task_owned_tmp_tree_outside_immutable_inputs",
            "working_output": "complete_archive_parts_and_original_metadata_only",
            "official_new_task_internet": True, "official_plan_flag": "--internet",
            "immutable_public_HTTPS_sources_lengths_hashes_and_ancestor_sidecars_checked_before_neural_work": True,
            "private_kernel_source_mount_required": False, "all_extra_provider_outputs_and_router_metadata_retained_and_metered": True,
            "input_preparation_and_child_share_absolute_480_second_deadline": True,
            "input_timeout_enters_full_original_failure_retention": True,
            "same_account_collect_artifacts_fetch_requests_are_serial": True,
            "scientific_population_may_not_be_trimmed_to_meet_export_budget": True,
            "original_key_failure_or_UNKNOWN_is_not_replaced_or_resubmitted": True,
            "over_budget_or_incomplete_export_does_not_count_as_complete_retention": True,
            "two_GiB_storage_limit_is_a_measured_admission_gate_not_enforced_disk_quota": True,
            "scientific_files_and_complete_original_provider_attempted_ledger_are_separate_gates": True,
            "this_draft_or_later_scientific_seal_does_not_itself_authorize_provider_dispatch": True},
        "claims_excluded": ["strictly_proper_distribution_learning", "binary64_exact_unbiasedness",
            "finite_PRNG_independence", "primitive_cap_is_a_scalar_objective_gradient_or_preserves_optimum",
            "native_uniform_second_moment_from_finite_qualification", "two_sample_variance_comparison",
            "actor_or_generator_training_benefit", "learned_STOP", "physical_time_optimal_output_portfolio",
            "natural_language_or_real_world_posterior", "unobserved_branch_coverage"],
        "optimizer_updates": 0, "TRAIN_DEV_TEST_opened": False, "automatic_scientific_retry": False,
        "old_or_other_study_results_reused": False, "generator_training_or_controller_benefit_claimed": False}
    protocol_path = DESTINATION/"FINITE_CATALOG_PROTOCOL_V1.json"; write(protocol_path,protocol)
    protocol_pin = sha(protocol_path)
    plan = {"schema": c.PROFILE+".execution-plan", "protocol_sha256": protocol_pin,
        "source_manifest_sha256": sha(source_manifest), "tasks": c.task_rows(protocol_pin)}
    write(DESTINATION/"EXECUTION_PLAN.json",plan)
    (DESTINATION/"README.md").write_text(
        "# Finite catalog / positive-flow native qualification: unexecuted draft\n\n"
        "Four original public ancestors each construct all 240 frozen cases and take exactly two independent "
        "H2 samples with one shared R64 primitive budget. The second estimate starts in no-grad mode with "
        "a different predeclared stream identity; it is not a same-seed replay. All model values stay fixed, "
        "only the last actor layer has a diagnostic gradient, and optimizer updates are zero.\n\n"
        "A virtual data root has i=0, beta=1. Content nodes have i=0.5, beta=0.5; actual canonical terminal "
        "utility is G=1+k(Y,T), with a fresh target conditional on complete actual public input bytes at "
        "every leaf. This is a preference-control interface, not a strictly proper learning objective.\n\n"
        "Every rejected public root, inner query, outer proposal, canonical media file and coin is retained. "
        "The general primitive cap returns a whole zero gradient; it does not inherit the separate "
        "fixed-terminal complete-root cap's common scaling or preserved-optimum result. Catalog mixed "
        "posteriors, leaf/autograd coverage and cap occurrences are reported as observed, never filled by "
        "extra draws. Primitive counts are not FLOPs or elapsed time.\n\n"
        "This draft cannot execute. A later science seal still needs a separately reviewed provider envelope, "
        "complete original-byte retention and original-provider attempted-ledger admission. Existing studies "
        "and failed/UNKNOWN tasks are unchanged. No old result qualifies this new population.\n")
    files = c.inventory(DESTINATION)
    buffer = io.BytesIO()
    with gzip.GzipFile(fileobj=buffer,mode="wb",mtime=0,filename="") as compressor:
        with tarfile.open(fileobj=compressor,mode="w|",format=tarfile.USTAR_FORMAT) as archive:
            for name in files:
                data = (DESTINATION/name).read_bytes(); member = tarfile.TarInfo(PREFIX+name)
                member.size = len(data); member.mode = 0o644; member.mtime = 0
                archive.addfile(member,io.BytesIO(data))
    with ARCHIVE.open("xb") as stream:
        stream.write(buffer.getvalue())
    with tarfile.open(ARCHIVE,"r:gz") as archive:
        members = archive.getmembers()
        assert len(members) == len(files) and all(member.isfile() for member in members)
        assert {member.name for member in members} == {PREFIX+name for name in files}
        assert all(archive.extractfile(member).read() == (DESTINATION/member.name.removeprefix(PREFIX)).read_bytes() for member in members)
    actual = load_contract(DESTINATION/"source/finite_catalog_qualification_contract_v1.py", "bundled_catalog_contract")
    actual.verify_source(source_manifest,protocol); actual.verify_inputs(DESTINATION/"inputs",protocol)
    try:
        actual.read_protocol(protocol_path,protocol_pin)
    except ValueError as error:
        assert str(error) == "A draft cannot execute or qualify science"
    else:
        raise AssertionError("Draft unexpectedly admitted scientific execution")
    assert "torch" not in sys.modules
    receipt = {"schema": c.PROFILE+".draft-preparation", "status": "unexecuted_draft_prepared",
        "source_manifest_sha256": sha(source_manifest), "protocol_sha256": protocol_pin,
        "execution_plan_sha256": sha(DESTINATION/"EXECUTION_PLAN.json"), "archive_sha256": sha(ARCHIVE),
        "archive_bytes": ARCHIVE.stat().st_size, "archive_regular_members": len(files), "files": files,
        "source_set_all_original_inputs_and_all_archive_bytes_verified": True, "draft_execution_refused": True,
        "data_constructor_calls": 0, "Torch_imports": 0, "neural_calls": 0, "random_draws": 0,
        "provider_calls": 0, "optimizer_updates": 0}
    write(HERE/"CATALOG_DRAFT_STATIC_ADMISSION.json",receipt)
    print(json.dumps({key:value for key,value in receipt.items() if key != "files"},indent=2,sort_keys=True))


if __name__ == "__main__":
    main()
