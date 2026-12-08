"""Pre-outcome data-model fitting, distinct from the original NDU pilot.

The expected finite-particle bound is a normalized-joint-law fitting surrogate;
it is not an exact marginal likelihood. Counts separate latent computation,
conditional tasks, underlying sources and actual delivered observable bundles.
"""

import hashlib
import json

from .sampled_training_plan_v3 import ANCESTORS, ANCESTOR_MANIFEST_SHA256


SCHEMA = "hepta.proper-observable-fitting-plan.v4"
NAMESPACE = "closure-v4-proper-conditional-fitting-20261207"
ARMS = ("joint_bound_k1", "joint_bound_k4", "reconstruction_k1", "reconstruction_k4", "kernel_cv_k4")
UPDATES = 256
SUBSETS = tuple(range(1, 16))
SCHEDULE = ("shared",)
COORDINATES = 4866
DEV_SOURCES = 16
EVALUATION_PARTICLES = (1, 4, 16, 32)
DELIVERY_DRAWS = 4
CHECKPOINT_UPDATES = (0, 128, 256)


def identity(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()).hexdigest()


def role_namespace(role):
    if role not in ("TRAIN", "DEV", "QUALIFICATION"):
        raise ValueError("Unknown or overlapping data role")
    return NAMESPACE + "/" + role.lower()


def run_id(ancestor, arm):
    if ancestor not in dict(ANCESTORS) or arm not in ARMS:
        raise ValueError("Model run is outside the frozen four-ancestor/five-arm population")
    return ancestor + "--" + arm


def all_runs():
    return tuple(sorted(((ancestor, arm) for ancestor, _ in ANCESTORS for arm in ARMS),
                        key=lambda row: (identity([SCHEMA, "run-order", *row]), row)))


def training_cases(update, arm, *, qualification=False):
    maximum = 2 if qualification else UPDATES
    if arm not in ARMS or type(update) is not int or not 0 <= update < maximum:
        raise ValueError("Training update is outside its declared role")
    role = "QUALIFICATION" if qualification else "TRAIN"
    sources = sorted(range(maximum), key=lambda i: (identity([SCHEMA, role, "source-order", i]), i))
    subsets = sorted(SUBSETS, key=lambda m: (identity([SCHEMA, role, "mask-order", update, m]), m))
    count = 1 if arm.endswith("k1") else 4
    base = 9700700000 if qualification else 9700600000
    emission_base = 9701300000 if qualification else 9701200000
    return tuple({"namespace": role_namespace(role), "source_id": sources[update], "subset": subset,
                  "seeds": [base + update * 60 + (subset - 1) * 4 + i for i in range(count)],
                  "emission_seeds": [emission_base + update * 60 + (subset - 1) * 4 + i for i in range(count)],
                  "schedule": list(SCHEDULE), "update": update, "arm": arm}
                 for subset in subsets)


def development_case(source_id, subset, *, qualification=False):
    if (type(qualification) is not bool or type(source_id) is not int
            or source_id not in range(2 if qualification else DEV_SOURCES) or type(subset) is not int or subset not in SUBSETS):
        raise ValueError("Development task is outside the complete paired population")
    offset = source_id * 15 + subset - 1
    return {"namespace": role_namespace("QUALIFICATION" if qualification else "DEV"), "source_id": source_id, "subset": subset,
            "schedule": list(SCHEDULE), "core_seeds": [(9701400000 if qualification else 9700800000) + offset * 32 + i for i in range(32)],
            "emission_seeds": [(9701500000 if qualification else 9700900000) + offset * DELIVERY_DRAWS + i for i in range(DELIVERY_DRAWS)]}


