"""Complete fixed registry. Only an admitted runtime may call produce()."""
from fractions import Fraction
import hashlib
import json
import physical_model as P
import gplus_kernel as G
import q4_boxes as B
import q4_control as C
import q4_directions as D

F = Fraction
Z, O = F(0), F(1)
INPUT_SHA = C.INPUT_SHA
FILE_CAP = 32 << 20


def registry(raw):
    B.need(type(raw) is bytes and hashlib.sha256(raw).hexdigest() == INPUT_SHA,
           "Complete frozen physical input bytes")
    data = json.loads(raw.decode("utf-8"))
    def q(word):
        B.need(type(word) is dict and set(word) == {"q"}, "Explicit input rational")
        pair = word["q"]
        B.need(type(pair) is list and len(pair) == 2 and all(type(x) is str for x in pair),
               "Canonical input pair")
        value = F(int(pair[0]), int(pair[1]))
        B.need(pair == [str(value.numerator), str(value.denominator)], "Reduced input")
        return value
    expected = [("baseline", (Z, Z, Z))]
    for j in range(3):
        for denominator in (64, 128):
            for name, sign in (("plus", 1), ("minus", -1)):
                theta = tuple(F(sign, denominator) if i == j else Z for i in range(3))
                expected.append(("theta" + str(j + 1) + "_" + name + "_1_" + str(denominator), theta))
    actual = tuple((item["id"], tuple(q(x) for x in item["theta"])) for item in data["theta_registry"])
    B.need(actual == tuple(expected), "All thirteen fixed points, unchanged order")
    return actual


def residuals(graph, own, optimal):
    """A valid full-action own-policy residual, not an optimal-child surrogate."""
    nodes, bound = {}, Z
    for key in own["node_order"]:
        row = own["rows"][key]
        advantage = tuple((x["action"], B.sub(x["value"], row["value"])) for x in row["actions"])
        epsilon = max(Z, max(x["value"][1] - row["value"][0] for x in row["actions"]))
        weight = F(graph["nodes"][key]["k"]) + sum((graph["gamma"] ** j
                  for j in range(graph["nodes"][key]["n"] + 1)), Z)
        nodes[key] = {"own_value": row["value"], "all_action_advantages": advantage,
                      "residual_upper": epsilon, "potential_weight": weight}
        bound = max(bound, epsilon)
    Cmax = F(86, 25)
    direct = optimal["root"][1] - own["root"][0]
    B.need(direct >= 0, "Feasible own lower never exceeds certified optimal upper")
    gap = (max(Z, optimal["root"][0] - own["root"][1]), min(direct, Cmax * bound))
    B.box(gap)
    return {"schema": "ndu.q4.full-action-own-residual.v1", "nodes": nodes,
            "epsilon_upper": bound, "C": Cmax, "root_gap": gap,
            "optimal_root": optimal["root"], "own_root": own["root"],
            "tolerance": F(1, 1000),
            "status": "EPSILON_CERTIFIED" if gap[1] <= F(1, 1000) else "BUDGET_HOLD",
            "scope": "All finite history actions; not shared-neural-actor or global theta optimality"}


