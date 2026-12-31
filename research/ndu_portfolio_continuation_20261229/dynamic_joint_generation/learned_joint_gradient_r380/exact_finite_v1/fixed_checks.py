"""Independent forward jets and finite analytic checks; SOURCE_ONLY."""
from fractions import Fraction as Q
from rational_jet import constant, variable, DIMENSION

def basis(entries):
    out = [Q(0)] * DIMENSION
    for i, v in entries.items():
        out[i] = Q(v)
    return tuple(out)

def run(graph, values, records, reverse, work, menu, check):
    def same_jet(jet, value, derivative, label):
        check(jet.value == Q(value), label + ".value")
        check(jet.derivative == derivative, label + ".complete_jacobian")

    same_jet(graph["encoder"], 0, basis({0: 1}), "complete_initial_encoder")
    for k, z in enumerate(graph["transitions"]):
        same_jet(z, Q(k, 8), basis({0: Q(1, 2), 2: Q(1, 64)}), "transition." + str(k))
    for k, node in enumerate(graph["nodes"][:2]):
        p0_d = basis({0: Q(1, 64), 1: Q(k + 1, 64), 2: Q(1, 2048)})
        same_jet(node["p"][0], Q(1, 4), p0_d, "lower.p0." + str(k))
        same_jet(node["p"][1], Q(3, 4), tuple(-x for x in p0_d), "lower.p1." + str(k))
        for i in range(2):
            same_jet(node["cost"][i], Q(1, 4),
                basis({0: Q(1, 128), 2: Q(1, 4096), 3: Q(2 + i + k, 128)}),
                "lower.cost." + str((k, i)))
            same_jet(node["gamma"][i], 1, basis({7: Q(1, 32)}),
                     "lower.gamma." + str((k, i)))
        same_jet(node["outside_reward"], Q(-11, 16) if k == 0 else Q(-3, 16),
                 basis({0: Q(1, 256), 2: Q(1, 8192), 8: Q(1, 64)}), "lower.reward." + str(k))
        same_jet(node["h_slope"], 2,
                 basis({0: Q(1, 128), 2: Q(1, 4096), 6: Q(1, 16)}), "lower.H." + str(k))
    same_jet(graph["leaves"]["G0"], Q(-5, 2), basis({4: Q(1, 8)}), "terminal0")
    same_jet(graph["leaves"]["G1"], Q(-1, 2), basis({4: Q(-1, 16)}), "terminal1")

    root = graph["nodes"][2]
    for index, (h, b1, b2) in enumerate(graph["labels"]):
        r = Q(1, 4) if h == 0 else Q(3, 4)
        f1, f2 = (r if b1 else 1 - r), (r if b2 else 1 - r)
        wd = basis({0: Q(1 if h == 0 else -1, 16),
                    1: Q(1 if h == 0 else -1, 8)})
        r1d = basis({0: Q(1, 32) if h == 0 else Q(1, 64),
                     2: Q(1, 16) if h == 0 else Q(-1, 8)})
        r2d = basis({0: Q(1, 64) if h == 0 else Q(-1, 32),
                     2: Q(-1, 16) if h == 0 else Q(1, 16)})
        d = tuple(wd[j] * f1 * f2 + Q(1, 2) * (r1d[j] if b1 else -r1d[j]) * f2
                  + Q(1, 2) * f1 * (r2d[j] if b2 else -r2d[j])
                  for j in range(DIMENSION))
        same_jet(root["p"][index], Q(1, 2) * f1 * f2, d, "joint.p." + str(index))
        check(root["children"][index] == "U" + str(b1), "actual_next_state." + str(index))
        same_jet(root["cost"][index], Q(1, 4) + Q(b1 + b2, 2) + Q(b1, 4),
                 basis({0: Q(1, 256), 3: Q(1 + h + b1 + 2 * b2, 128)}), "joint.cost." + str(index))
        same_jet(root["gamma"][index], 1, basis({7: Q(1, 64)}), "joint.gamma." + str(index))
    same_jet(root["outside_reward"], Q(-1, 64), basis({0: Q(1, 128), 8: Q(1, 128)}), "root.reward")
    same_jet(root["h_slope"], 2, basis({0: Q(1, 64), 5: Q(1, 8)}), "root.H")

    jets = dict(graph["leaves"])
    jet_records = {}
    for node in graph["nodes"]:
        y = [g * jets[child] - c for child, g, c in zip(node["children"], node["gamma"], node["cost"])]
        mu = sum((p * yi for p, yi in zip(node["p"], y)), constant(0, work))
        second = sum((p * yi * yi for p, yi in zip(node["p"], y)), constant(0, work))
        variance = second - mu * mu
        psi = (1 + variance / node["delta"]).positive_sqrt_at(node["declared_psi"])
        f = mu - node["beta"] * node["delta"] * (psi - 1)
        jets[node["name"]] = (f + node["outside_reward"]) / node["h_slope"]
        jet_records[node["name"]] = dict(mean=mu, variance=variance, F=f)
        check(jets[node["name"]].value == values[node["name"]], "forward_reverse_value." + node["name"])
    expected_gradient = tuple(Q(x) for x in menu["expected_root_gradient"])
    for j in range(DIMENSION):
        check(jets["R"].derivative[j] == reverse["gradient"][j], "independent_gradient." + str(j))
        check(reverse["gradient"][j] == expected_gradient[j], "closed_form_gradient." + str(j))
    for name, expected in menu["expected_values"].items():
        check(values[name] == Q(expected), "closed_form_value." + name)
    for name, expected in menu["expected_value_adjoints"].items():
        check(reverse["value_adjoint"][name] == Q(expected), "shared_node_adjoint." + name)
    for name in ("U0", "U1"):
        check(records[name]["q"] == (Q(19, 64), Q(45, 64)), "lower_exact_q." + name)
        check(records[name]["ell"] == (Q(-51, 32), Q(17, 32)), "lower_exact_law." + name)
    check(records["R"]["variance"] == Q(5, 32), "joint_full_covariance")
    merged = []
    for b1, b2 in ((0, 0), (0, 1), (1, 0), (1, 1)):
        indices = [i for i, (_, x, y) in enumerate(graph["labels"]) if (x, y) == (b1, b2)]
        p = sum((root["p"][i].value for i in indices), Q(0))
        dp = tuple(sum((root["p"][i].derivative[j] for i in indices), Q(0)) for j in range(DIMENSION))
        posterior = tuple(sum((root["p"][i].value / p *
                              (root["p"][i].derivative[j] / root["p"][i].value)
                              for i in indices), Q(0)) for j in range(DIMENSION))
        for j in range(DIMENSION):
            check(p * posterior[j] == dp[j], "posterior_score." + str((b1, b2, j)))
        merged.append(dict(event=(b1, b2), p=p, dp=dp, posterior_score=posterior))
    check(tuple(x["p"] for x in merged) == (Q(5, 16), Q(3, 16), Q(3, 16), Q(5, 16)),
          "joint_marginalization")
    for k in range(8):
        direct_logit = sum((records["R"]["ell"][i] * root["p"][i].value *
                            (Q(int(i == k)) - root["p"][k].value)
                            for i in range(8)), Q(0))
        check(direct_logit == root["p"][k].value * records["R"]["ell"][k],
              "softmax_law_identity." + str(k))

    initial0, initial1 = Q(1, 4), Q(3, 4)
    initial_law = (values["U0"] - values["U1"]) / 16
    fixed_initial_gradient = tuple(initial0 * jets["U0"].derivative[j] +
                                   initial1 * jets["U1"].derivative[j] for j in range(DIMENSION))
    law_jet = constant(initial0, work) + variable(8, work) / 16
    actual_initial_jet = law_jet * jets["U0"] + (1 - law_jet) * jets["U1"]
    check(initial_law == Q(-1, 64), "initial_law_analytic")
    for j in range(DIMENSION):
        check(actual_initial_jet.derivative[j] == fixed_initial_gradient[j] +
              (initial_law if j == 8 else 0), "initial_law_credit." + str(j))

    negatives = []
    def negative(name, detected):
        check(bool(detected), "negative." + name)
        negatives.append(dict(name=name, expected_failure_detected=True))
    for role, coordinate in (("law", 1), ("cost", 3), ("h_direct", 5)):
        negative("OMIT_" + role.upper(), reverse["roles"][role][coordinate] != 0)
    negative("OMIT_ENCODER", reverse["gradient"][0] != 0)
    delta, v = Q(1, 4), records["U0"]["variance"]
    negative("MIX_DELTA_PARAMETERIZATION", delta * delta + v != delta * (delta + v))
    indices00 = [i for i, (_, b1, b2) in enumerate(graph["labels"]) if b1 == b2 == 0]
    wrong_score = sum((root["p"][i].derivative[1] / root["p"][i].value for i in indices00), Q(0))
    negative("UNWEIGHTED_LATENT_SCORE", wrong_score != merged[0]["posterior_score"][1])
    p_boundary, dp_boundary, y_boundary = (Q(0), Q(1)), (Q(1), Q(-1)), (Q(-1), Q(0))
    boundary_mu = sum((p * y for p, y in zip(p_boundary, y_boundary)), Q(0))
    direct_boundary = sum((dy * y for dy, y in zip(dp_boundary, y_boundary)), Q(0))
    occupied_score = sum((p * (y - boundary_mu) * (dp / p)
                          for p, dp, y in zip(p_boundary, dp_boundary, y_boundary) if p > 0), Q(0))
    negative("SCORE_AT_ZERO_SUPPORT", direct_boundary != occupied_score)
    h = Q(1, 16)
    tie_right = max(h, -h) / h
    tie_left = max(-h, h) / (-h)
    negative("CLASSICAL_GRADIENT_AT_TIE", tie_right != tie_left)
    theta0 = Q(1)
    moving_optimum_slope = ((theta0 + h) - theta0) / h
    held_action_partial = (theta0 - theta0) / h
    negative("IGNORE_MOVING_CONSTRAINT", moving_optimum_slope != held_action_partial)
    check([x["name"] for x in negatives] == menu["negative_ids"], "fixed_negative_menu")
    portfolio = []
    for alpha_text in menu["portfolio_allocations"]:
        a = Q(alpha_text)
        outcomes = (Q(0), -a, -(1 - a), Q(-1))
        mu = sum(outcomes, Q(0)) / 4
        v = sum(((x - mu) ** 2 for x in outcomes), Q(0)) / 4
        check(mu == Q(-1, 2), "portfolio_equal_mean." + alpha_text)
        check(v == Q(1, 8) + (a - Q(1, 2)) ** 2 / 2, "portfolio_variance." + alpha_text)
        check(v >= Q(1, 8) and ((v == Q(1, 8)) == (a == Q(1, 2))), "portfolio_unique_grid." + alpha_text)
        portfolio.append(dict(alpha=a, mean=mu, variance=v))
    return dict(forward_root=jets["R"], forward_records=jet_records, merged_joint=merged,
                negatives=negatives, portfolio=portfolio, initial_law_credit=initial_law,
                initial_objective="conditional mean; not a new mixed risk",
                forward_risk_base_evaluations=3, linear_H_divisions=3,
                declared_radical_derivatives=3, root_solves=0, isqrt_calls=0,
                continuum_portfolio_uniqueness_source="proof A9, not five-point inference")
