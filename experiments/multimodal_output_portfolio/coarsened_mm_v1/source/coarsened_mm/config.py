"""Predeclared finite profile. No outcome-driven argument can change it."""
DIMENSION, WIDTH, CUES, WORLDS, ITERATIONS = 768, 12, 4, 8, 64
HIDDEN = 3 * DIMENSION
PARAMETERS, PARAMETER_TENSORS = 126118, 29
CONSTRUCTOR_SEED, EMBEDDING_A, INITIALIZER_B = 2801, 1.0, 2.0
STEP_FEE, KAPPA = 1.0 / 64.0, 1.0 / 16.0
MM_ATOL, OUTPUT_ATOL = 2e-12, 2e-11
INTEGER_BITS, INTERNAL_SECONDS, THREADS = 320, 240, 1
LIMITS = {
    "input_bytes": 4 * 1024**2, "normal_output_bytes": 16 * 1024**2,
    "failure_output_bytes": 4 * 1024**2, "failure_snapshot_bytes": 2 * 1024**2,
    "model_hash_bytes": 16 * 1024**2, "output_files": 300,
    "serialize_float_words": 1000000, "data_admission_words": 16 * 4 * 768,
    "initializations": 1, "model_forwards": 4, "backwards": 0,
    "rng_snapshots": 3,
    "model_linear_entries": 24, "model_weight_macs": 336384,
    "model_bias_adds": 12720, "parameter_zero_words": PARAMETERS,
    "parameter_assign_words": 15381,
    "inspection_scalar_reserve": 3 * 6 * PARAMETERS,
    "template_materialized_words": 768, "public_materialized_words": 4 * 4 * 768,
    "public_template_copy_words": 4 * 768, "mode_index_words": 4,
    "public_root_hash_bytes": 24651,
    "mean_scalar_terms": 8 * 4 * 768,
    "target_scalar_copies": 4 * 8 * HIDDEN,
    "geometry_integer_conversions": 4 * 8 * HIDDEN,
    "geometry_pairs": 4 * 28, "geometry_square_cells": 4 * 28 * HIDDEN,
    "mm_initial_copy_words": 4 * HIDDEN, "mm_iterations": 4 * ITERATIONS,
    "mm_distance_cells": 4 * (ITERATIONS + 1) * 8 * HIDDEN,
    "mm_weighted_cells": 4 * ITERATIONS * 8 * HIDDEN,
    "mm_displacement_cells": 4 * ITERATIONS * HIDDEN,
    "mm_alpha_evaluations": 4 * (ITERATIONS + 1) * 8,
    "mm_gradient_cells": 4 * 8 * HIDDEN, "mm_gradient_square_cells": 4 * HIDDEN,
    "score_squared_error_cells": 3 * 4 * 16 * 4 * 768,
}
QUOTAS = {"input_bytes", "normal_output_bytes", "failure_output_bytes",
          "failure_snapshot_bytes", "model_hash_bytes", "output_files",
          "serialize_float_words"}
PROFILE = {
    "schema": "ndu.coarsened-train-mm.v1", "dimension": DIMENSION, "width": WIDTH,
    "cues": CUES, "training_worlds": WORLDS, "mm_iterations_per_cue": ITERATIONS,
    "a": EMBEDDING_A, "b": INITIALIZER_B, "constructor_seed": CONSTRUCTOR_SEED,
    "step_fee": STEP_FEE, "kappa": KAPPA, "control": "explicit path ()",
    "loss": "per-world hidden SSE / (3 + hidden SSE)",
    "public_inputs": "unchanged cohort mode-only template; no world, split or target",
    "geometry": "original f32 units 2^-149; squared distances denominator 2^298",
    "global_machine_optimality_certificate": False,
    "float_mm_atol": MM_ATOL, "model_output_atol": OUTPUT_ATOL,
    "history_eval_is_fresh_holdout": False, "native_episode_account": False,
    "foundation_encoder_updates": 0, "decoder_or_media_generation": 0,
    "maximum_model_initializations": 1, "maximum_model_forwards": 4,
    "maximum_model_backwards": 0, "limits": LIMITS,
}
