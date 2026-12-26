"""Exact fixed-eta matrix, residual-repaired dual, and one policy constructor."""
from fractions import Fraction as F
import math
import struct
from common import ZERO, ONE, add, checked, count, decoded_record, dot, fraction_bytes, need, rec, scaled


def load_inputs(legacy, files, saved):
    first = legacy.primary_nodes(files)
    second, correction = legacy.secondary_nodes(files, first)
    nodes = [first, second]
    result = saved["RESULT.json"]
    pre = saved["PRECHECK.json"]
    dictionary = saved["FRACTIONS.private.json"]["fractions"]
    need(result["status"] == "completed_exact_diagnostic" and result["outcome"] == "counterexample_found", "saved diagnostic status")
    need(pre["primary_reachable"] == pre["secondary_reachable"] == 396 and pre["observable_state_fee_aliases"] == [], "saved reachability/information contract")
    rho = []
    for i, row in enumerate(result["nodes"]):
        need(row["node"] == i and row["state"] == first[i]["state"] and F(row["fee"]) == first[i]["fee"] and row["tick"] == first[i]["tick"], "saved potential node identity")
        rho.append(decoded_record(row["rho"], dictionary))
    need(len(rho) == 396 and rho[0] == 1 and all(q > 0 for q in rho), "finite positive fixed-source potentials")
    probability = []
    for law in nodes:
        table = {}
        for u, node in enumerate(law):
            for action, entries in node["edges"].items():
                for p, v in entries:
                    key = (u, action, v)
                    table[key] = table.get(key, ZERO) + p
        probability.append(table)
    need(set(probability[0]) == set(probability[1]) and len(probability[0]) == 437, "control edge domain")
    defects, seen = [], set()
    for row in result["aggregate_edge_checks"]:
        key = (row["parent"], row["action"], row["child"])
        need(key not in seen and key in probability[0], "unique saved edge")
        seen.add(key)
        p0, p1 = (probability[i][key] for i in range(2))
        need(p0 == decoded_record(row["primary_probability"], dictionary) and p1 == decoded_record(row["secondary_probability"], dictionary), "original probability binding")
        u, action, v = key
        delta = decoded_record(row["residual"], dictionary)
        need(delta == rho[v] * p0 - rho[u] * p1 and row["equal_exactly"] == (delta == 0), "input coefficient residual binding")
        if delta:
            need(delta > 0 and p0 == p1 == 1 and first[u]["tick"] == 5 and first[v]["tick"] == 6 and first[v]["legal"] == (0, 4, 5) and not first[v]["edges"], "terminal defect contract")
            defects.append({"edge": row["edge"], "parent": u, "action": action, "child": v, "g": delta})
    need(seen == set(probability[0]), "all saved edge bindings")
    need([(d["parent"], d["action"], d["child"]) for d in defects] == [(72, 1, 167), (84, 1, 202), (96, 1, 238), (109, 1, 272), (123, 1, 312)], "fixed five defects")
    need(len({d["parent"] for d in defects}) == len({d["child"] for d in defects}) == 5, "distinct simultaneous-tick events")
    need(len(result["terminal_coefficients"]) == 396, "complete separate terminal coefficient table")
    for i, row in enumerate(result["terminal_coefficients"]):
        need(row["node"] == i and row["calls_if_terminal"] == first[i]["tick"] + 1, "terminal identity")
        need(decoded_record(row["fee"], dictionary) == first[i]["fee"], "terminal fee")
        for law, key in enumerate(("positive_primary", "positive_secondary")):
            need(decoded_record(row[key], dictionary) == nodes[law][i]["positive"], "separate terminal posterior")
    count("input_original_edge_bindings", 437)
    count("input_original_terminal_bindings", 792)
    count("old_potential_diagnostic_runs_repeated", 0)
    return nodes, rho, defects, correction


def hinge(pmf):
    return checked(ONE + 20 * sum((max(-reward - ONE, ZERO) * p for (reward, _), p in pmf.items()), ZERO))


