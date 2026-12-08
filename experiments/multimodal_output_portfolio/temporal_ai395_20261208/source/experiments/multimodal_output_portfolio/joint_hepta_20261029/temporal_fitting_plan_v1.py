"""New, exploratory temporal proper-kernel study; no old protocol is changed.

Every optimizer update owns one source and all fifteen public-input masks.
The two H1 conditions have identical first 24 cases and random streams. H3
and H1/U72 match core-transition counts, not optimizer or decoder work.
"""

import hashlib
import json

from .sampled_training_plan_v3 import ANCESTORS, ANCESTOR_MANIFEST_SHA256


SCHEMA = "hepta.temporal-proper-kernel-study.log-complement.ai395.v3"
# These identities reproduce the already frozen data, stream ownership and
# ordering. Scientific execution/receipt identities use the distinct SCHEMA.
DATA_IDENTITY_SCHEMA = "hepta.temporal-proper-kernel-study.v1"
NAMESPACE = "hepta-temporal-kernel-fitting-20261208-456586-v1"
PARENT_TEMPORAL_SOURCE_SHA256 = (
    "584493e73331fd028c8a2568abacf56116d66be0b7c68d02f372cb8aae3b6145"
)
LOGMASS_KERNEL_SHA256 = (
    "2c66c672ca9713374d89b55c4035adb8fc5a465038c7ea14cc427a02be99fbc6"
)
EXPECTED_RUNTIME_SHA256 = (
    "1dcb833f115382452fa9c9734ce914929486cd5021777a8b95ef23a34c11fd1a"
)
EXPECTED_RUNTIME = {
    "byteorder": "little",
    "cpu_capability": "AVX512",
    "default_device": "cpu",
    "default_dtype": "torch.float32",
    "deterministic_algorithms": True,
    "device": "cpu",
    "machine": "x86_64",
    "matmul_precision": "highest",
    "model_precision": "float64",
    "numpy": "2.5.2",
    "pillow": "12.3.0",
    "platform": "Linux-7.0.0-38-generic-x86_64-with-glibc2.43",
    "python": "3.14.4",
    "python_implementation": "CPython",
    "torch": "2.13.0+rocm10.0.0",
    "torch_build_sha256": "6b5e07508ec4df235b24edf0f386e2bcd6a953e04d9604472b17658c598ae48d",
    "torch_interop_threads": 1,
    "torch_threads": 1,
}
INHERITED_SOURCE_SHA256 = (
    "36303c54bf4b34043eabc877824888a3eaa782f99029343a67dddba1e9aa2cb9"
)
REPLICATES = (2026120801, 2026120802)
QUALIFICATION_REPLICATE = 2026120899
BOOTSTRAP_SEED = 2026120803
BOOTSTRAP_REPLICATES = 2000
CONDITIONS = ("H1-U24", "H3-U24", "H1-U72")
CONDITION_SPEC = {
    "H1-U24": {"horizon": 1, "updates": 24},
    "H3-U24": {"horizon": 3, "updates": 24},
    "H1-U72": {"horizon": 1, "updates": 72},
}
ARM = "kernel_cv_k4"
TRAIN_SOURCES = 24
TEST_SOURCES = 16
SUBSETS = tuple(range(1, 16))
PARTICLES = 4
EVALUATION_HORIZONS = (1, 3)
LOG_PARTICLE_COUNTS = (1, 4)
CORE_STEP_DT = 0.5
TEST_SOURCE_BLOCKS = tuple(
    tuple(range(start, start + 4)) for start in range(0, TEST_SOURCES, 4)
)
MAX_CHUNK_UPDATES = 24


def identity(value):
    return hashlib.sha256(
        json.dumps(
            value, sort_keys=True, separators=(",", ":"), allow_nan=False
        ).encode()
    ).hexdigest()


