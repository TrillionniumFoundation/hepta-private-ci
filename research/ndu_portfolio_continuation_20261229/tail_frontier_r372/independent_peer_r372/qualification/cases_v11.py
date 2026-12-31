"""Unexecuted fixed inputs and hand-derived exact expectations, 16 valid + 12 reject."""
from copy import deepcopy


PROFILE = "real_h=(1+rho_pref*h_delta)*v+lambda*h_delta*logcosh(v)"


def h_expected(value, slope, lip):
    return {"value": value, "slope": slope, "inverse_lipschitz": lip,
            "profile": PROFILE, "exp_logcosh_root_calls": 0,
            "machine_implementation_qualified": False}


def base_stage():
    return {"reward": ["-1", "1"], "gamma": ["0", "2"],
            "cost": ["1/2", "1"], "beta": "1/4", "risk_delta": "2",
            "h": {"rho_pref": "1", "lambda": "1/2", "delta": "2",
                  "clock_contract": "risk_delta_equal_h_delta"}, "stop": None}


def layer(index, value, cont, stop, payoff, argument, envelope):
    return {"layer": index, "kind": "common_policy_box", "value": value,
            "continue": cont, "stop": stop, "payoff": payoff,
            "outer_argument": argument, "h_enclosure": envelope}


def budget_expected(value, layers):
    return {"value": value, "layers": layers, "risk_evaluations": 0,
            "transcendental_or_root_evaluations": 0,
            "uniform_semantic_bounds_verified": False,
            "strict_actual_budget_decrease_verified": False}


