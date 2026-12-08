"""Reproducible stdlib-only preparation; does not seal or run science."""

import ast
import gzip
import hashlib
import importlib.util
import io
import json
from pathlib import Path
import shutil
import sys
import tarfile


HERE = Path(__file__).resolve().parent
WORKSPACE = Path("/workspace/scratch/88bf4ebef313")
DESTINATION = HERE / "dynamic_actor_qualification_draft_v1_bundle"
ARCHIVE = HERE / "dynamic_actor_qualification_draft_v1.tar.gz"


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def write(path, value):
    Path(path).write_text(json.dumps(value, indent=2, sort_keys=True, allow_nan=False) + "\n")


def copy(source, target, expected=None):
    if expected is not None:
        assert sha(source) == expected
    target.parent.mkdir(parents=True, exist_ok=True)
    with target.open("xb") as stream:
        stream.write(source.read_bytes())
    assert sha(target) == sha(source)


def main():
    spec = importlib.util.spec_from_file_location("draft_contract", HERE / "source/dynamic_actor_qualification_contract_v1.py")
    c = importlib.util.module_from_spec(spec); spec.loader.exec_module(c)
    assert "torch" not in sys.modules
    DESTINATION.mkdir(exist_ok=False)
    for name in c.NEW_MODULES:
        copy(HERE / "source" / name, DESTINATION / "source" / name)
    for name, pin in c.LOCKED_MODULES.items():
        parent = WORKSPACE / ("paired_global_qualification_v1_bundle/source" if name.startswith("paired_global_")
                              else "root_success_gradient_candidate")
        copy(parent / name, DESTINATION / "source" / name, pin)
    source_files = {p.name: sha(p) for p in sorted((DESTINATION / "source").glob("*.py"))}
    for path in (DESTINATION / "source").glob("*.py"):
        ast.parse(path.read_bytes(), filename=str(path))
    source_manifest = DESTINATION / "source/DYNAMIC_ACTOR_SOURCE_MANIFEST_V1.json"
    write(source_manifest, {"schema": c.PROFILE + ".source", "files": source_files})
    parent = WORKSPACE / "paired_global_qualification_v1_bundle"
    for name in ("BASE_SOURCE_MANIFEST.json", "CHECKPOINTS.json", "PUBLIC_SOURCES.json", "KAGGLE_ENVIRONMENT_PROBE.json"):
        copy(parent / "inputs" / name, DESTINATION / "inputs" / name)
    original = WORKSPACE / "cloud_evidence/paired_kaggle_operations_v1/final_collection_original"
    for name, pin in (("QUALIFIED.json", c.QUALIFIED), ("OFFICIAL_ATTEMPTED_LEDGER.json", c.QUALIFIED_LEDGER),
                      ("SCIENTIFIC_FILES_QUALIFIED.json", c.QUALIFIED_SCIENCE)):
        source = original / ("scientific_files" if name.startswith("SCIENTIFIC") else "") / name
        copy(source, DESTINATION / "inputs/qualification" / name, pin)
    previous = json.loads((parent / "PAIRED_GLOBAL_PROTOCOL_V1.json").read_bytes())
    runtime = previous["runtime_profiles"]["kaggle-qiqian"]
    protocol = {"schema": c.PROFILE, "status": "draft_not_authorized_for_scientific_execution",
        "source_files": source_files, "source_manifest_sha256": sha(source_manifest),
        "input_files": c.inventory(DESTINATION / "inputs"), "population": c.population(),
        "runtime": {**runtime, "profile": "kaggle-qiqian"}, "resources": c.RESOURCES,
        "parents": {"base_source_sha256": c.BASE_SOURCE, "base_archive_sha256": c.BASE_ARCHIVE,
            "ancestor_manifest_sha256": c.ANCESTOR_MANIFEST, "qualified_sha256": c.QUALIFIED,
            "qualified_ledger_sha256": c.QUALIFIED_LEDGER, "qualified_science_sha256": c.QUALIFIED_SCIENCE},
        "base": previous["base"], "ancestor_inputs": previous["ancestor_inputs"],
        "data_law": {"role": "QUALIFICATION", "namespace": "hepta-proper-pair-global-20261208-candidate-v1/qualification",
            "cases": c.CASES, "sampling": "iid_uniform_with_replacement_complete_case_at_each_root",
            "complete_data_expectation_inside_single_global_q": True, "target_only_used_for_post_path_offline_scoring": True,
            "public_input_legitimately_contains_declared_observed_target_components": True,
            "target_case_model_probability_or_score_not_used_in_seed_derivation": True},
        "objective": {"X": "(5-k(Y1,T)-k(Y2,T)+k(Y1,Y2))/6_with_full_1071_text_Rao_Blackwellization",
            "q": "E_complete_data_case E_independent_deployment_pair X", "sample_X_bounds": [.5, 1.],
            "population_q_bounds": [2 / 3, 1.], "H": "1/q", "uncapped_original_estimand": "gradient_log_H",
            "capped_common_estimand": "gradient_Phi8(q); Phi8(q)=sum(n=1..8)(1-q)^n/n",
            "relative_log_H_gradient_coefficient_tail_bound": "1/6561", "Phi8_is_a_normalized_recursive_CE": False,
            "external_kernel": previous["objective"]["external_kernel_fixed"],
            "original_success_gradient": "negative_complete_joint_actor_score_of_first_accepted_root_else_whole_zero_at_cap",
            "centered_cycle_gradient": "negative_sum_over_all_completed_roots_(X-2/3)*joint_actor_score",
            "own_excluded_cycle_gradient": "negative_sum_over_all_completed_roots_[(b-a1)*S1+(b-a2)*S2]/6",
            "own_excluded_terms": "a_i=Etext k(Y_i,T), b=Etextpair k(Y1,Y2); S_i=whole_original_path_actor_score",
            "all_three_use_identical_actual_stopped_root_sequence": True,
            "cycle_gradients_can_be_nonzero_when_original_success_gradient_is_zero_at_cap": True,
            "same_root_derivations_are_correlated_and_not_extra_sample_population": True,
            "two_estimates_do_not_measure_variance_or_training_efficiency": True},
        "actor": {"observation": "full_public", "five_content_actions_only": True, "horizon": 3,
            "learned_STOP_or_verification": False, "credits": "fixed_unit_action_credits_not_physical_time",
            "generator_encoder_core_emissions_frozen": True, "critic_unused": True,
            "actor_first_layer_frozen": True, "gradient_parameters": ["actor.2.weight", "actor.2.bias"],
            "new_head_initialization_seed_from_original_loader": 0, "old_trained_actor_weights_transferred": False,
            "old_loader_heads_used_for_branch_actions_false_receipt_preserved_as_original_scope": True,
            "old_trained_actor_quality_claimed": False},
        "qualification_gates": {"same_18_fields_on_each_original_task": True,
            "estimates": list(c.ESTIMATES), "different_owned_seeds_not_same_seed_grad_parity": True,
            "native_joint_autograd_and_stored_per_path_policy_softmax_formula_agree": True,
            "analytic_score_absolute_tolerance": "128*3*float64_epsilon; rtol=0",
            "original_coin_threshold_checked_without_redrawing": True,
            "same_root_gradient_algebra_and_original_success_vector_identity": True,
            "all_source_params_buffers_flags_and_accumulated_None_grads_unchanged": True,
            "global_Torch_RNG_unchanged_owned_streams_correctly_consumed": True,
            "only_original_inference_core_no_grad_log_mass_None": True,
            "all_rejected_root_traces_scores_coins_media_retained": True,
            "native_target_intervention_or_inference_mode_test_claimed": False,
            "accepted_and_cap_cases_reported_as_observed_not_forced": True,
            "no_new_native_ablation_or_replay": True},
        "operational": {"raw_output": "new_task_owned_tmp_tree_outside_immutable_inputs",
            "working_output": "complete_archive_pieces_and_original_manifests_only",
            "official_new_task_internet": True, "immutable_input_urls_lengths_and_SHA_verified_before_science": True,
            "one_ancestor_task_per_provider_job": True, "maximum_concurrent_provider_jobs_across_studies": 2,
            "registered_18_update_diagnostic_has_execution_priority": True,
            "provider_dispatch_is_not_authorized_by_this_bundle": True,
            "failed_unknown_numerical_codec_timeout_or_resource_task_replaced": False,
            "any_noncap_failure_freezes_original_key_and_retains_all_existing_bytes": True,
            "resource_limits_are_actual_admission_gates_not_a_disk_quota_or_wall_time_estimator": True,
            "scientific_files_and_all_original_provider_attempts_are_separate_gates": True,
            "overall_qualified_requires_both_complete_four_task_gates": True},
        "claims_excluded": ["finite_PRNG_mathematical_independence", "binary64_exact_unbiasedness",
            "uniform_native_gradient_moments_from_finite_qualification", "universal_variance_reduction",
            "actor_training_or_generation_quality_gain", "learned_STOP_or_optimal_resource_portfolio",
            "positive_instant_utility_recursive_NDU", "two_estimate_variance_or_optimizer_comparison"],
        "optimizer_updates": 0, "TRAIN_DEV_TEST_opened": False, "automatic_scientific_retry": False,
        "old_UNKNOWN_or_other_study_result_reused": False, "generator_training_or_controller_benefit_claimed": False}
    protocol_path = DESTINATION / "DYNAMIC_ACTOR_PROTOCOL_V1.json"
    write(protocol_path, protocol)
    protocol_pin = sha(protocol_path)
    write(DESTINATION / "EXECUTION_PLAN.json", {"schema": c.PROFILE + ".execution-plan",
        "protocol_sha256": protocol_pin, "source_manifest_sha256": sha(source_manifest), "tasks": c.task_rows(protocol_pin)})
    (DESTINATION / "README.md").write_text(
        "# Dynamic actor / complete-root qualification: unexecuted draft\n\n"
        "Four new ancestor tasks, each with two independent H3/cap8 estimates. No optimizer. "
        "The original root-success sampler is unchanged. Its saved original roots also support "
        "centered-cycle and published own-excluded-baseline cycle gradients; these three vectors "
        "are correlated derivations, not three samples or a variance comparison.\n\n"
        "The seed0 actor heads are newly initialized by the frozen ancestor loader; only generator "
        "weights transfer from the old checkpoints. The old loader receipt is preserved with its "
        "old scope explicitly explained. No old trained-controller performance is claimed.\n\n"
        "Source preparation is not provider authorization. The draft read_protocol gate must refuse "
        "execution. All raw successful and failed prefixes require full retention and a separate "
        "original-provider attempted-ledger admission. Existing 18+8 work is unchanged.\n")
    files = c.inventory(DESTINATION)
    raw = io.BytesIO()
    with gzip.GzipFile(fileobj=raw, mode="wb", mtime=0, filename="") as compressor:
        with tarfile.open(fileobj=compressor, mode="w|", format=tarfile.USTAR_FORMAT) as tar:
            for name in files:
                data = (DESTINATION / name).read_bytes()
                item = tarfile.TarInfo("dynamic-actor-qualification-v1/" + name)
                item.size = len(data); item.mode = 0o644; item.mtime = 0
                tar.addfile(item, io.BytesIO(data))
    with ARCHIVE.open("xb") as stream:
        stream.write(raw.getvalue())
    with tarfile.open(ARCHIVE, "r:gz") as tar:
        members = tar.getmembers()
        assert len(members) == len(files) and all(m.isfile() for m in members)
        for member in members:
            name = member.name.removeprefix("dynamic-actor-qualification-v1/")
            data = tar.extractfile(member).read()
            assert data == (DESTINATION / name).read_bytes()
    spec = importlib.util.spec_from_file_location("bundled_contract", DESTINATION / "source/dynamic_actor_qualification_contract_v1.py")
    actual = importlib.util.module_from_spec(spec); spec.loader.exec_module(actual)
    actual.verify_source(source_manifest, protocol); actual.verify_inputs(DESTINATION / "inputs", protocol)
    seeds = actual.all_stream_seeds()
    refused = False
    try:
        actual.read_protocol(protocol_path, protocol_pin)
    except ValueError as error:
        assert str(error) == "A draft cannot execute or qualify science"
        refused = True
    assert refused and "torch" not in sys.modules
    receipt = {"schema": c.PROFILE + ".draft-preparation", "status": "unexecuted_draft_prepared",
        "source_manifest_sha256": sha(source_manifest), "protocol_sha256": protocol_pin,
        "execution_plan_sha256": sha(DESTINATION / "EXECUTION_PLAN.json"), "archive_sha256": sha(ARCHIVE),
        "archive_bytes": ARCHIVE.stat().st_size, "archive_regular_members": len(files), "files": files,
        "source_set_and_all_archive_bytes_verified": True, "all_original_input_bytes_verified": True,
        "declared_distinct_owned_seeds": len(seeds), "seed_plan_sha256": c.identity(seeds),
        "draft_execution_refused": True, "Torch_imports": 0, "neural_calls": 0, "optimizer_updates": 0,
        "provider_calls": 0, "random_draws": 0}
    write(HERE / "DRAFT_STATIC_ADMISSION.json", receipt)
    print(json.dumps({k: v for k, v in receipt.items() if k != "files"}, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