def role_namespace(role):
    if role not in ("TRAIN", "TEST", "QUALIFICATION_TRAIN", "QUALIFICATION_TEST"):
        raise ValueError("Unknown or overlapping temporal-study role")
    return NAMESPACE + "/" + role.lower().replace("_", "/")


def _integer(value, allowed, name):
    if type(value) is not int or value not in allowed:
        raise ValueError(name + " is outside the declared population")


def specification(condition):
    if condition not in CONDITIONS:
        raise ValueError("Unknown temporal training condition")
    return dict(CONDITION_SPEC[condition])


def run_id(ancestor, condition, replicate):
    if ancestor not in dict(ANCESTORS):
        raise ValueError("Unknown original ancestor")
    specification(condition)
    _integer(replicate, REPLICATES, "Training replicate")
    return ancestor + "--r" + str(replicate) + "--" + condition.lower()


def all_runs():
    rows = [
        {
            "ancestor": ancestor,
            "condition": condition,
            "replicate": replicate,
            "run_id": run_id(ancestor, condition, replicate),
            **specification(condition),
        }
        for ancestor, _ in ANCESTORS
        for replicate in REPLICATES
        for condition in CONDITIONS
    ]
    return tuple(
        sorted(
            rows,
            key=lambda row: (
                identity([DATA_IDENTITY_SCHEMA, "run-order", row["run_id"]]),
                row["run_id"],
            ),
        )
    )


def model_entries():
    initial = [
        {
            "model_id": ancestor + "--initial",
            "ancestor": ancestor,
            "kind": "initial",
            "condition": None,
            "replicate": None,
            "completed_updates": 0,
        }
        for ancestor, _ in ANCESTORS
    ]
    trained = [
        {
            "model_id": row["run_id"],
            "ancestor": row["ancestor"],
            "kind": "trained",
            "condition": row["condition"],
            "replicate": row["replicate"],
            "completed_updates": row["updates"],
        }
        for row in all_runs()
    ]
    return tuple(initial + trained)


def owned_seed(role, *parts):
    # One declared stream per particle/role. Distinctness is checked over the
    # entire finite population; hash-derived streams do not prove PRNG iid.
    return int(identity([DATA_IDENTITY_SCHEMA, NAMESPACE, role, *parts])[:16], 16) % (
        2**63
    )


def source_order(replicate):
    _integer(replicate, REPLICATES, "Training replicate")
    return tuple(
        sorted(
            range(TRAIN_SOURCES),
            key=lambda source: (
                identity([DATA_IDENTITY_SCHEMA, "source-order", replicate, source]),
                source,
            ),
        )
    )


def training_cases(update, condition, replicate, *, qualification=False):
    if type(qualification) is not bool:
        raise ValueError("Qualification flag must be Boolean")
    spec = specification(condition)
    if qualification:
        if (
            condition not in ("H1-U24", "H3-U24")
            or replicate != QUALIFICATION_REPLICATE
        ):
            raise ValueError("Qualification has exactly one new seed and H1/H3 cohorts")
        # Original-ancestor qualification owns update 0. The component fixture
        # additionally owns update 1 to compare a nonempty-Adam cold continuation.
        _integer(update, range(2), "Qualification update")
        role, source_id = "QUALIFICATION_TRAIN", 0
    else:
        _integer(replicate, REPLICATES, "Training replicate")
        _integer(update, range(spec["updates"]), "Training update")
        role, source_id = "TRAIN", source_order(replicate)[update % TRAIN_SOURCES]
    subsets = sorted(
        SUBSETS,
        key=lambda mask: (
            identity(
                [DATA_IDENTITY_SCHEMA, role, "mask-order", replicate, update, mask]
            ),
            mask,
        ),
    )
    # Condition/model/horizon are deliberately absent from seed keys. Repeated
    # passes use a different update index and hence new owned streams.
    return tuple(
        {
            "namespace": role_namespace(role),
            "source_id": source_id,
            "subset": subset,
            "seeds": [
                owned_seed(role, replicate, update, source_id, subset, p, "core")
                for p in range(PARTICLES)
            ],
            "emission_seeds": [
                owned_seed(role, replicate, update, source_id, subset, p, "emission")
                for p in range(PARTICLES)
            ],
            "schedule": ["shared"] * spec["horizon"],
            "core_step_dt": CORE_STEP_DT,
            "update": update,
            "replicate": replicate,
            "source_pass": update // TRAIN_SOURCES,
            "arm": ARM,
        }
        for subset in subsets
    )