def fixed_cases():
    rows = []

    def good(name, function, args, expected):
        rows.append({"name": name, "function": function, "args": args,
                     "expected": expected})

    def bad(name, function, args, message):
        rows.append({"name": name, "function": function, "args": args,
                     "reject": {"type": "ValueError", "message": message}})

    good("H1_positive_nonlinear", "h_profile_box", [["2", "4"], "1", "1/2", "2"],
         h_expected(["1/2", "2"], ["2", "4"], "1/2"))
    good("H2_negative_nonlinear", "h_profile_box", [["-4", "-2"], "1", "1/2", "2"],
         h_expected(["-2", "-1/2"], ["2", "4"], "1/2"))
    good("H3_cross_zero", "h_profile_box", [["-4", "2"], "1", "1/2", "2"],
         h_expected(["-2", "1"], ["2", "4"], "1/2"))
    good("H4_lambda_zero", "h_profile_box", [["-3", "5"], "1/2", "0", "2"],
         h_expected(["-3/2", "5/2"], ["2", "2"], "1/2"))
    good("H5_zero_clock_math_domain", "h_profile_box", [["-3", "2"], "-3", "7", "0"],
         h_expected(["-3", "2"], ["1", "1"], "1"))
    good("H6_zero_argument", "h_profile_box", [["0", "0"], "1", "3/2", "1"],
         h_expected(["0", "0"], ["1/2", "7/2"], "2"))
    good("H7_near_strict_boundary", "h_profile_box", [["-1", "1"], "1", "31/16", "1"],
         h_expected(["-16", "16"], ["1/16", "63/16"], "16"))

    e = h_expected(["-9/4", "1/4"], ["2", "4"], "1/2")
    e.update({"risk_interval": ["-3", "1"], "cost_interval": ["1/2", "3/2"],
              "outer_argument": ["-9/2", "1/2"]})
    good("C1_fee_once", "continue_value_box",
         [["-3", "1"], ["1/2", "3/2"], "1", "1/2", "2"], e)
    e = h_expected(["-1", "-1"], ["1", "1"], "1")
    e.update({"risk_interval": ["-1", "-1"], "cost_interval": ["0", "0"],
              "outer_argument": ["-1", "-1"]})
    good("C2_zero_fee_identity", "continue_value_box",
         [["-1", "-1"], ["0", "0"], "0", "0", "1"], e)

    terminal = {"layer": 0, "kind": "terminal", "value": ["-2", "1"]}
    good("B0_terminal_only", "budget_boxes", [[], ["-2", "1"]],
         budget_expected(["-2", "1"], [terminal]))
    terminal = {"layer": 1, "kind": "terminal", "value": ["-2", "1"]}
    row = layer(0, ["-3", "5/4"], ["-3", "5/4"], None,
                ["-5", "3"], ["-6", "5/2"],
                h_expected(["-3", "5/4"], ["2", "4"], "1/2"))
    good("B1_signed_product", "budget_boxes", [[base_stage()], ["-2", "1"]],
         budget_expected(["-3", "5/4"], [row, terminal]))
    stop_stage = base_stage()
    stop_stage["stop"] = ["-4", "3"]
    stop_row = deepcopy(row)
    stop_row["value"] = ["-4", "3"]
    stop_row["stop"] = ["-4", "3"]
    good("B2_STOP_is_common_hull", "budget_boxes", [[stop_stage], ["-2", "1"]],
         budget_expected(["-4", "3"], [stop_row, terminal]))
    first = {"reward": ["1", "1"], "gamma": ["1/2", "1"],
             "cost": ["1/4", "1/2"], "beta": "1/4", "risk_delta": "1",
             "h": {"rho_pref": "1", "lambda": "1/2", "delta": "2",
                   "clock_contract": "separately_frozen"}, "stop": ["-3/4", "-1/2"]}
    last = {"reward": ["0", "0"], "gamma": ["1", "1"], "cost": ["0", "0"],
            "beta": "0", "risk_delta": "1", "h": {"rho_pref": "1", "lambda": "0",
            "delta": "1", "clock_contract": "risk_delta_equal_h_delta"}, "stop": None}
    layers = [layer(0, ["-3/4", "1/4"], ["-1/4", "1/4"], ["-3/4", "-1/2"],
                    ["0", "3/4"], ["-1/2", "1/2"],
                    h_expected(["-1/4", "1/4"], ["2", "4"], "1/2")),
              layer(1, ["-1", "-1/2"], ["-1", "-1/2"], None,
                    ["-2", "-1"], ["-2", "-1"],
                    h_expected(["-1", "-1/2"], ["2", "2"], "1/2")),
              {"layer": 2, "kind": "terminal", "value": ["-2", "-1"]}]
    good("B3_two_layers_separate_clocks", "budget_boxes", [[first, last], ["-2", "-1"]],
         budget_expected(["-3/4", "1/4"], layers))
    good("M1_nontrivial_threshold", "sufficient_tail_mass", ["1/10", "2", "3", "1/2", "1/4"], "2/35")
    good("M2_zero_span_zero_tolerance", "sufficient_tail_mass", ["0", "1", "1", "0", "1"], "1")
    good("M3_cap_one", "sufficient_tail_mass", ["10", "1", "1", "1", "0"], "1")

    bad("X1_reject_float", "h_profile_box", [[0.0, "1"], "1", "0", "1"], "exact rational input required")
    bad("X2_reject_bool", "h_profile_box", [["0", "1"], True, "0", "1"], "exact rational input required")
    bad("X3_reject_reversed", "h_profile_box", [["1", "0"], "1", "0", "1"], "ordered interval required")
    bad("X4_reject_negative_lambda", "h_profile_box", [["0", "1"], "1", "-1", "1"], "lambda and h clock must be nonnegative")
    bad("X5_reject_negative_clock", "h_profile_box", [["0", "1"], "1", "0", "-1"], "lambda and h clock must be nonnegative")
    bad("X6_reject_zero_global_slope", "h_profile_box", [["0", "1"], "1", "2", "1"], "strict global monotonicity requires a>0")
    s = base_stage()
    s["gamma"] = ["-1", "1"]
    bad("X7_reject_negative_gamma", "budget_boxes", [[s], ["-2", "1"]], "nonnegative continuation multipliers required")
    s = base_stage()
    s["risk_delta"] = "1"
    bad("X8_reject_clock_mismatch", "budget_boxes", [[s], ["-2", "1"]], "bound risk/h clocks differ from declared contract")
    s = base_stage()
    s["beta"] = "-1"
    bad("X9_reject_negative_beta", "budget_boxes", [[s], ["-2", "1"]], "simplex risk profile beta>=0, delta>0 required")
    s = base_stage()
    s["risk_delta"] = "0"
    bad("X10_reject_zero_risk_clock", "budget_boxes", [[s], ["-2", "1"]], "simplex risk profile beta>=0, delta>0 required")
    bad("X11_reject_horizon_4097", "budget_boxes", [[base_stage()] * 4097, ["-2", "1"]], "finite reference horizon exceeds 4096")
    s = base_stage()
    del s["h"]["clock_contract"]
    bad("X12_reject_implicit_clock", "budget_boxes", [[s], ["-2", "1"]], "explicit immutable clock contract required")
    return rows
