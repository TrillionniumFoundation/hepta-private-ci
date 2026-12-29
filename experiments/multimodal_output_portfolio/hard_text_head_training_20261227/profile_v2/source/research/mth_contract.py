"""Frozen first experiment proposal; source-only until root publication."""
from fractions import Fraction

PROFILE = "ndu.missing-text.shared-hard-head.n2.v1"
CONTEXTS = ("original-bank-train-8", "original-bank-train-9")
PATHS = ((),) + tuple(((a, s),) for a in (1, 2) for s in (-1, 1)) + tuple(
    ((a, s), (b, t)) for a in (1, 2) for s in (-1, 1) for b in (1, 2) for t in (-1, 1))
ACTIVE = tuple(p for p in PATHS if len(p) < 2)
OWNER = "62b3c7266ad869a0721b2071fcf663d8d6a86c0cea3e5d75b210424bdbd33095"
G_SOURCE = "3f70d9e082908ad0166e1dbcf7d3eca99f77945b3f8591fe6301348f0033328b"
G_JOB = "1a2b565350d-d253-387ab"
READONLY_JOB = "1a2b574323e-d253-38b30"
EXTRA_FEE_WORD = "3f589374bc6a7efa"
NDU_MARGIN = Fraction(1, 1 << 24)
LP_METHOD = "highs-ds"
LP_OPTIONS = {"presolve": True, "time_limit": 10.0, "maxiter": 10000,
              "dual_feasibility_tolerance": 1e-9, "primal_feasibility_tolerance": 1e-9}
MODELS = ("shared_all_paths", "independent_strong_static")
RESOURCES = {"normal_seconds": 300, "child_wait_seconds": 240,
             "science_seconds": 180, "cpu_seconds_soft": 190, "cpu_seconds_hard": 200,
             "address_space_bytes": 2 << 30, "raw_bytes": 512 << 20,
             "archive_bytes": 768 << 20, "outer_archive_bytes": 1536 << 20,
             "minimum_free_disk_bytes": 3 << 30,
             "cpu_quota_percent": 100, "nice": 15}
COUNTS = {"text_alignments": 2, "solver_calls": 2,
          "solver_variables": 18, "solver_inequalities": (44, 2),
          "candidate_owners": 2, "head_forward_N2": 23,
          "hard_bundle_rows": 46, "hard_payloads": 184,
          "hard_score_rows": 46, "native_forward_batches": 20,
          "native_linearize_scalars": 40, "cubic_solves": 40,
          "native_VJP": 0, "physical_rollout": 0, "encoder": 0,
          "bank_target_file_reads": 0, "new_target_laws": 0,
          "owner_automatic_adoptions": 0}
FEE_CONTRACT = {
    "price_exact": Fraction(1, 2000), "static_units": 15,
    "dynamic_path_units": (16, 34, 52), "emit_units": 9, "refine_units": 18,
    "extra_root_fee": "same original G F64 word, charged exactly once per row",
    "recursive_fee_arithmetic": "original PRICE F64 times9/18 and original root decomposition",
    "external_fee_arithmetic": "original exact path Fraction; extra root F64 interpreted separately",
    "new_training_DP_LP_cost": "offline measured and counted, not inserted into per-inference fee",
    "hardware_time_calibrated": False,
    "deployment_model": "full original conditional graph with new text weights; cached evaluation is offline only"}