def evaluation_case(source_id, subset, horizon, *, qualification=False):
    if type(qualification) is not bool:
        raise ValueError("Qualification flag must be Boolean")
    _integer(
        source_id, range(1 if qualification else TEST_SOURCES), "Evaluation source"
    )
    _integer(subset, SUBSETS, "Public-input subset")
    _integer(horizon, EVALUATION_HORIZONS, "Forward horizon")
    role = "QUALIFICATION_TEST" if qualification else "TEST"
    return {
        "namespace": role_namespace(role),
        "source_id": source_id,
        "subset": subset,
        "schedule": ["shared"] * horizon,
        "horizon": horizon,
        "core_step_dt": CORE_STEP_DT,
        "core_seeds": [
            owned_seed(role, source_id, subset, p, "core") for p in range(PARTICLES)
        ],
        "emission_seeds": [
            owned_seed(role, source_id, subset, p, "emission") for p in range(PARTICLES)
        ],
    }


def evaluation_cases(horizon, source_block, *, qualification=False):
    if qualification:
        _integer(source_block, (0,), "Qualification source block")
        sources = (0,)
    else:
        _integer(source_block, range(len(TEST_SOURCE_BLOCKS)), "TEST source block")
        sources = TEST_SOURCE_BLOCKS[source_block]
    return tuple(
        evaluation_case(source, subset, horizon, qualification=qualification)
        for source in sources
        for subset in SUBSETS
    )


def checkpoint_updates(condition):
    return tuple(range(0, specification(condition)["updates"] + 1, 24))


def validate_chunk(condition, start, stop):
    spec = specification(condition)
    if (
        type(start) is not int
        or type(stop) is not int
        or not 0 <= start < stop <= spec["updates"]
        or stop - start > MAX_CHUNK_UPDATES
    ):
        raise ValueError(
            "A training chunk must be a nonempty declared prefix extension of at most 24 whole updates"
        )
    return tuple(range(start, stop))


def population_check():
    """Pure finite-design validation; no model, data, TEST outcomes or RNG draws."""
    streams = []
    for replicate in REPLICATES:
        for update in range(72):
            cases = training_cases(update, "H1-U72", replicate)
            streams.extend(
                seed
                for case in cases
                for key in ("seeds", "emission_seeds")
                for seed in case[key]
            )
            if update < 24:
                if cases != training_cases(update, "H1-U24", replicate):
                    raise AssertionError("H1 prefix ceased to be fully paired")
                other = training_cases(update, "H3-U24", replicate)
                for left, right in zip(cases, other, strict=True):
                    if {k: v for k, v in left.items() if k != "schedule"} != {
                        k: v for k, v in right.items() if k != "schedule"
                    }:
                        raise AssertionError("H3 public task/noise ownership differs")
    for source in range(TEST_SOURCES):
        for subset in SUBSETS:
            case = evaluation_case(source, subset, 1)
            streams.extend(
                case[key][p]
                for key in ("core_seeds", "emission_seeds")
                for p in range(PARTICLES)
            )
    for update in range(2):
        for case in training_cases(
            update, "H1-U24", QUALIFICATION_REPLICATE, qualification=True
        ):
            streams.extend(
                seed for key in ("seeds", "emission_seeds") for seed in case[key]
            )
    for case in evaluation_cases(1, 0, qualification=True):
        streams.extend(
            seed for key in ("core_seeds", "emission_seeds") for seed in case[key]
        )
    if len(streams) != len(set(streams)):
        raise AssertionError("Unintended collision between distinct owned streams")
    counts = {
        "training_runs": 24,
        "optimizer_updates": 960,
        "training_conditional_tasks": 14400,
        "training_latent_particle_paths": 57600,
        "training_core_transitions": 80640,
        "unique_TRAIN_sources": 24,
        "unique_TRAIN_conditional_tasks": 360,
        "evaluation_models": 28,
        "evaluation_forward_schedules": 2,
        "TEST_underlying_sources": 16,
        "TEST_conditional_tasks": 13440,
        "TEST_latent_particle_paths": 53760,
        "TEST_core_transitions": 107520,
        "TEST_actual_four_modal_bundles": 53760,
        "TEST_actual_media_files": 215040,
        "formal_evaluation_logical_shards": 224,
    }
    runs = all_runs()
    if (
        len(runs) != counts["training_runs"]
        or sum(row["updates"] for row in runs) != counts["optimizer_updates"]
    ):
        raise AssertionError("Training run population count changed")
    if (
        sum(row["updates"] * len(SUBSETS) * PARTICLES * row["horizon"] for row in runs)
        != counts["training_core_transitions"]
    ):
        raise AssertionError("Training core-transition count changed")
    return counts


