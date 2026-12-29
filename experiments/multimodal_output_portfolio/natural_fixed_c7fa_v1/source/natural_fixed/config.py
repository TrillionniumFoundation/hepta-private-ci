"""Predeclared profile. No data-dependent tuning or command-line hyperparameters."""
SCHEMA = "ndu.natural-fixed-c7fa.run.v1"
DIMENSION = 768
WIDTH = 12
DIRECT_WIDTH = 20
SEEDS = (2801, 2802)
ARMS = ("ndu_policy", "risk_neutral_policy", "fixed_mu_supervised", "direct_supervised")
STEPS = 32
BATCH = 8
MICROBATCHES = 4
LEARNING_RATE = 1.0 / 64.0
GRADIENT_NORM_CAP = 1.0
STEP_FEE = 1.0 / 64.0
KAPPA = 1.0 / 16.0
SOURCE_ORDER = ("text", "image", "audio", "video")
MODEL_ORDER = ("text", "audio", "image", "video")
PERMUTATION = (0, 2, 1, 3)
HCSN_PARAMETERS = 126_118
DIRECT_PARAMETERS = 126_032
HCSN_MAC_PER_ROW = 1_613_701
DIRECT_MAC_PER_ROW = 76_800
HCSN_BIAS_PER_ROW = 65_125
DIRECT_BIAS_PER_ROW = 3_092
LIMITS = {
    "initializations": 8, "forwards": 1120, "backwards": 1024,
    "updates": 256, "enum_forwards": 832, "direct_forwards": 288,
    "enum_backwards": 768, "direct_backwards": 256,
    "linear_calls": 832 * 118 + 288 * 9,
    "forward_weight_macs": 832 * 8 * HCSN_MAC_PER_ROW + 288 * 8 * DIRECT_MAC_PER_ROW,
    "backward_weight_mac_reserve": 2 * (768 * 8 * HCSN_MAC_PER_ROW + 256 * 8 * DIRECT_MAC_PER_ROW),
    "forward_bias_adds": 832 * 8 * HCSN_BIAS_PER_ROW + 288 * 8 * DIRECT_BIAS_PER_ROW,
    "input_bytes": 32 * 1024 * 1024, "normal_output_bytes": 112 * 1024 * 1024,
    "failure_output_bytes": 16 * 1024 * 1024, "model_hash_bytes": 16 * 1024**3,
    "attempt_records": 1120, "step_records": 256,
    "feature_materialized_words": 1120 * 8 * 4 * 768,
    "metric_squared_error_cells": (832 * 21 + 288) * 8 * 4 * 768,
    "initial_output_rescale_words": 6 * (4 * 768 * (2 * 12 + 1)) + 2 * (4 * 768 * (20 + 1)),
}
INTERNAL_SECONDS = 1680
OUTER_H_SECONDS_PROPOSED = 1800
OUTER_MEMORY_BYTES_PROPOSED = 2 * 1024**3
THREADS = 1
PROFILE = {
    "schema": SCHEMA, "dimension": DIMENSION, "width": WIDTH,
    "direct_width": DIRECT_WIDTH, "seeds": list(SEEDS), "arms": list(ARMS),
    "steps": STEPS, "batch": BATCH, "microbatches": MICROBATCHES,
    "learning_rate": LEARNING_RATE, "gradient_norm_cap": GRADIENT_NORM_CAP,
    "step_fee": STEP_FEE, "kappa": KAPPA,
    "source_order": list(SOURCE_ORDER), "model_order": list(MODEL_ORDER),
    "permutation": list(PERMUTATION), "limits": LIMITS,
    "internal_seconds": INTERNAL_SECONDS,
    "input_normalization": "none: exact stored f32 promoted to f64",
    "initialization": "original seed constructor then each output readout weight and bias divided by sqrt(768), once",
    "target": "hidden three corrupted-input encoder features",
    "loss": "s/(1+s), s=768*original_hidden_feature_MSE",
    "old_eval_status": "historical development evaluation, not fresh holdout",
    "foundation_encoder_updates": 0, "media_decoder_calls": 0,
    "native_episode_account": False, "physical_outcome_law": False,
}
