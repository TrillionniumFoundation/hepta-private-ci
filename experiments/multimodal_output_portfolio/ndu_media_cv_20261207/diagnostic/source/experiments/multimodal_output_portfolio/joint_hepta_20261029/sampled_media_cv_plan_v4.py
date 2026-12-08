"""Fixed post-hoc estimator comparison; no replacement of the b950 study."""

from .sampled_training_plan_v3 import ANCESTORS, ANCESTOR_MANIFEST_SHA256, identity


SCHEMA = "hepta.sampled-service-media-cv.plan.v4"
NAMESPACE = "ndu-media-cv-20261208-456586"
INHERITED_SOURCE_SHA256 = (
    "b950bf2a35d66405110d779e305bb34aeac10f506df435ad5b49d14903ac6de8"
)
REGISTRY_SHA256 = "44c95abc1533f09d4edf01b315823af08116c5195531078887b0e9c8ff024799"


def qualification_cases():
    return [
        {
            "role": "QUALIFICATION",
            "namespace": NAMESPACE + "/qualification-ancestors",
            "source_id": position,
            "seed": 202612080400 + position,
            "position": position,
            "budget": budget,
            "horizon": 3,
            "strategy": "fixed" if position == 5 else "dynamic",
            "fixed_actions": ["shared", "shared", "shared", "stop"]
            if position == 5
            else ["shared", "image", "audio", "video", "text", "stop"],
        }
        for position, budget in enumerate((65, 90, 115, 140, 190, 190))
    ]


def protocol():
    return {
        "schema": SCHEMA,
        "motivation_known_before_new_comparison": "all_512_original_joint_generator_updates_clipped; no_new_estimator_results_seen",
        "inherited_b950_source_sha256": INHERITED_SOURCE_SHA256,
        "inherited_declared_files_unchanged": 95,
        "original_ancestor_manifest_sha256": ANCESTOR_MANIFEST_SHA256,
        "ancestors": [{"label": label, "file_sha256": pin} for label, pin in ANCESTORS],
        "original_36_model_registry_sha256": REGISTRY_SHA256,
        "new_estimator": "text_RB_plus_raw_Gaussian_media_control_variate",
        "same_canonical_objective": "original ideal fault-free logical-clock service exponential moment",
        "coefficient": 1.0,
        "emission_sigma_fixed": 0.035,
        "scalar_forward_proxy_discrepancy_bound": 1e-12,
        "raw_sample_and_initial_final_rng_identity": "strict unchanged hashes",
        "prefix_score_uses": "canonical text-RB F minus original prior baseline",
        "media_score_uses": "canonical F minus continuous proxy C; no old risk baseline at lambda=1",
        "original_scientific_population_unchanged": True,
        "new_formal_generation_requests": 0,
        "optimizer_updates": 0,
        "formal_replay": {
            "models": 36,
            "batches_per_model": 16,
            "requests_per_batch": 5,
            "original_requests_replayed": 2880,
            "selection_of_successful_models_or_batches": False,
            "original_text_rb_and_anchor_raw_core_gradients": "must match bitwise including None patterns",
            "parameter_groups": ["actor", "core", "emissions", "generator_other"],
            "three_backward_estimators": ["text_rb", "media_cv", "anchor"],
            "clipping_or_Adam": False,
            "metrics": [
                "same_snapshot_complete_group_Gram",
                "squared_norm_of_mean",
                "empirical_mean_squared_norm",
                "finite_sample_dispersion_trace_ddof1",
                "paired_difference_and_cross_dispersion",
                "unclipped_norm_exceeds_original_5_threshold",
                "exact_original_core_reference_match",
            ],
            "all_generator_metrics": "sum disjoint core/emissions/generator_other Gram blocks",
            "primary_target": "risk_only",
            "supplement": "risk_plus_point05_anchor",
            "posthoc_not_independent_confirmatory_superiority": True,
            "finite_empirical_dispersion_not_iid_population_variance": True,
        },
        "qualification": {
            "unit_tests": 5,
            "unit_actual_requests": 6,
            "actual_ancestor_requests": 24,
            "all_actual_requests": 30,
            "actual_media_files": 120,
            "cases_per_ancestor": qualification_cases(),
            "case_population_sha256": identity(qualification_cases()),
            "optimizer_updates": 0,
            "all_four_ancestors": True,
            "cloud_priority": "first actual qualification on available Colab; no empty readiness compute",
            "per_runtime_admission": "new source requires exact runtime-qualified receipt; cloud receipt does not qualify a different Torch/Python environment",
            "interop_threads": "observe and bind actual setting; never silently change the original retained replay execution profile",
            "repeated_qualification_across_runtime_profiles_is_separate_from_formal_population": True,
        },
        "failure_rule": "retain_complete_plan_and_failed_prefix; no_drop_no_seed_replacement_no_success_only_dispersion",
        "remaining_limits": [
            "ideal_continuous_raw_law_gradient_conditions",
            "core_weak_gradient_and_integrability",
            "no_finite_precision_exactness_theorem",
            "no_variance_dominance_or_training_gain_guarantee",
            "no_physical_cost_gradient",
            "no_natural_semantic_foundation_claim",
        ],
    }