def protocol():
    return {
        "schema": SCHEMA,
        "execution_environment_amendment": {
            "parent_kaggle_v2_source_manifest_sha256": "88a34c7a19a33822247e8279d18f667c84107774d0892f962fde89951ef5c433",
            "parent_kaggle_v2_protocol_payload_sha256": "2fc732f3f0f2fe08a10a7a1aa7ca325eb0c5172d877a3f84adcc3f3d812a5468",
            "actual_ai395_environment_probe_file_sha256": "785a05c26eb8a472d0624e7c36da9a8bd3ecc9e8823a8c9bfa7d4c0076f2e9c6",
            "reason": "original_provider_identity_recovery_denied; independent_complete_runtime_cohort",
            "original_Kaggle_and_Colab_unknown_effects_preserved": True,
            "original_Kaggle_source_protocol_claims_unmodified": True,
            "old_qualifications_endpoints_or_TEST_not_admissible": True,
            "all_56_component_test_source_bytes_unchanged": True,
            "generator_kernel_objective_optimizer_and_data_fields_unchanged": True,
            "new_complete_5part_qualification_24runs_224TESTshards_required": True,
            "new_candidate_scientific_calls_before_seal": 0,
        },
        "namespace": NAMESPACE,
        "data_identity_schema": DATA_IDENTITY_SCHEMA,
        "numerical_amendment": {
            "parent_temporal_source_sha256": PARENT_TEMPORAL_SOURCE_SHA256,
            "kernel_file_sha256": LOGMASS_KERNEL_SHA256,
            "kernel_profile": "hepta.sampled-interval-end-reset.implicit-gradient.log-complement.research.v4",
            "extension": "S_binary64_equals_1_and_0_lt_F_le_2_power_minus54_only",
            "survivor_log_mass": "log1p(-exp(log(F))); complete_original_global_H_score_retained",
            "old_accepted_arithmetic_and_forward_bridge_law_preserved": True,
            "all_tail_stability_or_roundoff_certificate_claimed": False,
            "source_admission": "explicit_reviewed_overlay_over_byte_pinned_parent_manifests",
            "complete_new_24_runs_required": True,
            "old_23_endpoints_not_admissible": True,
            "old_failure_and_completed_population_preserved_separately": True,
            "original_data_seeds_order_and_H1_prefix_pairing_preserved": True,
            "formal_TEST_opened_before_amendment": False,
        },
        "status": "new_exploratory_study_designed_after_old_DEV; not_new_confirmatory_evidence",
        "inherited_source_manifest_sha256": INHERITED_SOURCE_SHA256,
        "sealed_parent_source_and_protocol_trees_modified": False,
        "new_execution_source_contains_explicit_reviewed_overlay": True,
        "ancestor_manifest_sha256": ANCESTOR_MANIFEST_SHA256,
        "ancestors": [{"label": label, "file_sha256": pin} for label, pin in ANCESTORS],
        "runs": list(all_runs()),
        "models": list(model_entries()),
        "data_roles": {
            role: role_namespace(role)
            for role in ("TRAIN", "TEST", "QUALIFICATION_TRAIN", "QUALIFICATION_TEST")
        },
        "training_replicates": list(REPLICATES),
        "conditions": {name: dict(spec) for name, spec in CONDITION_SPEC.items()},
        "unique_TRAIN_sources": list(range(TRAIN_SOURCES)),
        "subsets": list(SUBSETS),
        "training_order": {str(seed): list(source_order(seed)) for seed in REPLICATES},
        "training_case_pins": {
            row["run_id"]: identity(
                [
                    case
                    for update in range(row["updates"])
                    for case in training_cases(
                        update, row["condition"], row["replicate"]
                    )
                ]
            )
            for row in all_runs()
        },
        "initialization": "original_generator_only_import; heads_seed_0; actors_and_both_critics_frozen",
        "numerical_profile": {
            "device": "cpu",
            "model_precision": "float64",
            "torch_threads": 1,
            "torch_interop_threads": 1,
            "default_dtype": "float32",
            "deterministic_algorithms": True,
            "same_exact_qualified_source_and_runtime_for_all_endpoints": True,
            "expected_runtime": dict(EXPECTED_RUNTIME),
            "expected_runtime_payload_sha256": EXPECTED_RUNTIME_SHA256,
            "provider": "heptaruntime_ai395",
            "same_18_field_environment_on_three_independent_hosts_allowed": False,
            "only_prequalified_ai395_host_in_this_cohort": True,
            "runtime_equality_asserted_at_every_logical_task": True,
            "Colab_Kaggle_or_ROG_numerical_environment_mixing_permitted": False,
            "physical_cross_host_timing_equality_claimed": False,
            "read_only_collection_runtime_may_differ": True,
            "read_only_collection_cannot_execute_generator_or_optimizer": True,
        },
        "observable_profile": "hepta.four-modal-observable.lossless-apng.v3",
        "data_profile": "hepta.conditional-mechanism.integer-observable.v4",
        "schedule": {
            "actions": "shared_only",
            "horizons": [1, 3],
            "core_step_dt": CORE_STEP_DT,
            "total_forward_time_H1": 0.5,
            "total_forward_time_H3": 1.5,
            "same_dt_not_same_total_process_time": True,
            "first_transition_RNG_pairing_does_not_imply_equal_later_states_after_training": True,
        },
        "objective": {
            "arm": ARM,
            "particles": PARTICLES,
            "meaning": "maximize_proper_canonical_joint_kernel_U_score; exact_text_RB; complete_pathwise_global_H_and_raw_emission_terms",
            "kernel_bandwidths": [0.1, 0.3, 1.0],
            "fixed_emission_sigma": 0.035,
            "gradient_of_discretized_PRNG_or_exact_natural_semantics_claimed": False,
            "no_straight_through_or_global_H_omission": True,
            "numeric_surrogate_not_reported_as_canonical_objective": True,
        },
        "optimizer": {
            "name": "Adam",
            "lr": 0.001,
            "betas": [0.9, 0.999],
            "eps": 1e-8,
            "weight_decay": 0.0,
            "generator_global_l2_clip": 5.0,
            "one_step_after_mean_over_all_15_masks": True,
            "all_masks_at_same_parameters": True,
            "actual_None_gradients_preserved_and_Adam_skips_unused_parameters": True,
            "exact_zero_tensor_gradients_remain_tensor_gradients": True,
            "clipping_bias_explicit": True,
        },
        "pairing": {
            "H1_U24_vs_H1_U72_first_24_updates": "exact_public_cases_owned_noise_optimizer_and_initialization",
            "H1_U72_later_passes": "same_24_sources_new_owned_noise_by_update_index",
            "H3_U24_vs_H1_U72": "equal_core_transition_count_only; optimizer_decoder_and_CPU_work_differ",
            "no_iid_guarantee_from_hash_seeds": True,
        },
        "checkpoints": {
            condition: list(checkpoint_updates(condition)) for condition in CONDITIONS
        },
        "continuation": {
            "maximum_updates_per_task": MAX_CHUNK_UPDATES,
            "additional_chunk_boundary_checkpoints_allowed": True,
            "all_model_buffers_flags_optimizer_history_owned_randomness_and_runtime_bound": True,
            "exact_completed_predecessor_receipt_and_checkpoint_required": True,
            "failure_or_partial_update_is_not_a_normal_continuation_point": True,
            "operational_partition_may_use_qualification_timing_but_not_outcomes": True,
            "timeout_does_not_authorize_drop_repeat_resample_or_reduced_population": True,
        },
        "operational_grouping": {
            "provider": "heptaruntime_ai395",
            "provider_job_maximum_wall_seconds": 600,
            "provider_job_maximum_retained_artifact_bytes": 128 * 1024 * 1024,
            "provider_job_maximum_retained_artifact_count": 32,
            "provider_source_maximum_bytes": 2 * 1024 * 1024,
            "artifact_caps_mean_complete_compressed_export_payload_only": True,
            "task_owned_raw_and_verified_local_copies_not_double_counted_as_export": True,
            "per_logical_task_local_raw_archives_and_copies_budget_bytes": 2
            * 1024
            * 1024
            * 1024,
            "minimum_free_local_disk_bytes_before_dispatch": 8 * 1024 * 1024 * 1024,
            "disk_headroom_covers_two_tasks_plus_4GiB_reserve": True,
            "disk_or_export_limit_cannot_authorize_partial_artifact_retention": True,
            "official_host": "ai395",
            "executable": "/home/qq/.venvs/rocm10/bin/python",
            "fresh_python_no_bytecode_each_logical_task": True,
            "nice": 10,
            "cpu_quota_percent": 100,
            "memory_max_bytes": 2 * 1024 * 1024 * 1024,
            "maximum_concurrent_scientific_tasks": 2,
            "concurrency_requires_current_owner_resource_admission": True,
            "GPU_used": False,
            "unknown_effect_may_not_be_retried_under_new_key": True,
            "independent_logical_shards_may_run_sequentially_in_one_provider_job": True,
            "same_run_complete_predecessor_chunks_may_run_sequentially_in_one_provider_job": True,
            "same_run_next_chunk_requires_full_completed_predecessor_admission": True,
            "any_failed_or_partial_chunk_stops_its_run_chain": True,
            "H1_U24_and_H1_U72_remain_independently_initialized_logical_runs": True,
            "all_18_runtime_fields_asserted_for_each_logical_shard": True,
            "each_logical_shard_requires_separate_identity_claim_receipt_and_archive": True,
            "all_failed_and_partial_logical_shards_must_be_retained": True,
            "transport_requires_official_task_owned_inputs_and_complete_byte_attestation": True,
            "allowed_cross_job_transport": [
                "task_owned_local_files_after_complete_hash_and_size_verification",
            ],
            "cross_job_transport_must_pass_actual_probe_before_formal_use": True,
            "logical_population_and_source_protocol_pins_cannot_change_with_grouping": True,
            "no_continuation_from_failed_or_partial_prefix": True,
            "partition_may_depend_on_qualification_timing_not_scientific_outcomes": True,
            "provider_limits_do_not_authorize_missing_scientific_artifacts": True,
        },
        "qualification": {
            "logical_shards": "one_component_test_shard_plus_four_original_ancestor_shards",
            "each_ancestor": "H1_and_H3_one_complete_15_mask_K4_update; checkpoints_0_1_strict_restore; each_horizon_15mask_K4_actual_evaluation",
            "training_tasks": 120,
            "training_particle_paths": 480,
            "training_core_transitions": 960,
            "evaluation_tasks": 120,
            "evaluation_particle_paths": 480,
            "evaluation_core_transitions": 960,
            "evaluation_media_files": 1920,
            "all_five_shards_same_exact_source_and_runtime_required": True,
            "old_qualification_not_inherited": True,
            "original_temporal_component_tests": 52,
            "new_kernel_integration_component_tests": 4,
            "known_failed_TRAIN_case_regression_per_ancestor": True,
            "regression_original_train_data_read": True,
            "regression_TEST_opened": False,
            "regression_optimizer_updates": 0,
            "regression_objective_particle_paths": 16,
            "regression_trace_replay_particle_paths": 16,
            "regression_objective_core_transitions": 48,
            "regression_trace_replay_core_transitions": 48,
            "regression_actual_media_files": 64,
        },
        "evaluation": {
            "role": "fresh_TEST",
            "all_training_decisions_complete_before_TEST": True,
            "source_ids": list(range(TEST_SOURCES)),
            "subsets": list(SUBSETS),
            "horizons": list(EVALUATION_HORIZONS),
            "particles_and_actual_deliveries_per_task": PARTICLES,
            "source_blocks": [list(block) for block in TEST_SOURCE_BLOCKS],
            "all_24_final_and_4_initial_models_both_forward_schedules": True,
            "checkpoint_selection": False,
            "TEST_tuning_or_optimizer_updates": False,
            "primary_metric": "proper_joint_kernel_U_statistic_K4; larger_is_better",
            "primary_contrasts": [
                "H3-U24_minus_H1-U24",
                "H3-U24_minus_H1-U72",
                "H1-U72_minus_H1-U24",
            ],
            "contrast_pairing": "within_original_ancestor_training_replicate_and_fixed_evaluation_horizon",
            "secondary_contrast": "each_trained_condition_minus_its_initial_ancestor_at_same_forward_horizon",
            "other_metrics": [
                "proper_text_Brier_U",
                "known_law_text_L2_calibration_U_where_defined",
                "actual_integer_media_reconstruction",
                "actual_text_accuracy",
                "outside_task_text_mass",
                "finite_K1_K4_log_emission_diagnostics_not_exact_marginal_likelihood",
            ],
            "aggregation": "equal_15_masks_within_source_then_equal_16_underlying_sources; no_success_selection",
            "undefined_known_law_cells": "predeclared_structural_undefined_only; retain_None_and_denominator",
            "negative_U_estimates_retained": True,
            "bootstrap": {
                "seed": BOOTSTRAP_SEED,
                "replicates": BOOTSTRAP_REPLICATES,
                "unit": "16_source_clusters_paired_over_all_models_masks_and_both_forward_schedules",
                "separate_training_replicates": True,
                "nominal_conditional_only": True,
                "multiplicity_or_retraining_distribution_coverage": False,
            },
        },
        "counts": population_check(),
        "retention": {
            "training": "every_case_target_canonical_particle_arrays_receipts; per_update_raw_core_gradients_None_preserved; full_checkpoints",
            "evaluation": "every_four_file_bundle_target_particle_arrays_core_transitions_and_per_case_receipt",
            "cost": "actual_task_latent_core_step_update_media_counts_and_CPU_wall_time; no_equal_compute_claim",
            "parameters": "per_update_temporal_raw_gradient_norms_and_actual_raw_softplus_parameter_deltas; no_causal_claim",
        },
        "failure_rule": "retain_complete_plan_attempted_prefix_and_failed_state; stop_failed_run; no_drop_resample_or_success_only_aggregate",
        "scope": {
            "delivery_NDU_training": False,
            "natural_language_or_open_domain_semantics": False,
            "global_neural_optimum_or_full_FBSDE_solution": False,
            "purpose": "learnability_and_conditional_joint_law_fit_of_H1_vs_H3_registered_discrete_Hepta_core",
        },
    }