def baselines(legacy, files, nodes):
    budgets, roots, root_pmfs = [], [], []
    for law, name in enumerate(("learned_exact", "archived_independent")):
        e6 = legacy.read_old_pmf(files["PMF_" + name + "_e6.private.bin"])
        budget = legacy.metrics(e6)
        atoms = {(reward, 1): p for reward, p in legacy.terminal_atoms(nodes[law][0], 4)}
        root = legacy.metrics(atoms)
        root["hinge1"] = hinge(atoms)
        need(root["hinge1"] == root["CVaR"] == 1 and root["calls"] == 1, "existing root SUBMIT0 baseline exact eta1")
        need(root["mean"] >= budget["mean"] and root["hinge1"] <= budget["CVaR"] and root["calls"] <= budget["calls"] == 7, "baseline feasibility")
        budgets.append(budget)
        roots.append(root)
        root_pmfs.append(atoms)
    count("inherited_E6_PMF_decodes", 2)
    count("direct_existing_root_terminal_distributions", 2)
    return budgets, roots, root_pmfs


def matrix(legacy, nodes, rho, defects, budgets, roots, tightened):
    cols = legacy.columns(nodes[0])
    need(len(cols) == 1453, "primary column count")
    index = {col: j for j, col in enumerate(cols)}
    zkeys = [(d["child"], action) for d in defects for action in (0, 4, 5)]
    zindex = {key: len(cols) + j for j, key in enumerate(zkeys)}
    count_nonnegative = len(cols) + len(zkeys)
    tau = count_nonnegative
    eq, ub = [], []
    flows = [dict() for _ in nodes[0]]
    for j, (u, action) in enumerate(cols):
        add(flows[u], {j: ONE})
        for probability, child in nodes[0][u]["edges"].get(action, ()):
            add(flows[child], {j: -probability})
    for i, row in enumerate(flows):
        eq.append(("primary_flow_" + str(i), row, ONE if i == 0 else ZERO))
    D, defect_by_node = {}, {d["child"]: d for d in defects}
    for d in defects:
        v = d["child"]
        parent_col = index[d["parent"], d["action"]]
        equality = {parent_col: -ONE}
        D[parent_col] = d["g"]
        for action in (0, 4, 5):
            j, k = index[v, action], zindex[v, action]
            equality[k] = ONE
            ub.append(("z_below_x_" + str(k), {k: ONE, j: -ONE}, ZERO))
            ub.append(("secondary_nonnegative_" + str(k), {k: d["g"], j: -rho[v]}, ZERO))
        eq.append(("terminal_component_mass_" + str(v), equality, ZERO))
    means, hinges, calls = [], [], []
    for law in range(2):
        r, h = legacy.coefficients(nodes[law], cols, ONE)
        mean, tail, call = {}, {}, {}
        for j, (u, action) in enumerate(cols):
            multiplier = ONE if law == 0 else rho[u]
            add(mean, {j: r[j] * multiplier})
            add(tail, {j: h[j] * multiplier})
            add(call, {j: multiplier})
            if law == 1 and u in defect_by_node:
                k, g = zindex[u, action], defect_by_node[u]["g"]
                add(mean, {k: -g * r[j]})
                add(tail, {k: -g * h[j]})
                add(call, {k: -g})
        means.append(mean)
        hinges.append(tail)
        calls.append(call)
        lower_mean, upper_risk = scaled(mean, -ONE), scaled(tail, F(20))
        if tightened and law == 1:
            add(lower_mean, D, F(2))
            add(upper_risk, D, F(40))
        ub.extend([("mean_budget_" + str(law), lower_mean, -budgets[law]["mean"]),
                   ("risk_budget_" + str(law), upper_risk, budgets[law]["CVaR"] - ONE),
                   ("call_budget_" + str(law), call, budgets[law]["calls"])])
    gain_rows = []
    for law in range(2):
        row = {tau: ONE}
        add(row, means[law], -ONE)
        add(row, hinges[law], F(5))
        add(row, calls[law], F(1, 100))
        if tightened and law == 1:
            add(row, D, F(12))
        gain_rows.append(len(ub))
        ub.append(("fixed_hinge_gain_" + str(law), row, -roots[law]["J"] - F(1, 4)))
    mass_row = len(ub)
    ub.append(("proved_nonnegative_mass_at_most8", {j: ONE for j in range(count_nonnegative)}, F(8)))
    need(len(eq) == 401 and len(ub) == 39 and count_nonnegative == 1468, "matrix extent")
    return {"cols": cols, "index": index, "zkeys": zkeys, "tau": tau, "n": tau + 1,
            "eq": eq, "ub": ub, "gain_rows": gain_rows, "mass_row": mass_row,
            "means": means, "hinges": hinges, "calls": calls, "D": D, "tightened": tightened}


