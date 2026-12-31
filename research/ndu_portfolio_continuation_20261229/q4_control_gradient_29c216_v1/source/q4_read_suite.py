"""Whole-result independent relations. No producer/physical builder/root import."""
from fractions import Fraction
import hashlib
import q4_read_exact as R
import q4_read_graph as RG
import q4_read_control as RC
import q4_read_directions as RD
import verify_gplus as VG

F = Fraction
Z, O = F(0), F(1)
INPUT_SHA = "5c141e42e468e8ddc73dde52c5b51bdeb3cdd79db1d8edcf52cfb3ad09df0901"


def points(raw):
    R.need(hashlib.sha256(raw).hexdigest() == INPUT_SHA, "FROZEN_COMPLETE_INPUT", "input")
    data = R.unpack(R.E.parse(raw, 65536))
    expected = [("baseline", (Z, Z, Z))]
    for axis in range(1, 4):
        for denominator in (64, 128):
            for sign, word in ((1, "plus"), (-1, "minus")):
                theta = tuple(F(sign, denominator) if j == axis else Z for j in range(1, 4))
                expected.append(("theta%d_%s_1_%d" % (axis, word, denominator), theta))
    R.equal(tuple((x["id"], x["theta"]) for x in data["theta_registry"]), tuple(expected), "input.registry")
    return tuple(expected)


def residual(graph, own, optimal, saved):
    rows, epsilon = {}, Z
    for key in own["node_order"]:
        row = own["rows"][key]
        advantages = tuple((a["action"], R.minus(a["value"], row["value"])) for a in row["actions"])
        e = max([Z] + [a["value"][1] - row["value"][0] for a in row["actions"]])
        node = graph["nodes"][key]
        weight = F(node["k"]) + sum((graph["gamma"] ** j for j in range(node["n"] + 1)), Z)
        rows[key] = {"own_value": row["value"], "all_action_advantages": advantages,
                     "residual_upper": e, "potential_weight": weight}
        epsilon = max(epsilon, e)
    direct = optimal["root"][1] - own["root"][0]
    R.need(direct >= 0, "OWN_FEASIBLE_LOWER", "residual")
    gap = R.box((max(Z, optimal["root"][0] - own["root"][1]), min(direct, F(86, 25) * epsilon)))
    expected = {"schema": "ndu.q4.full-action-own-residual.v1", "nodes": rows,
                "epsilon_upper": epsilon, "C": F(86, 25), "root_gap": gap,
                "optimal_root": optimal["root"], "own_root": own["root"], "tolerance": F(1, 1000),
                "status": "EPSILON_CERTIFIED" if gap[1] <= F(1, 1000) else "BUDGET_HOLD",
                "scope": "All finite history actions; not shared-neural-actor or global theta optimality"}
    R.equal(saved, expected, "complete_full_action_residual")
    return expected


