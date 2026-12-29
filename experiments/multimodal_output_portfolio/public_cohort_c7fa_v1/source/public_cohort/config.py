"""One fixed coarsened task; no outcome-driven tuning or runtime overrides."""
SCHEMA = "ndu.public-cohort-c7fa.run.v1"
DIMENSION, WIDTH, COHORTS, WORLDS = 768, 12, 4, 8
SEEDS = (2801, 2802)
ARMS = ("cohort_ndu", "cohort_risk_neutral", "row_first_ndu")
STEPS = 32
LEARNING_RATE, GRADIENT_NORM_CAP = 1.0 / 64.0, 1.0
STEP_FEE, KAPPA, NUMERIC_ATOL = 1.0 / 64.0, 1.0 / 16.0, 2e-12
SOURCE_ORDER = ("text", "image", "audio", "video")
MODEL_ORDER = ("text", "audio", "image", "video")
PERMUTATION = (0, 2, 1, 3)
PARAMETERS, PARAMETER_TENSORS = 126118, 29
MAC_PER_PUBLIC_ROW, BIAS_PER_PUBLIC_ROW = 1613701, 65125
TEMPLATE_AMPLITUDE_HEX = "0x1.279a74590331dp-5"
TEMPLATE_SHA256 = "6d211f30bf7092445ecfd1a8ebca273c4a1a489ac2c35297fd4fdf1bdd70b170"
LIMITS = {
    "initializations": 6, "forwards": 200, "backwards": 192, "updates": 192,
    "linear_calls": 200 * 114,
    "forward_weight_macs": 200 * 4 * MAC_PER_PUBLIC_ROW,
    "backward_weight_mac_reserve": 2 * 192 * 4 * MAC_PER_PUBLIC_ROW,
    "forward_bias_adds": 200 * 4 * BIAS_PER_PUBLIC_ROW,
    "assessor_calls": 208, "assessor_squared_error_cells": 208 * 4 * 8 * 21 * 4 * 768,
    "valuation_nodes": 208 * 4 * 5, "variance_cells": 208 * 5 * 4 * 4 * 8,
    "public_materialized_words": 200 * 4 * 4 * 768,
    "template_materialized_words": 200 * 768,
    "public_template_copy_words": 200 * 4 * 768,
    "mode_index_words": 200 * 4,
    "public_root_hash_bytes": 200 * (4 * (13 + 1 + 6144) + 4 + 5 + 5 + 5),
    "target_materialized_words": 208 * 8 * 4 * 768,
    "initial_output_rescale_words": 6 * 4 * 768 * (2 * 12 + 1),
    "attempt_records": 200, "step_records": 192,
    "gradient_clone_words": 192 * PARAMETERS, "gradient_norm_square_words": 192 * PARAMETERS,
    "proposal_words": 192 * PARAMETERS, "parameter_commit_words": 192 * PARAMETERS,
    "baseline_calls": 1, "baseline_mean_coordinates": 4 * 768,
    "baseline_fit_scalar_terms": 8 * 4 * 768,
    "baseline_squared_error_cells": 16 * 4 * 768, "baseline_output_words": 4 * 768,
    "input_bytes": 32 * 1024**2, "normal_output_bytes": 112 * 1024**2,
    "failure_output_bytes": 16 * 1024**2, "model_hash_bytes": 16 * 1024**3,
}
INTERNAL_SECONDS, THREADS = 1680, 1
PROFILE = {
    "schema": SCHEMA, "dimension": DIMENSION, "width": WIDTH,
    "cohorts": COHORTS, "worlds_per_split": WORLDS,
    "seeds": list(SEEDS), "arms": list(ARMS), "steps": STEPS,
    "learning_rate": LEARNING_RATE, "gradient_norm_cap": GRADIENT_NORM_CAP,
    "step_fee": STEP_FEE, "kappa": KAPPA, "numeric_atol": NUMERIC_ATOL,
    "source_order": list(SOURCE_ORDER), "model_order": list(MODEL_ORDER),
    "permutation": list(PERMUTATION), "limits": LIMITS,
    "template_amplitude_hex": TEMPLATE_AMPLITUDE_HEX, "template_sha256": TEMPLATE_SHA256,
    "public_information": "mode cue and fixed template; original observed features discarded",
    "coarsener": "C(observed_mode, original_features)=observed_mode",
    "world_law": "uniform eight training worlds per cue, fixed independently of theta",
    "root_law": "uniform four mode cues",
    "new_external_feedback": False,
    "nonzero_belief_or_observation_law_or_clock_derivatives_tested": False,
    "encoder_null_directions_at_least": 4 * 12 * (768 - 1),
    "all_parameters_identifiable": False,
    "full_parameter_coordinate_gradient_certificate": False,
    "initialization": "original seeded constructor, f64, each output weight/bias divided by sqrt(768) once",
    "loss": "per-world s/(1+s), s=mean hidden-three SSE; terminal fee once",
    "objective": "world expectation before Phi for cohort; same public graph for row-first comparator",
    "historical_eval_is_fresh_holdout": False,
    "population_conditional_law_identified": False,
    "foundation_encoder_updates": 0, "media_decoder_calls": 0,
    "native_episode_account": False, "internal_seconds": INTERNAL_SECONDS,
    "last_stage_probability_fold_applied": False,
    "train_mean_stop_baseline": True,
    "baseline_added_after_original_natural_development_report": True,
}
