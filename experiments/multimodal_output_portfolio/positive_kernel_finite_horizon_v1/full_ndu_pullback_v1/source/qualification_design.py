"""Fixed pure matrix; constructing this table alone is NOT qualification."""
from fractions import Fraction as F


def cases():
    # The separate frozen harness retains requests/returns before assertions.
    # This source-only delivery does not execute either factory or harness.
    return (
        {"id": "P01", "case": "constant_children_exact_rational_root",
         "weights": (F(1), F(3)), "increments": (F(-1), F(1)),
         "children": (F(561, 2048), F(561, 2048)),
         "coefficients": (F(3, 32), F(1, 32), F(3, 16)),
         "exact_root": F(1, 4), "checks": ("all_nine_input_bars", "sum_children=1/D", "weight_and_increment_bars_zero")},
        {"id": "P02", "case": "risk_zero_linear_inverse_nonunit_raw_mass",
         "weights": (F(1), F(3)), "increments": (F(-1), F(1)),
         "children": (F(-1, 8), F(3, 8)),
         "coefficients": (F(1, 8), F(), F()),
         "exact_root": F(2, 9), "checks": ("mean_raw_weight_bars", "raw_scale_null_direction", "risk_amplitude_partial_not_forced_zero")},
        {"id": "P03", "case": "nine_coordinate_FD_two_steps",
         "weights": (F(3, 8), F(5, 8)), "increments": (F(-1), F(1)),
         "children": (F(1, 8), F(5, 8)),
         "coefficients": (F(3, 32), F(1, 32), F(3, 16)),
         "coordinate_order": ("w-", "w+", "x-", "x+", "v-", "v+", "rho", "kappa", "A"),
         "steps": (F(1, 1 << 12), F(1, 1 << 13)),
         "FD_check": "distance(interval central FD, interval analytic bar)<=2^-18",
         "new_strict_forward_calls": 37, "nonzero_amplitude_and_difference": True},
        {"id": "P04", "case": "both_event_parameter_edges",
         "reuse": "P03 baseline", "raw_weight_direction": (F(-1), F(1)),
         "increment_direction": (F(-1, 4), F(1, 3)),
         "checks": ("same_chain_equals_dot_all_four_partials", "dropping_either_edge_detected"),
         "not_the_standardized_sqrt_law": True},
        {"id": "P05", "case": "raw_vs_normalized_CE_common_log_shift",
         "values": (F(1, 4), F(1, 4)), "logs": (F(-1, 2), F(-1, 2)), "shift": F(2),
         "checks": ("raw_shift=-1/2", "normalized_shift=0", "value_bar_sum=seed", "raw_log_bar_sum=-seed/4")},
        {"id": "P06", "case": "supported_logsoftmax_and_common_logit_shift",
         "logits": (F(-1, 4), F(), None, F(1, 4), None), "temperature": F(4),
         "log_bars": (F(1, 7), F(-2, 7), F(), F(3, 7), F()),
         "coupled_inverse_temperatures": (F(4), F(8)),
         "coupled_values": (F(), F(1, 2)),
         "coupled_FD_steps": (F(1, 1 << 12), F(1, 1 << 13)),
         "checks": ("inactive_bars_exact_zero", "sum_logit_bars_contains_zero", "three_active_independent_formula",
                    "same_Q_feeds_values_and_logits", "alpha4_total_bar_equals_prior",
                    "alpha8_negative_partial_and_supnorm_lipschitz_exceeds_one")},
        {"id": "P07", "case": "nested_C0_action_context_DAG_shared_leaf",
         "rows": 2, "depth": 2, "fixed_fees": (F(1, 2000), F(9, 2000), F(18, 2000)),
         "checks": ("shared_child_bar_summed_once", "root_fee_not_divided_by_C0_D",
                    "terminal_fee_is_divided", "context_and_action_posteriors_distinct"),
         "fixture_builder": "nested_fixture in this frozen module",
         "joint_FD_steps": (F(1, 1 << 12), F(1, 1 << 13)),
         "joint_direction": "leaf.shared.value feeds both terminal children and row1 policy logit1",
         "FD_check": "distance(interval central FD, interval analytic bar)<=2^-18"},
        {"id": "P08", "case": "signed_seed_and_zero_seed",
         "reuse": "P03 baseline", "seeds": (F(-3, 2), F()),
         "checks": ("linearity_of_VJP", "no_positive_clipping_of_negative_seed")},
        {"id": "P09", "case": "pool_normalization",
         "pooled": (F(3), F(4)), "unit_bar": (F(1), F(-2)),
         "mask": (1, 0, 1), "epsilon": F(1, 1 << 40),
         "checks": ("norm5", "unit_radial_null_direction", "masked_hidden_row_zero")},
        {"id": "P10", "case": "rejections_and_projection",
         "reject": ("float_in_Fraction_API", "zero_raw_weight", "coincident_increments",
                    "failed_whole_box", "empty_CE_support", "cotangent_on_absent_action",
                    "cyclic_DAG", "unknown_terminal_kind", "inactive_normalization_branch"),
         "checks": ("typed_Fraction_tuple_Interval_projection_retained", "first_failure_not_retried")})


