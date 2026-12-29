"""Fixed supplement; source only until Root's sole dispatch."""
FIELDS = ("budget","deadline_probability","dt","discount",
          "utility_curvature","risk_weight","service_cost")
LABELS = ("nominal","different_driver","left_boundary","zero_cost","optimal_carry_seam")
CROSS_FIELDS = ("budget","deadline_probability","dt","discount","service_cost")
FORWARD_KEYS = ("zero_cost:service_cost:reoptimized_value_fd",
               "optimal_carry_seam:utility_curvature:reoptimized_value_fd",
               "optimal_carry_seam:risk_weight:reoptimized_value_fd")
ORIGINAL_H = 2**-16
HALF_H = 2**-17
FD_ATOL, FD_RTOL = 2e-7, 2e-6
CHAIN_ATOL, CHAIN_RTOL = 2e-12, 2e-11
BISECTION_STEPS = 40
ROOT_TOLERANCE = 4e-14
SOFT_SECONDS = 60
TRACE_CAP = 1024*1024
EVENT_CAP = 65536
REPORT_CAP = 1024*1024
CHECK_CAP = 128
EXPECTED_CHECKS = 37
ORIGINAL_RESULT_BYTES = 53860
ORIGINAL_RESULT_SHA256 = "065d4fbce38d56c857dd3e7b6567e854972bd7980e6d466d8121ef14cc52816f"
CORE_BYTES = 11850
CORE_SHA256 = "1275ec18a835694e23a1108ae8acc595fad50be01bc327fb7f4b4f0ce3884d34"
EXPECTED = {
    "scientific_entry_attempts":1, "original_result_parses":1,
    "saved_fd_recomputations":35, "selected_cross_rows":5,
    "curvature_diagnostics":1, "curvature_curve_evaluations":2,
    "fd_directions":5, "half_step_perturbations":10,
    "profile_construction_attempts":10,
    "core_solve_begin":10, "core_solve_complete":10,
    "richardson_estimates":5, "torch_import_requests":0,
    "neural_forward_backward":0, "optimizer_updates":0, "rng_calls":0,
}
CORE_UPPER = {
    "reduced_evaluation_attempts":430, "reduced_evaluations":430,
    "implicit_root_calls":440, "implicit_root_completions":440,
    "implicit_iterations":28160, "implicit_residual_evaluations":28600,
    "early_bisection_updates":400,
}
CORE_EXACT_FIELDS = ("reduced_evaluation_attempts","reduced_evaluations",
                     "implicit_root_calls","implicit_root_completions",
                     "early_bisection_updates")
