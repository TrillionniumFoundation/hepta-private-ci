"""The eight frozen feedback controls; real predictions go through Control."""
from fractions import Fraction as F

from . import gain
from .fixtures import artifact, function, replace_word


def f01(control, case):
    model = function(control.specifications, "U")
    outputs = control.readouts(case, "U", model)
    low, high = (tuple(row) for row in case["states"])
    q_low, _ = gain.encode_state(low)
    q_high, _ = gain.encode_state(high)
    control.check(q_low == (0,)*8 and q_high == (0, 1, 0, 0, 0, 0, 0, 0),
                  "literal_encoded_threshold_queries")
    step = F(outputs[1].drive_q24[0]-outputs[0].drive_q24[0], gain.Q)
    delta = F(high[1]-low[1], gain.Q)
    measured_ratio = step/delta
    mathematical = gain.bound(model)
    control.check(measured_ratio == gain.S and max(mathematical.head_lipschitz) == 2,
                  "rounded_staircase_is_not_two_lipschitz")
    return dict(gain=mathematical, physical_grid_ratio=measured_ratio,
                raw_origins=tuple(origin.identity for origin in outputs))


def f02(control, case):
    model = function(control.specifications, "U")
    result = gain.bound(model)
    control.check(result.admitted and max(result.gain_integers) == gain.Q
                  and max(result.noise_integers) == 2*gain.Q, "two_integer_guard_equalities")
    control.check(result.coupled_lipschitz == 2 and result.coupled_noise == F(1, gain.S),
                  "actual_word_derived_memory_bounds")
    control.check(result.alpha == gain.ALPHA and result.epsilon == gain.EPSILON,
                  "joint_feedback_bounds")
    radius = result.epsilon/(1-result.alpha)
    control.check(radius == F(773, 4194304) and radius < F(1, 16), "fixed_feedback_tube")
    boundary = F(27, 32)+gain.KAPPA*F(10, 3)
    control.check(boundary == 1 and not boundary < 1, "strict_contraction_boundary")
    control.check(result.alpha != F(27, 32) and result.epsilon != F(5, 4*gain.Q),
                  "fixed_drive_constants_not_reused")
    return dict(gain=result, asymptotic_radius=radius, threshold_alpha=boundary,
                fixed_drive_constants_not_used=True)


def f03(control, case):
    model = function(control.specifications, "H")
    result = gain.bound(model)
    control.check(not result.admitted and result.reason == "feedback_gain_budget"
                  and result.gain_integers[0] == 24*gain.Q
                  and result.noise_integers[0] == 30*gain.Q,
                  "high_gain_refused_before_cell_dispatch")
    control.check(result.head_lipschitz[0] == 48 and result.head_noise[0] == F(15, gain.S)
                  and result.alpha == F(99, 32), "high_gain_formula")
    outputs = control.readouts(case, "H", model)
    da = gain.LOCAL_COEFFICIENTS[0][3]
    derivative = F(25*da, 8*gain.Q)
    control.check(da == 11930877 and derivative == F(298271925, 134217728)
                  and derivative > 2, "actual_coefficient_ideal_derivative")
    return dict(gain=result, central_ideal_directional_derivative=derivative,
                raw_origins=tuple(origin.identity for origin in outputs),
                cell_dispatches=0, measured_trajectory_divergence=False)


def f04(control, case):
    model = function(control.specifications, "H", F(case["lambda_override"]))
    result = gain.bound(model)
    control.check(model.coupling == F(1, 24) and result.admitted,
                  "same_artifact_reduced_coupling")
    control.check(model.coupling*result.gain_integers[0] == gain.Q
                  and model.coupling*result.noise_integers[0] == F(5*gain.Q, 4),
                  "coupled_integer_budgets")
    control.check(result.coupled_lipschitz == 2
                  and result.coupled_noise == F(5, 8*gain.S), "coupled_memory_bounds")
    control.check(result.alpha == gain.ALPHA and result.epsilon <= gain.EPSILON,
                  "unchanged_common_feedback_contract")
    return dict(gain=result, common_alpha=gain.ALPHA, common_epsilon=gain.EPSILON,
                new_memory_predictions=0, original_receipt_projection_rewritten=False)


def f05(control, case):
    model = function(control.specifications, "N")
    result = gain.bound(model)
    control.check(result.admitted and all(x <= gain.Q for x in result.gain_integers)
                  and all(x <= 2*gain.Q for x in result.noise_integers),
                  "nonlinear_head_budgets")
    outputs = control.readouts(case, "N", model)
    values = tuple(origin.raw_logits_q24[0] for origin in outputs)
    control.check(2*values[1] != values[0]+values[2],
                  "actual_non_affine_first_head")
    return dict(gain=result, observed_first_head_words=values,
                raw_origins=tuple(origin.identity for origin in outputs),
                capacity_witness=True, semantic_utility_measured=False)