def matrix_bytes(problem):
    body = bytearray(b"HEPTA-JOINT-ETA1-LP-V1\0")
    body.extend(struct.pack(">4I", problem["n"], problem["tau"], len(problem["eq"]), len(problem["ub"])))
    for collection in (problem["eq"], problem["ub"]):
        for label, row, rhs in collection:
            name = label.encode("ascii")
            body.extend(struct.pack(">I", len(name)))
            body.extend(name)
            body.extend(fraction_bytes(rhs))
            body.extend(struct.pack(">I", len(row)))
            for column, coefficient in sorted(row.items()):
                body.extend(struct.pack(">I", column))
                body.extend(fraction_bytes(coefficient))
    return bytes(body)


def check_existing_root_baseline(problem):
    point = [ZERO] * problem["n"]
    point[problem["index"][0, 4]] = ONE
    for _, row, rhs in problem["eq"]:
        need(dot(row, point) == rhs, "existing root SUBMIT0 equality")
    for _, row, rhs in problem["ub"]:
        need(dot(row, point) <= rhs, "existing root SUBMIT0 inequality")
    count("existing_root_baseline_matrix_row_checks", len(problem["eq"]) + len(problem["ub"]))


def float_problem(problem, np, sparse):
    matrices, right_sides = [], []
    for collection in (problem["eq"], problem["ub"]):
        rows, columns, data = [], [], []
        for i, (_, row, _) in enumerate(collection):
            for j, value in sorted(row.items()):
                rows.append(i)
                columns.append(j)
                data.append(float(value))
        need(all(math.isfinite(x) for x in data), "finite numerical matrix proposal")
        matrices.append(sparse.csc_matrix((data, (rows, columns)), shape=(len(collection), problem["n"])))
        rhs = np.asarray([float(row[2]) for row in collection], dtype=np.float64)
        need(np.isfinite(rhs).all(), "finite numerical right side")
        right_sides.append(rhs)
    c = np.zeros(problem["n"], dtype=np.float64)
    c[problem["tau"]] = -1.0
    return {"c": c, "A_eq": matrices[0], "b_eq": right_sides[0],
            "A_ub": matrices[1], "b_ub": right_sides[1],
            "bounds": [(0.0, None)] * problem["tau"] + [(None, None)]}