def supplementary(budget, guard):
    h, beta = F(1, 4), F(1, 2)
    values = (F(-1), F(-1, 2), F(-1, 2), Z)
    minus = (F(1, 8), F(3, 8), F(3, 8), F(1, 8))
    plus = (F(3, 8), F(1, 8), F(1, 8), F(3, 8))
    records = []
    for name, p in (("minus", minus), ("plus", plus)):
        guard()
        mean = sum((p[i] * values[i] for i in range(4)), Z)
        variance = sum((p[i] * (values[i] - mean) ** 2 for i in range(4)), Z)
        proof = G.point(p, values, h, beta, budget, row_id="Q6/" + name)
        records.append({"id": name, "p": p, "values": values, "mean": mean, "variance": variance,
                        "bit_marginals": (p[1] + p[3], p[2] + p[3]), "risk": proof})
    lower_risk = B.from_kernel_interval(records[0]["risk"]["value"])
    higher_risk = B.from_kernel_interval(records[1]["risk"]["value"])
    difference = B.sub(lower_risk, higher_risk)
    B.need(difference[0] > 0 and records[0]["mean"] == records[1]["mean"] == F(-1, 2),
           "Strict correlation-only risk difference, equal means and marginals")
    guard()
    boundary = G.point((F(1, 2), F(1, 2)), (F(-3), Z), O, F(2), budget,
                       row_id="supplement/support_boundary")
    B.need(boundary["certificate"]["active_indices"] == [0], "Separate truncated support")
    tau_lo = F(*map(int, boundary["value_root"]["lower"]))
    tau_hi = F(*map(int, boundary["value_root"]["upper"]))
    B.need(0 < tau_lo <= tau_hi and F(*map(int, boundary["value_root"]["radicand"])) == 3,
           "The retained single root also encloses tau=sqrt(3) for this fixed row")
    boundary_gradient = {"q": (O, Z), "tau": (tau_lo, tau_hi),
                         "law_gauge": "ell_i=-(q_i/p_i)^2/(2*tau)",
                         "law": ((-2 / tau_lo, -2 / tau_hi), (Z, Z)),
                         "high_softmax_logit": (O / (2 * tau_hi), O / (2 * tau_lo)),
                         "fixed_h_beta": True}
    guard()
    inside = G.point((F(1, 2), F(1, 2)), (Z, F(-1)), h, beta, budget,
                     row_id="supplement/random_fee_inside")
    guard()
    no_fee = G.point((F(1, 2), F(1, 2)), (Z, Z), h, beta, budget,
                     row_id="supplement/random_fee_outside")
    outside = B.sub(B.from_kernel_interval(no_fee["value"]), B.point(F(1, 2)))
    random_gap = B.sub(outside, B.from_kernel_interval(inside["value"]))
    B.need(random_gap[0] > 0, "Random post fee cannot be moved outside G+")
    return {"schema": "ndu.q4.supplementary.v1", "correlation": tuple(records),
            "correlation_only_difference": difference, "support_boundary": boundary,
            "support_boundary_derivatives": boundary_gradient,
            "support_boundary_scope": "Separate beta=2 row; no primary positive-support gradient claim",
            "random_fee_inside": inside, "random_fee_no_fee": no_fee,
            "random_fee_outside": outside, "random_fee_difference": random_gap}


def hint_gap(graph, optimal, selected):
    rows, sigma = {}, Z
    B.need(selected["choices"] == optimal["choices"], "The displayed hint is re-evaluated as one complete policy")
    for key in optimal["node_order"]:
        row = optimal["rows"][key]
        chosen = next(a for a in row["actions"] if a["action"] == selected["choices"][key])
        defect = max(a["value"][1] for a in row["actions"]) - chosen["value"][0]
        B.need(defect >= 0, "Full-action planning defect enclosure")
        rows[key] = {"selected_action": chosen["action"], "optimal_operand_action_value": chosen["value"],
                     "sigma_upper": defect}
        sigma = max(sigma, defect)
    upper = min(optimal["root"][1] - selected["root"][0], F(86, 25) * sigma)
    B.need(upper >= 0, "Feasible selected policy gap")
    return {"schema": "ndu.q4.planning-hint-gap.v1", "nodes": rows, "sigma_upper": sigma,
            "C": F(86, 25), "root_gap_upper": upper,
            "scope": "Approximate greedy at true optimal values; selected own value independently re-evaluated"}