def nested_fixture():
    """Two exact rows, four C0 nodes, nested CE and a reused terminal input."""
    inputs = {"w-": F(3, 8), "w+": F(5, 8), "x-": F(-1), "x+": F(1),
        "rho": F(3, 32), "kappa": F(1, 32), "A": F(3, 16),
        "e": F(9, 2000), "r": F(18, 2000), "root": F(1, 2000),
        "critic": F(1, 2000), "zero": F(), "log0": F(),
        "leaf.shared.value": F(3, 10)}
    nodes = []
    for i in range(2):
        prefix = "row%d." % i
        inputs[prefix+"low"] = F(1, 10)+F(i, 20)
        inputs[prefix+"high"] = F(1, 2)+F(i, 20)
        inputs[prefix+"logit0"] = F(-1, 8)
        inputs[prefix+"logit1"] = F(1, 8)
        for key, input_name in (("low", prefix+"low"), ("shared", "leaf.shared.value"), ("high", prefix+"high")):
            nodes.append({"id": prefix+key, "op": "leaf", "input": input_name})
            nodes.append({"id": prefix+key+".net", "op": "subtract_fee",
                          "children": (prefix+key,), "fee": "e"})
        nodes.append({"id": prefix+"first", "op": "C0",
            "children": (prefix+"low.net", prefix+"shared.net"),
            "weights": ("w-", "w+"), "increments": ("x-", "x+"),
            "coefficients": ("rho", "kappa", "A"), "box": (F(-7, 20), F(1))})
        nodes.append({"id": prefix+"first.net", "op": "subtract_fee",
                      "children": (prefix+"first",), "fee": "r"})
        nodes.append({"id": prefix+"inner", "op": "normalized_CE",
            "children": (prefix+"first.net", prefix+"high.net"),
            "logs": ("log0", "log0"), "fee": "zero"})
        nodes.append({"id": prefix+"second", "op": "C0",
            "children": (prefix+"inner", prefix+"shared.net"),
            "weights": ("w-", "w+"), "increments": ("x-", "x+"),
            "coefficients": ("rho", "kappa", "A"), "box": (F(-7, 20), F(1))})
        nodes.append({"id": prefix+"second.current", "op": "subtract_fee",
                      "children": (prefix+"second",), "fee": "r"})
        nodes.append({"id": prefix+"second.net", "op": "subtract_fee",
                      "children": (prefix+"second.current",), "fee": "root"})
        nodes.append({"id": prefix+"value", "op": "controlled_CE",
            "children": (prefix+"high.net", prefix+"second.net"),
            "logits": (prefix+"logit0", "leaf.shared.value" if i == 1 else prefix+"logit1"),
            "temperature": F(4), "fee": "critic"})
    nodes.append({"id": "context", "op": "normalized_CE",
        "children": ("row0.value", "row1.value"), "logs": ("log0", "log0"), "fee": "zero"})
    return {"nodes": tuple(nodes), "inputs": inputs, "root": "context"}


def coupled_fixture(temperature):
    """Two direct values also serve as the same control-logit inputs."""
    return {"nodes": (
        {"id": "left", "op": "leaf", "input": "q0"},
        {"id": "right", "op": "leaf", "input": "q1"},
        {"id": "coupled", "op": "controlled_CE", "children": ("left", "right"),
         "logits": ("q0", "q1"), "temperature": temperature, "fee": "fee"}),
        "inputs": {"q0": F(), "q1": F(1, 2), "fee": F()}, "root": "coupled"}