def dual_upper(problem, answer):
    """A supplied numerical marginal is a proposal, not a verified bound."""
    try:
        eq_values, ub_values = answer.eqlin.marginals, answer.ineqlin.marginals
        need(len(eq_values) == len(problem["eq"]) and len(ub_values) == len(problem["ub"]), "dual proposal lengths")
        need(all(math.isfinite(float(v)) for v in list(eq_values) + list(ub_values)), "finite proposed dual")
    except (AttributeError, TypeError, ValueError) as error:
        return None, {"verified": False, "reason": str(error), "inherited_upper_retained": True}
    y = [F(-float(value)) for value in eq_values]
    z = [max(F(-float(value)), ZERO) for value in ub_values]
    first, second = problem["gain_rows"]
    total = z[first] + z[second]
    if total:
        z[first], z[second] = checked(z[first] / total), checked(z[second] / total)
        normalizer = "divide_the_two_nonnegative_gain_duals_by_their_sum"
    else:
        z[first] = z[second] = F(1, 2)
        normalizer = "predeclared_half_half_if_both_gain_duals_zero"
    need(z[first] + z[second] == ONE, "free tau column must be exact")

    def columns():
        values = [ZERO] * problem["n"]
        for weight, (_, row, _) in zip(y, problem["eq"]):
            for j, coefficient in row.items():
                values[j] = checked(values[j] + weight * coefficient)
        for weight, (_, row, _) in zip(z, problem["ub"]):
            for j, coefficient in row.items():
                values[j] = checked(values[j] + weight * coefficient)
        count("exact_dual_column_evaluations", problem["n"])
        return values

    before = columns()
    need(before[problem["tau"]] == ONE, "unrepaired free tau identity")
    repair = max(ZERO, -min(before[:problem["tau"]]))
    z[problem["mass_row"]] = checked(z[problem["mass_row"]] + repair)
    after = columns()
    need(all(value >= 0 for value in after[:problem["tau"]]) and after[problem["tau"]] == ONE,
         "all exact dual columns, including free tau")
    need(all(value >= 0 for value in z), "nonnegative inequality duals")
    bound = checked(sum((q * row[2] for q, row in zip(y, problem["eq"])), ZERO)
                    + sum((q * row[2] for q, row in zip(z, problem["ub"])), ZERO))
    count("exact_corrected_dual_certificates")
    return bound, {"verified": True, "bound": rec(bound), "gain_dual_rule": normalizer,
                   "free_tau_column": rec(after[problem["tau"]]), "mass_row_rhs": 8,
                   "mass_dual_added": rec(repair), "upper_bound_added": rec(8 * repair),
                   "minimum_nonnegative_column_before": rec(min(before[:problem["tau"]])),
                   "minimum_nonnegative_column_after": rec(min(after[:problem["tau"]])),
                   "equality_duals": [rec(q) for q in y], "inequality_duals": [rec(q) for q in z],
                   "scope": "U11 fixed_eta_1_1_shared_Markov_outer_relaxation_only"}


