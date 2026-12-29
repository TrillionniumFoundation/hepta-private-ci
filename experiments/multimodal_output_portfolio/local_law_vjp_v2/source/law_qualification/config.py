"""Fixed menu and gates.  No candidate/reference execution at import."""
H = 0.0000152587890625  # 2**-16; never selected from results
ROOT_TOLERANCE = 4e-14
FD_ABS, FD_REL = 2e-7, 2e-6
IDENTITY_ABS, IDENTITY_REL = 2e-12, 2e-11
BISECTION_CAP = 96
SCIENTIFIC_SECONDS = 60.0
TRACE_BYTES = 8388608
RESULT_BYTES = 2097152
EXPECTED = {
    "reference_nodes": 147, "reference_implicit_roots": 141,
    "reference_closed_roots": 6, "reference_score_calls": 48,
    "vjp_attempts": 26, "vjp_returns": 18, "vjp_expected_rejections": 8,
    "log_attempts": 10, "log_returns": 8, "log_expected_rejections": 2,
    "brier_attempts": 10, "brier_returns": 8, "brier_expected_rejections": 2,
    "fd_coordinates": 75, "shared_batch_forwards": 7,
    "counterexample_profiles": 4,
}
UPPER = {"reference_h_evaluations": 13824, "reference_bisection_updates": 13536}
BASE_ORDER = ("constant_linear", "asymmetric4", "asymmetric8", "zero_atom", "zero_node")
CENTRAL_ORDER = ("asymmetric4", "asymmetric8")
DIRECT_FIELDS = ("additive_reward", "delta", "rho", "lam", "beta")
COUNTER_PROBABILITIES = (0.5, 0.25, 0.125, 0.0625)
COTANGENTS = (-1.5, 1.25)
CHAIN_POINT = (0.0, 0.0, 0.0)
