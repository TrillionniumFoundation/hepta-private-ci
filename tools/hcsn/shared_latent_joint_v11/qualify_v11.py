"""Frozen v1.1 link checks and the prescribed C04 controlled-law improvement."""
from fractions import Fraction as F
from jet import Jet
from bounds import pair_curve_bounds
from fixtures import make_case
from qualify import evaluate, encode
from link_bounds_v11 import (tight_pair_curve_bounds, fixed_payoff_ndu_bound,
                            frozen_feature_head_operator_bound)


def radical_nonnegative(pair, D):
    a, b = pair
    if D <= 0:
        raise ValueError("positive radical required")
    if b == 0:
        return a >= 0
    if a >= 0 and b >= 0:
        return True
    if a <= 0 and b <= 0:
        return False
    return a * a >= b * b * D if a >= 0 else b * b * D >= a * a


def qualify(menu, checks, pair_sink):
    pair_results = []
    for spec in menu["pair_cases"]:
        raw = tuple(tuple(F(a) for a in row) for row in spec["raw"])
        old, new = pair_curve_bounds(raw), tight_pair_curve_bounds(raw)
        for i in range(2):
            tag = spec["id"] + ":" + str(i)
            checks.eq(tag + ":floor_refines", new[i]["lower"] >= old[i]["lower"], True)
            checks.eq(tag + ":upper_refines", new[i]["value_upper"] <= old[i]["value_upper"], True)
            for field in ("first", "second", "score", "log_second"):
                checks.eq(tag + ":" + field, new[i][field] <= old[i][field], True)
            checks.eq(tag + ":nonnegative",
                      new[i]["lower"] > 0 and all(new[i][f] >= 0 for f in
                      ("value_upper", "first", "second", "score", "log_second")), True)
            checks.eq(tag + ":coherent_interval", new[i]["lower"] <= new[i]["value_upper"], True)
        checks.eq(spec["id"] + ":floors_sum", sum(a["lower"] for a in new) <= 1, True)
        pair_results.append((spec["id"], old, new))
        pair_sink.write(encode({"case_id": spec["id"], "raw_curve_bounds": raw,
                                "old": old, "tight": new,
                                "scope": "uniform-bound algorithm inputs, not observed point jets"}))
    large = next(x for x in pair_results if x[0] == "B01_large_primal")
    for i in range(2):
        checks.eq("large:" + str(i) + ":new_score", large[2][i]["score"] <= 2, True)
        checks.eq("large:" + str(i) + ":old_score", large[1][i]["score"], F(6000600))
        checks.eq("large:" + str(i) + ":ratio",
                  large[1][i]["score"] / large[2][i]["score"] >= 3000300, True)
    step = menu["controlled_law_step"]
    evaluations, endpoint_records = [], []
    for k, text in enumerate((step["t0"], step["t1"])):
        spec = {"id": "C04_gate_only", "K": 2, "M": 2,
                "theta": [text, "0", "0"], "x": "0"}
        evaluation = evaluate(make_case(spec))
        evaluations.append(evaluation)
        t = Jet.variable(text, 0, 3)
        w = F(1, 2) + t / (2 + t**2)
        mean = -F(3, 4) + w / 2
        variance = F(3, 32) + w * (1 - w) / 4
        prefix = "C04:endpoint:" + str(k)
        checks.jet(prefix + ":gate", evaluation["data"]["law"].w[0], w)
        checks.jet(prefix + ":mean", evaluation["mean"], mean)
        checks.jet(prefix + ":variance", evaluation["variance"], variance)
        checks.jet(prefix + ":normalization",
                   sum((a["q"] for a in evaluation["atoms"]), Jet.const(0, 3)),
                   Jet.const(1, 3))
        cov = evaluation["moments"]["covariance"]
        between = w * (1 - w) / 4
        for i in range(2):
            for j in range(2):
                expected = between + (F(3, 16) if i == j else 0)
                checks.jet(prefix + ":cov:" + str(i) + "," + str(j), cov[i][j], expected)
        checks.eq(prefix + ":exact_gate", w.v, (F(41, 66), F(42305, 67714))[k])
        coefficients = (cov[1][1], 2 * (cov[0][1] - cov[1][1]),
                        cov[0][0] + cov[1][1] - 2 * cov[0][1])
        expected = (variance + F(3, 32), Jet.const(F(-3, 8), 3), Jet.const(F(3, 8), 3))
        for j in range(3):
            checks.jet(prefix + ":portfolio_polynomial:" + str(j), coefficients[j], expected[j])
        endpoint_records.append(encode({
            "t": t.v, "gate": evaluation["data"]["law"].w,
            "atoms": evaluation["atoms"], "payoffs": evaluation["data"]["payoffs"],
            "mean": evaluation["mean"], "variance": evaluation["variance"],
            "ndu": evaluation["ndu"], "full_covariance": cov,
            "portfolio_variance_coefficients_in_b0": coefficients,
            "optimal_portfolio": (F(1, 2), F(1, 2))}))
    first, last = evaluations
    t0, t1 = F(step["t0"]), F(step["t1"])
    distance, beta, delta = t1 - t0, F(step["beta"]), F(step["delta"])
    w0, w1 = first["data"]["law"].w[0].v, last["data"]["law"].w[0].v
    dmean = last["mean"].v - first["mean"].v
    dvariance = last["variance"].v - first["variance"].v
    lower_credit = first["mean"].g[0]
    error_radius = beta * (-first["variance"].g[0]) / 4
    estimate = lower_credit + error_radius
    L = fixed_payoff_ndu_bound(1, 4, 9, delta, beta)["objective_second"]
    lower_gain = (estimate - error_radius) * distance - L * distance**2 / 2
    checks.eq("step:size", distance, F(step["step"]))
    checks.eq("step:positive_start", t0 > 0, True)
    checks.eq("step:end_below_one", t1 < 1, True)
    checks.eq("step:gate_increase", w1 > w0, True)
    checks.eq("step:mean_increase", dmean > 0, True)
    checks.eq("step:variance_decrease", dvariance < 0, True)
    checks.eq("step:lower_credit_positive", lower_credit > 0, True)
    checks.eq("step:error_radius_nonzero", error_radius > 0, True)
    checks.eq("step:estimate_minus_error", estimate - error_radius, lower_credit)
    checks.eq("step:S23_positive", lower_gain > 0, True)
    checks.eq("step:exact_mean_increase", dmean, F(step["expected_mean_increase"]))
    checks.eq("step:second_bound", L, F(611, 128))
    head_bound = frozen_feature_head_operator_bound(9, 1, delta, beta)
    checks.eq("head:conditional_operator_constant", head_bound["objective_second"], F(10557, 256))
    for j in (1, 2):
        checks.eq("step:other_parameter_gradient:" + str(j), first["ndu"]["g"][j], (F(0), F(0)))
    true_gradient = first["ndu"]["g"][0]
    D = first["ndu"]["positive_radical_squared"]
    checks.eq("step:true_gradient_lower",
              radical_nonnegative((true_gradient[0] - (estimate - error_radius), true_gradient[1]), D), True)
    checks.eq("step:true_gradient_upper",
              radical_nonnegative(((estimate + error_radius) - true_gradient[0], -true_gradient[1]), D), True)
    counts = {"pair_cases": len(pair_results), "pair_probabilities": 2 * len(pair_results),
              "controlled_law_endpoints": len(evaluations),
              "joint_atoms": sum(len(e["atoms"]) for e in evaluations),
              "component_atoms": sum(len(a["components"]) for e in evaluations for a in e["atoms"]),
              "prescribed_parameter_updates": 1}
    for name, value in counts.items():
        checks.eq("count:" + name, value, menu["expected_counts"][name])
    result = {"schema": "hepta.shared_latent_joint.c04_step.v1_1",
              "endpoints": endpoint_records, "same_fixed_payoff": True,
              "parameter_step": distance, "delta": delta, "beta": beta,
              "mean_gain": dmean, "variance_change": dvariance,
              "strict_ndu_gain_lower_by_monotonicity": dmean,
              "S23": {"gradient_estimate": estimate, "gradient_error_radius": error_radius,
                      "true_gradient_symbolic_pair": true_gradient, "positive_radical_squared": D,
                      "full_segment_second_bound": L, "strict_gain_lower": lower_gain,
                      "error_kind": "exact radical interval; not trained-critic residual"},
              "portfolio_scope": "b=(1/2,1/2) optimal for beta>=0; unique only for beta>0",
              "conditional_head_operator_theorem_constant": head_bound,
              "native_head_or_body_update_executed": False,
              "optimizer_steps": 0, "prescribed_parameter_updates": 1,
              "numeric_radical_evaluations": 0, "training_steps": 0}
    return encode(result), counts
