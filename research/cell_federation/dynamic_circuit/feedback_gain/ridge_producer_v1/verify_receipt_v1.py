"""Check every original public receipt field against the frozen finite request."""
from .bindings_v1 import hard_guard_binding, integer_candidate, proposal_binding
from .codec_v1 import (
    DRIVE_PROFILE, Q, Q12_PROFILE, RIDGE_PROFILE, S, SOLVER_PROFILE,
    binary64, decimal, digest, equal, fields, require)


def verify_receipt(receipt, request, source, candidate, after, targets):
    fields(receipt, ("request_digest", "state", "anchor_digest", "active_digest",
        "active_generation", "candidate_digest", "hard_guard_request_digest",
        "anchor_objective", "active_objective", "candidate_objective",
        "float_delta_l2_binary64_hex", "quantized_delta_l2_binary64_hex",
        "head_bound", "integer_constraints", "solver", "prepare_guards_wall_nanos",
        "finalize_wall_nanos", "objective_wall_nanos", "total_wall_nanos",
        "ridge_profile_digest", "solver_profile_digest", "f64_encoding",
        "wide_integer_encoding", "phase_wall_times_are_not_process_cpu"), "ridge_receipt_fields")
    require(receipt["f64_encoding"] == "16-lowercase-hex-binary64-bits"
            and receipt["wide_integer_encoding"] == "canonical-base10-string"
            and receipt["phase_wall_times_are_not_process_cpu"] is True,
            "ridge_original_lossless_encoding")
    expected_guard = hard_guard_binding(request, source, targets)
    equal({key:receipt[key] for key in ("anchor_digest", "active_digest",
        "active_generation", "candidate_digest", "hard_guard_request_digest",
        "ridge_profile_digest", "solver_profile_digest", "request_digest")},
        dict(anchor_digest=digest(source), active_digest=digest(source),
            active_generation=request["source"]["selected"]["generation"],
            candidate_digest=digest(candidate), hard_guard_request_digest=expected_guard,
            ridge_profile_digest=digest(RIDGE_PROFILE), solver_profile_digest=digest(SOLVER_PROFILE),
            request_digest=proposal_binding(request, source, after, expected_guard)),
        "ridge_receipt_full_source_request_binding")
    equal(receipt["state"], after, "ridge_receipt_original_state")
    origin_objective, _, _, _ = integer_candidate(source, source, targets)
    candidate_objective, raw_bounds, row, square_words = integer_candidate(source, candidate, targets)
    for name, expected in (("anchor_objective", origin_objective),
                           ("active_objective", origin_objective),
                           ("candidate_objective", candidate_objective)):
        fields(receipt[name], ("data", "anchor", "total"), "ridge_objective_fields")
        require(all(decimal(value, signed=True) >= 0 for value in receipt[name].values()),
                "ridge_objective_i128_domain")
        equal(receipt[name], expected, "ridge_actual_integer_objective")
    equal(receipt["head_bound"], dict(source_weights_digest=digest(source),
        candidate_weights_digest=digest(candidate), quantization_digest=digest(Q12_PROFILE),
        drive_profile_digest=digest(DRIVE_PROFILE),
        raw_logit_delta_bound_q24=raw_bounds, drive_delta_bound_q24=raw_bounds+[0]),
        "ridge_complete_actual_integer_head_bound")
    equal(receipt["integer_constraints"], [row], "ridge_actual_integer_hard_guard")
    require(max(raw_bounds) <= 4*S and row["maximum_absolute_residual_q24"] <= 2*S
            and square_words <= 9, "ridge_all_original_integer_budgets")
    require(all(0 <= binary64(receipt[key]) <= 3/S for key in (
        "float_delta_l2_binary64_hex", "quantized_delta_l2_binary64_hex")),
        "ridge_original_pre_post_float_L2_gates")
    solver = fields(receipt["solver"], ("feature_width_with_bias", "output_bits",
        "maximum_relative_residual_binary64_hex", "factor_wall_nanos", "solve_wall_nanos",
        "diagnostic_wall_nanos"), "ridge_solver_fields")
    equal({key:solver[key] for key in ("feature_width_with_bias", "output_bits")},
          dict(feature_width_with_bias=2, output_bits=4), "ridge_actual_solver_shape")
    require(0 <= binary64(solver["maximum_relative_residual_binary64_hex"]) <= 1e-10,
            "ridge_original_backward_diagnostic")
    total = decimal(receipt["total_wall_nanos"])
    for key in ("prepare_guards_wall_nanos", "finalize_wall_nanos", "objective_wall_nanos"):
        require(decimal(receipt[key]) <= total, "ridge_phase_wall_range")
    for key in ("factor_wall_nanos", "solve_wall_nanos", "diagnostic_wall_nanos"):
        require(decimal(solver[key]) <= total, "ridge_solver_phase_wall_range")
    # These are nested phase observations, never process CPU or an additive
    # complete lifecycle cost. Original float bit strings remain untouched.
    if candidate != source:
        require(decimal(origin_objective["total"], signed=True)
                - decimal(candidate_objective["total"], signed=True) >= 24*Q,
                "ridge_exact_integer_objective_improvement")
    return dict(actual_objective=candidate_objective, raw_bounds=tuple(raw_bounds),
        quantized_word_delta_squared=square_words, solver_method="one_fresh_cholesky",
        internal_calls_are_source_derived_not_release_telemetry=True)