def supplementary(saved):
    R.fields(saved, ("schema", "correlation", "correlation_only_difference", "support_boundary",
             "support_boundary_derivatives", "support_boundary_scope", "random_fee_inside", "random_fee_no_fee",
             "random_fee_outside", "random_fee_difference"), "supplement")
    R.equal(saved["schema"], "ndu.q4.supplementary.v1", "supplement.schema")
    R.equal(saved["support_boundary_scope"],
            "Separate beta=2 row; no primary positive-support gradient claim", "supplement.scope")
    h, beta, values = F(1, 4), F(1, 2), (F(-1), F(-1, 2), F(-1, 2), Z)
    laws = ((F(1, 8), F(3, 8), F(3, 8), F(1, 8)),
            (F(3, 8), F(1, 8), F(1, 8), F(3, 8)))
    R.need(type(saved["correlation"]) in (tuple, list) and len(saved["correlation"]) == 2,
           "ALL_CORRELATION_ROWS", "supplement")
    boxes, stats = [], {"rows": 0, "prefixes": 0, "coordinate_relations": 0, "root_pairs": 0}
    def point(record, p, v, hh, bb, name):
        out = VG.verify_point(record, p, v, hh, bb, row_id=name)
        for key in stats: stats[key] += out[key]
        return (out["lower"], out["upper"])
    for i, (label, p) in enumerate(zip(("minus", "plus"), laws)):
        row = saved["correlation"][i]
        value = point(row["risk"], p, values, h, beta, "Q6/" + label)
        boxes.append(value)
        # Independently use pairwise variance, with predeclared exact targets.
        variance = sum((p[j] * p[k] * (values[j] - values[k]) ** 2
                        for j in range(4) for k in range(j + 1, 4)), Z)
        R.need(variance == (F(1, 16) if i == 0 else F(3, 16)), "CORRELATION_VARIANCE", label)
        R.equal(row, {"id": label, "p": p, "values": values, "mean": F(-1, 2),
                      "variance": variance, "bit_marginals": (F(1, 2), F(1, 2)),
                      "risk": row["risk"]}, "supplement." + label)
    diff = R.minus(boxes[0], boxes[1])
    R.need(diff[0] > 0, "CORRELATION_STRICT_RISK", "supplement")
    R.equal(saved["correlation_only_difference"], diff, "supplement.difference")
    point(saved["support_boundary"], (F(1, 2), F(1, 2)), (F(-3), Z), O, F(2),
          "supplement/support_boundary")
    boundary = saved["support_boundary"]
    R.equal(boundary["certificate"]["active_indices"], [0], "boundary.active")
    tau = R.E.square_witness(boundary["value_root"], F(3), "boundary.existing_tau_root")
    R.need(tau[0] > 0, "POSITIVE_BOUNDARY_TAU", "boundary")
    law0 = R.ratio(R.pt(F(-2)), tau)
    high = R.scale(F(-1, 4), law0)
    R.need(high[0] > 0, "ZERO_Q_NONZERO_LAW_LOGIT", "boundary")
    R.equal(saved["support_boundary_derivatives"], {"q": (O, Z), "tau": tau,
            "law_gauge": "ell_i=-(q_i/p_i)^2/(2*tau)", "law": (law0, (Z, Z)),
            "high_softmax_logit": high, "fixed_h_beta": True}, "boundary.derivatives")
    inside = point(saved["random_fee_inside"], (F(1, 2), F(1, 2)), (Z, F(-1)),
                   h, beta, "supplement/random_fee_inside")
    without = point(saved["random_fee_no_fee"], (F(1, 2), F(1, 2)), (Z, Z),
                    h, beta, "supplement/random_fee_outside")
    outside = R.minus(without, R.pt(F(1, 2)))
    gap = R.minus(outside, inside)
    R.need(gap[0] > 0, "RANDOM_POST_FEE_INSIDE", "supplement")
    R.equal(saved["random_fee_outside"], outside, "supplement.outside")
    R.equal(saved["random_fee_difference"], gap, "supplement.fee_gap")
    return stats


def hint_gap(graph, optimal, selected, saved):
    rows, maximum = {}, Z
    R.equal(selected["choices"], optimal["choices"], "hint.full_policy")
    for key in optimal["node_order"]:
        actions = optimal["rows"][key]["actions"]
        chosen = next(x for x in actions if x["action"] == selected["choices"][key])
        upper = max(x["value"][1] for x in actions) - chosen["value"][0]
        R.need(upper >= 0, "NONNEGATIVE_HINT_DEFECT", key)
        rows[key] = {"selected_action": chosen["action"], "optimal_operand_action_value": chosen["value"],
                     "sigma_upper": upper}
        maximum = max(maximum, upper)
    bound = min(optimal["root"][1] - selected["root"][0], F(86, 25) * maximum)
    R.need(bound >= 0, "FEASIBLE_HINT_GAP", "hint")
    R.equal(saved, {"schema": "ndu.q4.planning-hint-gap.v1", "nodes": rows,
        "sigma_upper": maximum, "C": F(86, 25), "root_gap_upper": bound,
        "scope": "Approximate greedy at true optimal values; selected own value independently re-evaluated"}, "hint")