def produce(input_raw, emit, guard):
    """emit(name, complete_bytes) must be create-only and fsync before returning."""
    points = registry(input_raw)
    budget = G.KernelBudget(4096)
    files = []
    def save(name, value):
        guard()
        raw = B.canonical_bytes(value, FILE_CAP)
        file_pin = emit(name, raw)
        files.append({"file": name, "pin": file_pin})
        return file_pin
    guard()
    graph = P.build_graph(points[0][1])
    save("P00.GRAPH.json", graph)
    own = C.evaluate(graph, F(1, 2), budget, "P00_own", graph["fixed_own_policy"]["choices"], guard)
    save("P00.OWN.json", own)
    optimal = C.evaluate(graph, F(1, 2), budget, "Q1_optimal", guard=guard)
    save("Q1.OPTIMAL.json", optimal)
    selected = C.evaluate(graph, F(1, 2), budget, "Q1_selected", optimal["choices"], guard)
    save("Q1.SELECTED_OWN.json", selected)
    save("Q1.OWN_DECOMPOSITION.json", C.nominal_decomposition(graph, own, guard))
    save("Q1.SELECTED_DECOMPOSITION.json", C.nominal_decomposition(graph, selected, guard))
    primary_residuals = {"fixed": residuals(graph, own, optimal),
                         "selected": residuals(graph, selected, optimal),
                         "planning_hint": hint_gap(graph, optimal, selected)}
    primary = {"own_root": own["root"], "optimal_root": optimal["root"],
               "selected_own_root": selected["root"],
               "selected_source": "Complete max-lower hint policy re-evaluated with its own children"}
    moment = D.moment_jvp(graph, own, budget, guard)
    reverse = D.reverse(graph, own, budget, guard)
    save("Q4.MOMENT.json", moment)
    save("Q4.REVERSE.json", reverse)
    derivative = tuple(B.intersect(moment["gradient"][j], reverse["gradient"][j]) for j in range(3))
    baseline_root = own["root"]
    del selected, optimal
    beta0_own = C.evaluate(graph, Z, budget, "Q2_own", graph["fixed_own_policy"]["choices"], guard)
    save("Q2.OWN.json", beta0_own)
    beta0_opt = C.evaluate(graph, Z, budget, "Q2_optimal", guard=guard)
    save("Q2.OPTIMAL.json", beta0_opt)
    beta0_selected = C.evaluate(graph, Z, budget, "Q2_selected", beta0_opt["choices"], guard)
    save("Q2.SELECTED_OWN.json", beta0_selected)
    save("Q2.OWN_DECOMPOSITION.json", C.nominal_decomposition(graph, beta0_own, guard))
    save("Q2.SELECTED_DECOMPOSITION.json", C.nominal_decomposition(graph, beta0_selected, guard))
    control = {"own_root": beta0_own["root"], "optimal_root": beta0_opt["root"],
               "selected_own_root": beta0_selected["root"], "cross_beta_gain_claimed": False}
    primary_residuals["beta0_fixed"] = residuals(graph, beta0_own, beta0_opt)
    primary_residuals["beta0_selected"] = residuals(graph, beta0_selected, beta0_opt)
    primary_residuals["beta0_planning_hint"] = hint_gap(graph, beta0_opt, beta0_selected)
    save("Q7.RESIDUALS.json", primary_residuals)
    del beta0_own, beta0_opt, beta0_selected, graph, own, moment, reverse
    point_roots = [{"id": points[0][0], "theta": points[0][1], "value": baseline_root}]
    for i, (name, theta) in enumerate(points[1:], 1):
        guard()
        graph = P.build_graph(theta)
        prefix = "P" + str(i).zfill(2)
        save(prefix + ".GRAPH.json", graph)
        own = C.evaluate(graph, F(1, 2), budget, prefix + "_own",
                         graph["fixed_own_policy"]["choices"], guard)
        save(prefix + ".OWN.json", own)
        point_roots.append({"id": name, "theta": theta, "value": own["root"]})
        del graph, own
    fd = []
    for j in range(3):
        for offset, denominator in enumerate((64, 128)):
            index = 1 + 4 * j + 2 * offset
            slope = B.scale(F(denominator, 2), B.sub(point_roots[index]["value"],
                                                    point_roots[index + 1]["value"]))
            overlap = max(slope[0], derivative[j][0]) <= min(slope[1], derivative[j][1])
            fd.append({"axis": j, "epsilon": F(1, denominator),
                       "plus_id": point_roots[index]["id"], "minus_id": point_roots[index + 1]["id"],
                       "centered_difference": slope, "certified_derivative": derivative[j],
                       "overlap": overlap,
                       "status": "OVERLAP_NOT_SUFFICIENT" if overlap else "FINITE_DIFFERENCE_DIAGNOSTIC_DISJOINT",
                       "truncation_error_bound": None})
    candidates = []
    for row in point_roots[1:]:
        improvement = B.sub(row["value"], baseline_root)
        candidates.append({"id": row["id"], "same_policy_same_operator_gain": improvement,
                           "value_gate": "ACCEPT" if improvement[0] > 0 else "HOLD",
                           "training_update_performed": False})
    save("Q6.SUPPLEMENTARY.json", supplementary(budget, guard))
    B.need(budget.counts["cases_started"] == budget.counts["cases_completed"] == 3749
           and budget.counts["root_constructions"] == 3149,
           "Complete fixed work inventory, not a budget inferred from elapsed time")
    summary = {"schema": "ndu.q4.fixed-suite-summary.v1", "operator_id": C.OPERATOR,
               "reference_model_only": True, "primary": primary, "beta0_control": control,
               "point_roots": tuple(point_roots), "gradient": derivative,
               "direction_method": "Outward moment JVP intersected with independently composed q/psi reverse",
               "fd_diagnostics": tuple(fd), "finite_displacement_diagnostics": tuple(candidates),
               "input_points": 13, "physical_nodes": 7332, "physical_action_slots": 10582,
               "complete_value_tables": 18, "value_nodes": 10152, "value_action_slots": 14652,
               "kernel_budget": budget.record(), "root_source_admission": None,
               "training_improvement_claimed": False, "real_media_or_foundation_gradient": False}
    save("SUMMARY.json", summary)
    return {"schema": "ndu.q4.math-index.v1", "files": tuple(files),
            "registered_points": tuple(name for name, theta in points),
            "summary_file": "SUMMARY.json", "source_only_prior": True}
