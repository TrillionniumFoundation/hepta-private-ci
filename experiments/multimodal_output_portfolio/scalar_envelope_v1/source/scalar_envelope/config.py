"""Predeclared gradient qualification; no outcome-dependent selection."""
FIELDS = ("budget", "deadline_probability", "dt", "discount",
          "utility_curvature", "risk_weight", "service_cost")
BASE_ROWS = (
    ("nominal", (1.0, .35, .5, .4, .15, .3, .15)),
    ("different_driver", (1.5, .6, .25, .7, .05, .2, .2)),
    ("left_boundary", (1.75, .45, .75, .6, .1, .1, .9)),
    ("zero_cost", (.8, .55, .4, .5, .1, .15, 0.0)),
)
FD_STEP = 2**-16
THETA_FD_STEP = 2**-14
FD_ATOL, FD_RTOL = 2e-7, 2e-6
CHAIN_ATOL, CHAIN_RTOL = 2e-12, 2e-11
SEAM_LOCATION_TOLERANCE = 2e-8
SOFT_SECONDS = 120
TRACE_CAP = 8*1024*1024
EVENT_CAP = 65536
REPORT_CAP = 1024*1024
CHECK_CAP = 160
BATCH_COTANGENT = (-1.25, .5, 2.0, -.75, 1.5)
SCALAR_COTANGENT = -1.75
ENCODER_COTANGENT = (-1.0, .75, 1.5)
ENCODER_X = ((1.0,0.0), (0.0,1.0), (1.0,-1.0))
ENCODER_BASE = (
    (1.0,.35,.5,.4,.15,.3,.15),
    (1.5,.6,.25,.7,.05,.2,.2),
    (1.2,.45,.6,.55,.12,.18,.3),
)
ENCODER_THETA = (.1,-.15,.05)
ENCODER_SCALE = 1/16
EXPECTED = {
    "fixture_builds":1, "fixture_curve_evals":2,
    "scientific_entry_attempts":1, "torch_import_requests":1,
    "core_solve_begin":102, "core_solve_complete":102,
    "envelope_begin":14, "envelope_complete":14,
    "torch_value_forward_begin":3, "torch_value_forward_complete":3,
    "torch_value_row":9,
    "torch_value_backward_begin":3, "torch_value_backward_complete":3,
    "profile_fd_coordinates":35, "profile_fd_perturbations":70,
    "encoder_fd_coordinates":3, "encoder_fd_perturbations":6,
    "encoder_fd_profile_solves":18,
    "encoder_linear_forward":1, "encoder_backward":2, "autograd_calls":4,
    "optimizer_updates":0, "rng_calls":0,
}
CORE_UPPER = {
    "reduced_evaluation_attempts":4386, "reduced_evaluations":4386,
    "implicit_root_calls":4488, "implicit_root_completions":4488,
    "implicit_iterations":287232, "implicit_residual_evaluations":291720,
    "early_bisection_updates":4080,
}