def summary(saved, point_roots, primary, control, gradient):
    R.fields(saved, ("schema", "operator_id", "reference_model_only", "primary", "beta0_control",
        "point_roots", "gradient", "direction_method", "fd_diagnostics", "finite_displacement_diagnostics",
        "input_points", "physical_nodes", "physical_action_slots", "complete_value_tables", "value_nodes",
        "value_action_slots", "kernel_budget", "root_source_admission", "training_improvement_claimed",
        "real_media_or_foundation_gradient"), "summary")
    fd = []
    for j in range(3):
        for off, denominator in enumerate((64, 128)):
            i = 1 + 4 * j + 2 * off
            difference = R.scale(F(denominator, 2), R.minus(point_roots[i]["value"], point_roots[i + 1]["value"]))
            overlap = max(difference[0], gradient[j][0]) <= min(difference[1], gradient[j][1])
            fd.append({"axis": j, "epsilon": F(1, denominator), "plus_id": point_roots[i]["id"],
                       "minus_id": point_roots[i + 1]["id"], "centered_difference": difference,
                       "certified_derivative": gradient[j], "overlap": overlap,
                       "status": "OVERLAP_NOT_SUFFICIENT" if overlap else "FINITE_DIFFERENCE_DIAGNOSTIC_DISJOINT",
                       "truncation_error_bound": None})
    candidates = []
    for record in point_roots[1:]:
        gain = R.minus(record["value"], point_roots[0]["value"])
        candidates.append({"id": record["id"], "same_policy_same_operator_gain": gain,
                           "value_gate": "ACCEPT" if gain[0] > 0 else "HOLD", "training_update_performed": False})
    for key, value in {"schema": "ndu.q4.fixed-suite-summary.v1",
            "operator_id": "ndu.output-control.finite-h-fuel.Gplus-gamma.fixed-mu.v1",
            "reference_model_only": True, "primary": primary, "beta0_control": control,
            "point_roots": point_roots, "gradient": gradient,
            "direction_method": "Outward moment JVP intersected with independently composed q/psi reverse",
            "fd_diagnostics": tuple(fd), "finite_displacement_diagnostics": tuple(candidates),
            "input_points": 13, "physical_nodes": 7332, "physical_action_slots": 10582,
            "complete_value_tables": 18, "value_nodes": 10152, "value_action_slots": 14652,
            "root_source_admission": None, "training_improvement_claimed": False,
            "real_media_or_foundation_gradient": False}.items():
        R.equal(saved[key], value, "summary." + key)
    budget = saved["kernel_budget"]
    R.fields(budget, ("counts", "caps", "high_water", "counter_scope", "fraction_bits",
                     "root_intermediate_bits", "new_parent_actual_inherited"), "budget")
    caps = {"cases_started": 4096, "cases_completed": 4096, "prefix_candidates": 65536,
            "coordinate_checks": 1048576, "root_constructions": 4096,
            "fraction_operations": 67108864, "comparisons": 8388608}
    R.equal(budget["caps"], caps, "budget.caps")
    R.need(set(budget["counts"]) == set(caps), "COUNTER_FIELDS", "budget")
    for key, cap in caps.items():
        R.need(type(budget["counts"][key]) is int and 0 <= budget["counts"][key] <= cap,
               "BOUNDED_REPORTED_COUNT", key)
    for key, value in {"cases_started": 3749, "cases_completed": 3749, "root_constructions": 3149}.items():
        R.equal(budget["counts"][key], value, "budget.fixed_calls." + key)
    R.equal(budget["counter_scope"], "Explicit inherited arithmetic calls only; not Python internals", "budget.scope")
    R.equal(budget["fraction_bits"], 8192, "budget.fraction_bits")
    R.equal(budget["root_intermediate_bits"], 32768, "budget.root_bits")
    R.equal(budget["new_parent_actual_inherited"], False, "budget.no_inherited_actual")
    R.fields(budget["high_water"], ("numerator_bits", "denominator_bits", "root_integer_bits"), "budget.high_water")
    for key, cap in (("numerator_bits", 8192), ("denominator_bits", 8192), ("root_integer_bits", 32768)):
        R.need(type(budget["high_water"][key]) is int and 0 <= budget["high_water"][key] <= cap,
               "BOUNDED_REPORTED_HIGH_WATER", key)
    return {"gradient": gradient, "fd_diagnostics": tuple(fd), "finite_displacement_diagnostics": tuple(candidates)}


def math_filenames():
    names = [("P%02d" % i) + suffix for i in range(13) for suffix in (".GRAPH.json", ".OWN.json")]
    names += ["Q1.OPTIMAL.json", "Q1.SELECTED_OWN.json", "Q2.OWN.json", "Q2.OPTIMAL.json", "Q2.SELECTED_OWN.json"]
    names += [prefix + suffix for prefix in ("Q1", "Q2")
              for suffix in (".OWN_DECOMPOSITION.json", ".SELECTED_DECOMPOSITION.json")]
    names += ["Q4.MOMENT.json", "Q4.REVERSE.json", "Q7.RESIDUALS.json", "Q6.SUPPLEMENTARY.json", "SUMMARY.json"]
    return tuple(names)


