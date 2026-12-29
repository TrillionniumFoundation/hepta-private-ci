"""Predeclared scope; actual input identities are supplied only after recovery."""
SCHEMA = "ndu.public-tree.saved-analysis.v1"
INPUT_SCHEMA = "ndu.public-tree.input-freeze.v1"
PROVENANCE_SCHEMA = "ndu.public-tree.original-provenance.v1"
SOURCE_SCHEMA = "ndu.public-tree.source-freeze.v1"
COHORT_ROOT = "/home/qian-qi/ndu-public-cohort-c7fa-282018-v1"
COHORT_KEY = "ndu-public-cohort-c7fa-282018-v1"
SEEDS = (2801, 2802)
ARMS = ("cohort_ndu", "cohort_risk_neutral", "row_first_ndu")
SNAPSHOTS = tuple((seed, "shared-initial", "cohort_ndu", f"s{seed}-shared-initial")
    if position == 0 else (seed, "final", ARMS[position - 1], f"s{seed}-{ARMS[position - 1]}-final")
    for seed in SEEDS for position in range(4))
SPLITS = ("train", "eval")
MODES = ("text", "audio", "image", "video")
PATHS = ((),) + tuple((a,) for a in range(4)) + tuple((a, b) for a in range(4) for b in range(4))
DEPTHS = tuple(len(p) for p in PATHS)
DIMENSION, CUES, WORLDS = 768, 4, 8
KAPPA, FEE = 1.0 / 16.0, 1.0 / 64.0
VALUE_ATOL, LOSS_ATOL, MASS_ATOL = 2e-11, 2e-12, 1e-12
TEMPLATE_AMPLITUDE_HEX = "0x1.279a74590331dp-5"
TEMPLATE_SHA256 = "6d211f30bf7092445ecfd1a8ebca273c4a1a489ac2c35297fd4fdf1bdd70b170"
SOURCE_BUNDLE = {"git_blob": "dbc2a0730e53be1154b5d7863a396b745eaeaeda", "bytes": 482814,
    "sha256": "6072307a7c641a0776e17aed932672a8a2b9e22ff26651fe9ebc61813397798e"}
OWNER_BUNDLE = {"git_blob": "1c63ea57e70b5f8478db0170699290343628d744", "bytes": 3610144,
    "sha256": "17b5ec1f5013f27a424880a867236aae6a48fce1129017fde5aeee972e377d14"}
OWNER_REQUEST = {"git_blob": "bf8b96d857893ce4908b47b90534d1f0c7cd21db", "bytes": 337875,
    "sha256": "6f7ee4d98f8b9f738111e14823e8211035056125da391e864e4de74f164ad2c0"}
BASE_FILES = (("OUTER_RESULT.json", 262144), ("ARTIFACT_INDEX.json", 1048576),
              ("RUN_RESULT.json", 2097152), ("MEAN_FEATURE_BASELINE.json", 32768))
INPUT_FILES = BASE_FILES + tuple((label + suffix, maximum)
    for _, _, _, label in SNAPSHOTS
    for suffix, maximum in (("-attempt.json", 524288), ("-evaluation.json", 32768)))
INTERNAL_SECONDS = 120
LIMITS = {"input_bytes": 32 * 1024**2, "normal_output_bytes": 32 * 1024**2,
    "failure_output_bytes": 8 * 1024**2, "scalar_comparisons": 250000,
    "snapshots": 8, "cue_laws": 64, "world_terminal_cells": 10752,
    "modality_mse_cells": 43008, "cohort_terminal_cells": 1344,
    "conditional_log_cells": 1600, "path_probability_cells": 1344,
    "path_scores": 2688, "dp_nodes": 640, "variance_cells": 10240,
    "reconstructed_nodes": 5760, "flow_calls": 16384}
EXACT_COUNTS = {k: v for k, v in LIMITS.items() if k not in {
    "input_bytes", "normal_output_bytes", "failure_output_bytes", "scalar_comparisons"}}
PROFILE = {"schema": SCHEMA, "snapshots": [list(x) for x in SNAPSHOTS],
    "splits": list(SPLITS), "cues": CUES, "worlds_per_law": WORLDS,
    "paths": [list(x) for x in PATHS], "kappa": KAPPA, "fee": FEE,
    "selection_law": "train only", "tie_break": "minimum path index among exactly equal edge-order binary64 path scores",
    "primary_terminal": "saved cohort_terminal, independently checked against equal-world fsum mean",
    "primary_growth": "recorded math.exp(1/16) binary64 applied once per original edge",
    "primary_actor_for_control_gap": "cohort_ndu for every training arm",
    "secondary_objective": "risk neutral with kappa zero",
    "eval_optimum": "post-hoc upper bound; never used for selection",
    "raw_probability_reconstruction": "no silent renormalization",
    "probability_normalization_applied": False,
    "near_tie_band": VALUE_ATOL, "numeric_atol": VALUE_ATOL,
    "loss_atol": LOSS_ATOL, "mass_atol": MASS_ATOL,
    "binary64_semigroup_identity_claim": False, "transcendental_interval_certificate": False,
    "original_model_or_training_entries": 0, "new_forward_backward_or_training": 0,
    "fresh_holdout": False, "independent_observations_claim": False,
    "population_conditional_law_identified": False, "native_cost_account_claim": False,
    "limits": LIMITS, "internal_seconds": INTERNAL_SECONDS}