def f06(control, case):
    unit = function(control.specifications, "U")
    parsed = gain.decode(unit.artifact)
    words = (case["head0_active_word"], case["head0_pending_word"],
             case["head0_candidate_word"])
    variants = tuple(gain.Function(replace_word(unit.artifact, parsed.second, word), F(1))
                     for word in words)
    active, pending, candidate = variants
    bounds = tuple(gain.bound(value) for value in variants)
    control.check(words == (4090, 4093, 4096) and all(value.admitted for value in bounds),
                  "all_three_endpoints_satisfy_gain_and_noise")
    first_drive = max(gain.uniform_drive_drift(active, pending))
    last_drive = max(gain.uniform_drive_drift(active, candidate))
    control.check(first_drive*gain.Q == 12288 and last_drive*gain.Q == 24576,
                  "uniform_analytic_head_bounds")
    staged, accepted = gain.stage(active, active, pending)
    retained, rejected = gain.stage(active, staged, candidate)
    control.check(accepted.accepted and accepted.drift == F(9, 262144)
                  and accepted.drift <= gain.NU_H4, "first_whole_endpoint_admitted")
    control.check(not rejected.accepted and rejected.drift == F(18, 262144)
                  and rejected.drift > gain.NU_H4 and retained is pending,
                  "aggregate_refusal_preserves_pending")
    control.check(gain.functional_drift(pending, candidate) == accepted.drift,
                  "pending_increment_does_not_reset_active_anchor")
    for value in variants:
        item = gain.decode(value.artifact)
        control.check(item.weights[gain.DIM*item.hidden:item.second] == (0,)
                      and all(item.head_word(item.hidden, k) == 0 for k in range(4)),
                      "zero_hidden_and_head_bias_for_center_inference")
    control.check(len(set(words)) == 3 and all(0 <= word <= gain.S for word in words),
                  "different_unsaturated_endpoint_functions")
    return dict(bounds=bounds, accepted=accepted, rejected=rejected,
                pending_retained=retained.identity,
                analytic_center_logits=(0, 0, 0, 0),
                analytic_first_head_at_state_one=tuple(F(word, gain.S) for word in words),
                analytical_inference_not_new_model_readout=True,
                rust_head_edit_bound_calls=0, owner_publications=0)


def f07(control, case):
    word, output = case["initial_word"], []
    for _ in range(case["steps"]):
        ideal = min(F(1), max(F(0), F(1, 2*gain.Q)-F(word, 2*gain.Q)))
        rounded = ideal*gain.Q+F(1, 2)
        word = rounded.numerator//rounded.denominator
        output.append(word)
    control.check(tuple(output) == tuple(case["expected_words"]) == (1, 0),
                  "exact_scalar_rounding_cycle")
    return dict(scalar_evaluations=2, words=tuple(output), ideal_gain=F(1, 2),
                memory_or_hcsn_execution=False, unique_integer_fixed_point_claim=False)


def f08(control, case):
    before = control.factory_entries
    matrix = tuple(tuple(F(2) if a == r else F(0) for r in range(8)) for a in range(8))
    offset = (F(1),)+(F(-1),)*7
    unit = function(control.specifications, "U")
    observed = gain.bound(unit)
    changed = gain.Function(replace_word(unit.artifact, 0, 1), F(1))
    bad_heads = artifact(control.specifications["U"], heads_override=3)
    controls = (
        ("encoder_domain", lambda: gain.affine_domain(matrix, offset), "affine_encoder_domain"),
        ("coupling_domain", lambda: gain.Function(unit.artifact, F(-1, 8)), "nonnegative_coupling"),
        ("four_real_heads", lambda: gain.Function(bad_heads, F(1)), "four_real_feedback_heads"),
        ("stale_feature_gain", lambda: gain.verify_bound(changed, observed), "gain_function_identity"))
    control.check(tuple(item[0] for item in controls)
                  == tuple(item["name"] for item in case["negative_guards"]),
                  "four_registered_precondition_controls")
    refusals = []
    for name, operation, reason in controls:
        refusals.append(control.expect_value_error(name, operation, reason))
    control.check(control.factory_entries == before, "preconditions_make_no_rust_calls")
    return dict(expected_refusals=tuple(refusals), rust_calls=0,
                memory_artifact_api_refusal_claim=False, risk_or_authority_reset=False)


CASES = dict(zip(("F01", "F02", "F03", "F04", "F05", "F06", "F07", "F08"),
                 (f01, f02, f03, f04, f05, f06, f07, f08)))