def verify(input_raw, load, guard):
    """load returns one complete, independently pinned/unpacked saved artifact."""
    registry = points(input_raw)
    statistics = {"rows": 0, "prefixes": 0, "coordinate_relations": 0, "root_pairs": 0}
    def audit_table(graph, saved, beta, tag, choices=None):
        guard()
        result = RC.table(graph, saved, beta, tag, choices)
        for key in statistics: statistics[key] += result["kernel_checks"][key]
        return result
    graph = load("P00.GRAPH.json")
    RG.verify(graph, registry[0][1])
    own = load("P00.OWN.json")
    audit_table(graph, own, F(1, 2), "P00_own", graph["fixed_own_policy"]["choices"])
    optimal = load("Q1.OPTIMAL.json")
    audit_table(graph, optimal, F(1, 2), "Q1_optimal")
    selected = load("Q1.SELECTED_OWN.json")
    audit_table(graph, selected, F(1, 2), "Q1_selected", optimal["choices"])
    RC.decomposition(graph, own, load("Q1.OWN_DECOMPOSITION.json"))
    RC.decomposition(graph, selected, load("Q1.SELECTED_DECOMPOSITION.json"))
    residual_file = load("Q7.RESIDUALS.json")
    R.fields(residual_file, ("fixed", "selected", "planning_hint", "beta0_fixed", "beta0_selected",
                            "beta0_planning_hint"), "residuals")
    residual(graph, own, optimal, residual_file["fixed"])
    residual(graph, selected, optimal, residual_file["selected"])
    hint_gap(graph, optimal, selected, residual_file["planning_hint"])
    primary = {"own_root": own["root"], "optimal_root": optimal["root"],
               "selected_own_root": selected["root"],
               "selected_source": "Complete max-lower hint policy re-evaluated with its own children"}
    moment = load("Q4.MOMENT.json")
    reverse = load("Q4.REVERSE.json")
    forward_gradient = RD.verify_moment(graph, own, moment)
    reverse_gradient = RD.verify_reverse(graph, own, reverse)
    gradient = tuple(R.meet(forward_gradient[j], reverse_gradient[j]) for j in range(3))
    baseline_root = own["root"]
    del selected, optimal, moment, reverse, own
    own0, opt0 = load("Q2.OWN.json"), load("Q2.OPTIMAL.json")
    selected0 = load("Q2.SELECTED_OWN.json")
    audit_table(graph, own0, Z, "Q2_own", graph["fixed_own_policy"]["choices"])
    audit_table(graph, opt0, Z, "Q2_optimal")
    audit_table(graph, selected0, Z, "Q2_selected", opt0["choices"])
    RC.decomposition(graph, own0, load("Q2.OWN_DECOMPOSITION.json"))
    RC.decomposition(graph, selected0, load("Q2.SELECTED_DECOMPOSITION.json"))
    residual(graph, own0, opt0, residual_file["beta0_fixed"])
    residual(graph, selected0, opt0, residual_file["beta0_selected"])
    hint_gap(graph, opt0, selected0, residual_file["beta0_planning_hint"])
    control = {"own_root": own0["root"], "optimal_root": opt0["root"],
               "selected_own_root": selected0["root"], "cross_beta_gain_claimed": False}
    del graph, own0, opt0, selected0, residual_file
    roots = [{"id": registry[0][0], "theta": registry[0][1], "value": baseline_root}]
    for i, (name, theta) in enumerate(registry[1:], 1):
        guard()
        prefix = "P%02d" % i
        graph, own = load(prefix + ".GRAPH.json"), load(prefix + ".OWN.json")
        RG.verify(graph, theta)
        checked = audit_table(graph, own, F(1, 2), prefix + "_own", graph["fixed_own_policy"]["choices"])
        roots.append({"id": name, "theta": theta, "value": checked["root"]})
        del graph, own, checked
    supplement_counts = supplementary(load("Q6.SUPPLEMENTARY.json"))
    for key in statistics: statistics[key] += supplement_counts[key]
    R.equal(statistics["rows"], 3749, "verified.all_point_rows")
    R.equal(statistics["root_pairs"], 3125, "verified.all_value_root_pairs")
    summary_checks = summary(load("SUMMARY.json"), tuple(roots), primary, control, gradient)
    return {"schema": "ndu.q4.independent-math-review.v1", "passed": True,
            "complete_graphs": 13, "complete_value_tables": 18, "physical_nodes": 7332,
            "value_nodes": 10152, "value_action_slots": 14652,
            "kernel_relations": statistics, "direction_root_pairs": 24,
            "all_root_pairs": statistics["root_pairs"] + 24,
            "gradient": gradient, "primary": primary, "beta0_control": control,
            "fd_diagnostics": summary_checks["fd_diagnostics"],
            "finite_displacement_diagnostics": summary_checks["finite_displacement_diagnostics"],
            "reader_root_constructions": 0, "producer_or_physical_builder_imports": 0,
            "count_scope": "Registered complete objects and square witnesses; not a count of Python operations",
            "actual_outer_admission": None}