def protocol():
    runs = all_runs()
    run_count = len(runs)
    return {
        "schema": SCHEMA, "status": "pre_outcome; new_worker_and_environment_qualification_required",
        "namespace": NAMESPACE,
        "ancestor_manifest_sha256": ANCESTOR_MANIFEST_SHA256,
        "ancestors": [{"label": name, "file_sha256": pin} for name, pin in ANCESTORS],
        "initialization": "explicit_original_generator_only_parameter_import; head_seed_0; all_actors_and_critics_frozen",
        "numerical_profile": "CPU_float64; registered_sampled_Hepta_core; emission_sigma_0.035",
        "observable_profile": "hepta.four-modal-observable.lossless-apng.v3",
        "data_profile": "hepta.conditional-mechanism.integer-observable.v4",
        "data_roles": {role: role_namespace(role) for role in ("TRAIN", "DEV", "QUALIFICATION")},
        "shape_prior": [.55, .25, .15, .05], "tone_prior": [.4, .3, .2, .1],
        "structured_text_tokens": {"present": "[1,2+shape,6+tone]", "absent": [0, 0, 0]},
        "all_subsets": list(SUBSETS), "schedule": list(SCHEDULE),
        "input_semantics": "selected_media_partial_masks; absent_media_all_values_and_masks_zero; visible_values_from_target_integer_lattice",
        "arbitrary_action_policy_or_natural_language_coverage_claimed": False,
        "runs": [{"ancestor": a, "arm": arm, "run_id": run_id(a, arm),
                  "case_sha256": identity([case for u in range(UPDATES) for case in training_cases(u, arm)])}
                 for a, arm in runs],
        "updates": UPDATES, "unique_TRAIN_sources": UPDATES, "conditional_tasks_per_update": 15,
        "arms": list(ARMS),
        "one_training_seed_and_initial_ancestor_seed_uncertainty_not_identified": True,
        "objectives": {
            "joint_bound": "maximize E log(mean_i q_theta(y|Z_i,x))/4866; complete_pathwise_plus_global_hit_scores",
            "reconstruction": "maximize E[-(5*visual_mean_squared_errors+2*audio_mean_squared_error+0.2*two_text_CE)]",
            "kernel_cv": "maximize strictly proper canonical joint kernel score; fixed Gaussian mixture bandwidths .1/.3/1; exact text RB and complete raw-emission/H mixed derivative",
            "K1_baseline": "same_subset_arithmetic_mean_from_completed_previous_updates; zero_initially; detached",
            "joint_bound_K4_baseline": "leave_one_complete_particle_out_log_mean_emission; detached",
            "reconstruction_K4_baseline": "mean_negative_supervised_loss_of_other_particles; detached",
            "not_exact_marginal_NLL_gradient": True, "finite_K_not_a_strict_proper_marginal_score": True,
            "parameter_dependent_Jensen_gap_may_suppress_latent_variation": True, "no_modality_power_weights_in_joint_density": True,
            "surrogate_numeric_value_is_not_reported_as_objective": True},
        "optimizer": {"name": "Adam", "lr": .001, "betas": [.9, .999], "eps": 1e-8,
            "weight_decay": 0., "global_generator_l2_clip": 5., "clip_bias_explicit": True,
            "one_step_after_complete_15_mask_average": True, "actor_critic_updates": False},
        "checkpoint_updates": list(CHECKPOINT_UPDATES),
        "counts": {"training_runs": run_count, "data_task_evaluations": run_count * UPDATES * 15,
            "unique_TRAIN_conditional_tasks": UPDATES * 15,
            "training_latent_particle_paths": 4 * UPDATES * 15 * (1 + 4 + 1 + 4 + 4),
            "kernel_training_canonical_particle_bundles": 4 * UPDATES * 15 * 4,
            "evaluation_models": run_count + len(ANCESTORS), "DEV_underlying_sources": DEV_SOURCES,
            "DEV_latent_particle_paths": (run_count + len(ANCESTORS)) * DEV_SOURCES * 15 * 32,
            "DEV_actual_observable_bundles": (run_count + len(ANCESTORS)) * DEV_SOURCES * 15 * DELIVERY_DRAWS,
            "DEV_actual_media_files": (run_count + len(ANCESTORS)) * DEV_SOURCES * 15 * DELIVERY_DRAWS * 4},
        "evaluation": {"source_ids": list(range(DEV_SOURCES)), "nested_particle_counts": list(EVALUATION_PARTICLES),
            "execution": "after_all_256_updates_in_the_same_private_cloud_task; final_checkpoint_plus_initial_only_in_joint_bound_k1_owner_run",
            "initial_checkpoint_evaluated_only_after_training_decisions_complete": True,
            "same_source_qualification": "37_tests_plus_four_original_ancestors_each_one_complete_15_mask_qualification_cohort; 1048_actual_media_files",
            "exact_conditional_likelihood_claimed": False,
            "single_draw_logmean_is_not_a_pointwise_lower_bound": True,
            "nested_single_draw_estimates_need_not_be_monotone": True,
            "negative_U_statistic_calibration_estimates_retained": True,
            "mean_of_bounds_does_not_certify_a_true_likelihood_ranking": True,
            "actual_sample_count_per_conditional_task": DELIVERY_DRAWS,
            "primary_pairing": "kernel_cv_k4_minus_joint_bound_k4_and_kernel_cv_k4_minus_reconstruction_k4_within_each_ancestor",
            "secondary_pairing": "joint_bound_k4_minus_reconstruction_k4_and_joint_bound_k1_minus_reconstruction_k1_within_each_ancestor",
            "metrics": ["proper_joint_kernel_U_statistic_K4", "joint_log_mean_emission_by_K", "per_modality_conditional_log_mass_diagnostics",
                "finite_particle_text_log_marginal_surrogates", "proper_text_Brier_U_statistic",
                "known_prior_or_instruction_text_l2_calibration_unbiased_particle_pair_U_statistic",
                "actual_canonical_media_reconstruction", "out_of_task_text_class_probability"],
            "bootstrap": {"unit": "16_underlying_source_blocks; all_masks_models_draws_paired", "replicates": 2000,
                "seed": 9701000000, "conditional_nominal_only": True, "multiplicity_or_retraining_coverage": False},
            "no_DEV_optimizer_or_checkpoint_selection": True},
        "failure_rule": "retain_partial_attempts_and_full_plan; stop_failed_run; no_drop_resample_or_success_only_fit",
        "retention": {"complete_checkpoints": "model+optimizer+history+execution_at_0_128_256",
            "every_training_target": "canonical_integer_arrays_and_private_factor_receipt_once_per_update",
            "kernel_training_draws": "all_canonical_integer_arrays_and_core/emission_seeds+raw_latent_hashes; raw_Gaussian_latent_bytes_not_all_retained",
            "development": "complete_particle_metadata_and_every_actual_four_file_bundle"},
        "realizability": {"fixed_positive_emission_sigma_cannot_exactly_copy_known_integer_coordinates": True,
            "universal_function_class_or_exact_conditional_law_membership_claimed": False,
            "joint_kernel_is_strictly_proper_over_laws_not_a_neural_optimization_guarantee": True},
        "work_cost_scope": "offline_data_model_fit_and_evaluation; no_NDU_hardware_gradient_or_request_performance_claim",
        "formal_execution_admission": "exact_frozen_source_and_protocol; complete_same_source_qualification; actual_ancestor_pins; exact_environment_and_cost_receipts",
    }