def construct_policy(problem, proposal):
    """One deterministic u32 probability constructor from L11's x columns."""
    need(len(proposal) == problem["n"] and all(math.isfinite(float(x)) for x in proposal), "finite complete primal proposal")
    scale, negative, zero_rows = 1 << 32, [], []
    policy = []
    for node in range(396):
        values = {}
        for (u, action), index in problem["index"].items():
            if u != node:
                continue
            value = F(float(proposal[index]))
            if value < 0:
                negative.append(index)
            values[action] = max(value, ZERO)
        need(values and 4 in values, "legal SUBMIT0 fallback at every source node")
        total = sum(values.values(), ZERO)
        if not total:
            policy.append(((4, ONE),))
            zero_rows.append(node)
            continue
        quotas = {action: checked(value * scale / total) for action, value in values.items()}
        words = {action: q.numerator // q.denominator for action, q in quotas.items()}
        left = scale - sum(words.values())
        order = sorted(quotas, key=lambda action: (-(quotas[action] - words[action]), action))
        need(0 <= left < len(order), "largest remainder extent")
        for action in order[:left]:
            words[action] += 1
        need(sum(words.values()) == scale and all(value >= 0 for value in words.values()), "u32 row unit mass")
        policy.append(tuple((action, F(words[action], scale)) for action in sorted(words) if words[action]))
    count("constructed_u32_proposal_policies")
    return tuple(policy), {"rows": 396, "denominator": scale, "clipped_negative_x_columns": negative,
                           "zero_mass_rows_using_SUBMIT0": zero_rows,
                           "fractional_remainder_tie": "ascending_action_id",
                           "claim_original_float_primal_is_feasible": False}


def evaluate_metrics(legacy, pmf, budget, root):
    metric = legacy.metrics(pmf)
    metric["hinge1"] = hinge(pmf)
    metric["hinge_J"] = checked(metric["mean"] - metric["hinge1"] / 4 - metric["calls"] / 100)
    metric["fixed_hinge_gain"] = checked(metric["hinge_J"] - root["J"])
    metric["actual_CVaR_gain"] = checked(metric["J"] - root["J"])
    need(metric["CVaR"] <= metric["hinge1"] and metric["J"] >= metric["hinge_J"], "hinge is a sufficient risk bound")
    gates = {"mean": metric["mean"] >= budget["mean"],
             "fixed_hinge_risk": metric["hinge1"] <= budget["CVaR"],
             "actual_CVaR_risk": metric["CVaR"] <= budget["CVaR"],
             "calls": metric["calls"] <= budget["calls"]}
    gates["all_fixed_hinge_budgets"] = all(gates[key] for key in ("mean", "fixed_hinge_risk", "calls"))
    return metric, gates


def root_budget_repair(policy, candidate_metrics, roots, budgets):
    """One exact closed-form budget repair, without changing continuation rows."""
    constraints = []
    for law in range(2):
        candidate, base, budget = candidate_metrics[law], roots[law], budgets[law]
        if candidate["mean"] < base["mean"]:
            bound = checked((base["mean"] - budget["mean"]) / (base["mean"] - candidate["mean"]))
            constraints.append((law, "mean_lower", bound))
        if candidate["hinge1"] > base["hinge1"]:
            bound = checked((budget["CVaR"] - base["hinge1"]) / (candidate["hinge1"] - base["hinge1"]))
            constraints.append((law, "fixed_hinge_upper", bound))
        if candidate["calls"] > base["calls"]:
            bound = checked((budget["calls"] - base["calls"]) / (candidate["calls"] - base["calls"]))
            constraints.append((law, "calls_upper", bound))
    need(all(q >= 0 for _, _, q in constraints), "the frozen baseline is feasible")
    weight = min([ONE] + [q for _, _, q in constraints])
    root = {action: checked(weight * probability) for action, probability in policy[0]}
    root[4] = checked(root.get(4, ZERO) + ONE - weight)
    root_row = tuple((action, probability) for action, probability in sorted(root.items()) if probability)
    final = (root_row,) + policy[1:]
    need(sum(probability for _, probability in root_row) == 1, "repaired shared root mass")
    need(final[1:] == policy[1:], "continuation unchanged by the root mixture")
    count("closed_form_root_budget_repairs")
    return final, weight, {"lambda": rec(weight),
                           "constraint_bounds": [{"law": law, "budget": label, "upper": rec(q)} for law, label, q in constraints],
                           "formula": "min(1,all_nonnegative_budget_upper_bounds)",
                           "gain_used_to_select_lambda": False,
                           "negative_gain_cannot_be_repaired_by_positive_lambda": True,
                           "final_root_u32_implementability_claim": False}


def mixture_pmf(base, candidate, weight):
    need(ZERO <= weight <= ONE, "root mixture probability")
    result = {}
    for key in sorted(set(base) | set(candidate)):
        probability = checked((ONE - weight) * base.get(key, ZERO) + weight * candidate.get(key, ZERO))
        if probability:
            result[key] = probability
    need(sum(result.values(), ZERO) == ONE and all(q > 0 for q in result.values()), "exact analytical mixture PMF")
    count("analytical_mixture_PMFs")
    return result


def policy_record(legacy, policy, label):
    return {"schema": "hepta-shared-markov-policy-v1", "label": label,
            "identity": legacy.policy_identity(policy), "law_observable_to_policy": False,
            "information_contract": "original_public_state_plus_exact_cumulative_fee; no additional history",
            "parameter159_realizability_claim": False, "original_selected_K32_or_weights_changed": False,
            "rows": [{"node": i, "actions": [{"action": action, "probability": rec(q)} for action, q in row]}
                     for i, row in enumerate(policy)]}
