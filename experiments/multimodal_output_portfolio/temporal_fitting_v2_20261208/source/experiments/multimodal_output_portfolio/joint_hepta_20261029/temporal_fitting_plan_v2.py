"""New, exploratory temporal proper-kernel study; no old protocol is changed.

Every optimizer update owns one source and all fifteen public-input masks.
The two H1 conditions have identical first 24 cases and random streams. H3
and H1/U72 match core-transition counts, not optimizer or decoder work.
"""

import hashlib
import json

from .sampled_training_plan_v3 import ANCESTORS, ANCESTOR_MANIFEST_SHA256


SCHEMA = "hepta.temporal-proper-kernel-study.v2"
STREAM_SCHEMA = "hepta.temporal-proper-kernel-study.v1"
STUDY_NAMESPACE = "hepta-temporal-kernel-fitting-20261208-456586-v2"
RUN_ID_PREFIX = "temporal-v2--"
BASE_NUMERICAL_SOURCE_SHA256 = (
    "2b2be7278596974e8090f06f597634310d0b5b230c1476bb687127aca56a5b0a"
)
NUMERICAL_KERNEL_SHA256 = (
    "2c66c672ca9713374d89b55c4035adb8fc5a465038c7ea14cc427a02be99fbc6"
)
KERNEL_PROTOCOL_FILE_SHA256 = (
    "bbbd2a25db5da3453af4964561ee17de1aa738d7f0c75f0ebb180e85a6d711cd"
)
KERNEL_PROTOCOL_SHA256 = (
    "a451bf5bb9d6342dca6858f26f12160e9a588dd0fbeb254c0f04fdb1dc70e2c6"
)
NAMESPACE = "hepta-temporal-kernel-fitting-20261208-456586-v1"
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
    return RUN_ID_PREFIX + ancestor + "--r" + str(replicate) + "--" + condition.lower()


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
                identity(
                    [
                        STREAM_SCHEMA,
                        "run-order",
                        row["run_id"].removeprefix(RUN_ID_PREFIX),
                    ]
                ),
                row["run_id"],
            ),
        )
    )


def model_entries():
    initial = [
        {
            "model_id": RUN_ID_PREFIX + ancestor + "--initial",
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
    return int(identity([STREAM_SCHEMA, NAMESPACE, role, *parts])[:16], 16) % (2**63)


def source_order(replicate):
    _integer(replicate, REPLICATES, "Training replicate")
    return tuple(
        sorted(
            range(TRAIN_SOURCES),
            key=lambda source: (
                identity([STREAM_SCHEMA, "source-order", replicate, source]),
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
            identity([STREAM_SCHEMA, role, "mask-order", replicate, update, mask]),
            mask,
        ),
    )
    # Condition/model/horizon are deliberately absent from seed keys. Repeated
    # passes use a different update index and hence new owned streams.
    return tuple(
        {
            "study_schema": SCHEMA,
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
        "study_schema": SCHEMA,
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
        "namespace": STUDY_NAMESPACE,
        "data_namespace": NAMESPACE,
        "stream_schema": STREAM_SCHEMA,
        "complete_fresh_execution_of_all_24_runs_40_chunks": True,
        "same_v1_data_and_owned_noise_except_explicit_new_study_case_identity": True,
        "old_results_are_external_pairs_not_new_endpoint_members": True,
        "base_numerical_source_manifest_sha256": BASE_NUMERICAL_SOURCE_SHA256,
        "numerical_kernel_sha256": NUMERICAL_KERNEL_SHA256,
        "status": "complete_numerical_repair_replication_of_v1; exploratory_design_after_old_DEV; original_unobserved_TEST_retained",
        "inherited_source_manifest_sha256": INHERITED_SOURCE_SHA256,
        "old_scientific_sources_and_protocols_modified": False,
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
            "gradient_enabled_core_profile": "hepta.output-portfolio.sampled-interval-end-core.log-complement.v4",
            "interval_kernel_profile": "hepta.sampled-interval-end-reset.implicit-gradient.log-complement.research.v4",
            "declared_new_domain": "0 < hit_mass <= 2**-54 and rounded_survival == 1; log_survival = log1p(-exp(log_hit)); no clamp or resample",
            "ordinary_domain_output_and_gradient_bytes_preserved": True,
            "other_old_transport_and_probability_guards_retained": True,
            "no_grad_forward_only_sampler_retained_byteexact": True,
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
            "maximum_updates_per_scientific_chunk_invocation": MAX_CHUNK_UPDATES,
            "provider_task_may_execute_several_complete_dependency_ordered_chunks": True,
            "additional_chunk_boundary_checkpoints_allowed": True,
            "all_model_buffers_flags_optimizer_history_owned_randomness_and_runtime_bound": True,
            "exact_completed_predecessor_receipt_and_checkpoint_required": True,
            "failure_or_partial_update_is_not_a_normal_continuation_point": True,
            "operational_partition_may_use_qualification_timing_but_not_outcomes": True,
            "timeout_does_not_authorize_drop_repeat_resample_or_reduced_population": True,
        },
        "qualification": {
            "logical_shards": "one_numerical_kernel_shard_plus_one_component_test_shard_plus_four_original_ancestor_shards",
            "each_ancestor": "H1_and_H3_one_complete_15_mask_K4_update; checkpoints_0_1_strict_restore; each_horizon_15mask_K4_actual_evaluation",
            "training_tasks": 120,
            "training_particle_paths": 480,
            "training_core_transitions": 960,
            "evaluation_tasks": 120,
            "evaluation_particle_paths": 480,
            "evaluation_core_transitions": 960,
            "evaluation_media_files": 1920,
            "all_six_shards_same_exact_source_and_runtime_required": True,
            "kernel_protocol_sha256": KERNEL_PROTOCOL_SHA256,
            "kernel_protocol_file_sha256": KERNEL_PROTOCOL_FILE_SHA256,
            "kernel_API_attempts": 89,
            "kernel_autograd_calls": 114,
            "kernel_gradient_tensor_arrays": 684,
            "component_tests": 52,
            "old_qualification_not_inherited": True,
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
