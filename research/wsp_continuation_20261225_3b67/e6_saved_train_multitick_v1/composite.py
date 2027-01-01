"""All saved local targets, one policy, exact candidate-occupancy identities.

This module does not select an action, fit a parameter, read data, or run on import.
"""
from fractions import Fraction as F
import antichain_exact as ae
from source_graph import need

FIELDS = ("mean", "calls", "hinge")


def zero():
    return {name: F() for name in FIELDS}


def add_scaled(out, value, scale, bits=ae.LOCAL_BITS):
    for name in FIELDS:
        out[name] = ae.bounded(out[name] + scale * value[name], bits)


def checked_graph(graph, counts):
    """The runtime loader already proves the original fee closure; check core axes too."""
    n, keys = graph["n"], graph["keys"]
    need(type(n) is int and 1 <= n <= 5461 and type(keys) is tuple
         and 1 <= len(keys) <= 32768 and keys[0] == (0, F()), "GRAPH_EXTENT_ROOT")
    need(len(graph["ticks"]) == len(graph["masks"]) == len(graph["posterior"]) == n
         and type(graph["actions"]) is bytes and len(graph["actions"]) == n
         and len(graph["aug_edges"]) == len(keys), "GRAPH_AXES")
    previous = None
    for k, key in enumerate(keys):
        need(type(key) is tuple and len(key) == 2, "GRAPH_KEY")
        i, fee = key
        need(type(i) is int and 0 <= i < n and type(fee) is F and 0 <= fee <= 2
             and (previous is None or previous < key), "ORDERED_EXACT_FEE_KEY")
        previous = key
        mask, tick, p = graph["masks"][i], graph["ticks"][i], graph["posterior"][i]
        need(type(tick) is int and 0 <= tick <= 6 and type(p) is F and 0 <= p <= 1
             and type(mask) is tuple and len(mask) == 6
             and all(type(b) is bool for b in mask) and any(mask), "GRAPH_NODE_DOMAIN")
        a0 = graph["actions"][i]
        need(a0 <= 5 and mask[a0], "FULL_SUPPORT_BASELINE_ACTION")
        menu = graph["aug_edges"][k]
        need(type(menu) is tuple and len(menu) == 6, "GRAPH_EDGE_AXIS")
        for a in range(6):
            if a not in (1, 2, 3) or not mask[a]:
                need(menu[a] is None, "NONCONTINUATION_HAS_NO_EDGES")
                continue
            row = menu[a]
            need(tick < 6 and type(row) is tuple and 1 <= len(row) <= 64,
                 "CONTINUATION_MENU")
            total = F()
            for chance, child in row:
                need(type(chance) is F and chance >= 0 and type(child) is int
                     and k < child < len(keys), "CLOSED_DAG_CHILD")
                child_i, child_fee = keys[child]
                need(graph["ticks"][child_i] == tick + 1 and child_fee >= fee,
                     "CHILD_CLOCK_AND_FEE")
                total = ae.bounded(total + chance)
                counts["closure_edges_checked"] += 1
            need(total == 1, "EXACT_TRANSITION_MASS")
        counts["full_support_nodes_checked"] += 1
    need(graph["ticks"][0] == 0, "ROOT_TICK")


def q_vector(graph, k, action, baseline_values, eta, counts):
    """Q0 for terminal functions (X,N,(-X-eta)+); N is GLOBAL inclusive calls."""
    i, fee = graph["keys"][k]
    need(type(action) is int and 0 <= action < 6 and graph["masks"][i][action],
         "Q_LEGAL_ACTION")
    value = zero()
    if action in (1, 2, 3):
        for chance, child in graph["aug_edges"][k][action]:
            counts["q_transition_terms"] += 1
            if chance:
                add_scaled(value, baseline_values[child], chance)
        # No extra fee or +1 here: the child key already includes the fee;
        # its terminal N already includes this decision and all prior decisions.
    else:
        p = graph["posterior"][i]
        atoms = ((-fee, F(1)),) if action == 0 else (
            (1 - fee, 1 - p if action == 4 else p),
            (-1 - fee, p if action == 4 else 1 - p))
        value["calls"] = F(graph["ticks"][i] + 1)
        for reward, mass in atoms:
            value["mean"] = ae.bounded(value["mean"] + mass * reward)
            value["hinge"] = ae.bounded(value["hinge"] + mass * max(F(), -reward - eta))
            counts["q_terminal_terms"] += 1
    counts["q_vector_queries"] += 1
    return value


def validate_values(graph, values, eta, counts):
    need(type(eta) is F and -1 <= eta <= 3 and type(values) is tuple
         and len(values) == len(graph["keys"]), "BASELINE_VALUE_AXES")
    for k, value in enumerate(values):
        i, _fee = graph["keys"][k]
        need(type(value) is dict and set(value) == set(FIELDS)
             and all(type(value[name]) is F for name in FIELDS), "VALUE_SCHEMA")
        for x in value.values():
            ae.bounded(x)
        need(-3 <= value["mean"] <= 1 and graph["ticks"][i] + 1 <= value["calls"] <= 7
             and 0 <= value["hinge"] <= max(F(), 3 - eta), "VALUE_DOMAIN")
    for k, (i, _fee) in enumerate(graph["keys"]):
        expected = q_vector(graph, k, graph["actions"][i], values, eta, counts)
        need(values[k] == expected, "ALL_STATE_BASELINE_BELLMAN_IDENTITY")
        counts["baseline_bellman_rows_verified"] += 1
        counts["baseline_bellman_components_verified"] += 3


def certify_world(graph, baseline_values, saved_pmf, saved_mu, selections, eta, counts):
    """One baseline forward + one fixed composite forward; no subset search."""
    counts["world_certificate_attempts"] += 1
    checked_graph(graph, counts)
    validate_values(graph, baseline_values, eta, counts)
    size = len(graph["keys"])
    need(type(saved_mu) is tuple and len(saved_mu) == size and saved_mu[0] == 1
         and all(type(p) is F and 0 <= p <= 1 for p in saved_mu), "BASELINE_OCCUPANCY_AXIS")
    ae.checked_pmf(saved_pmf)
    need(type(selections) is dict, "SAVED_SELECTION_MAPPING")
    advantages = {}
    full_policy = bytearray(graph["actions"][i] for i, _fee in graph["keys"])
    for k, action in sorted(selections.items()):
        need(type(k) is int and 0 <= k < size and saved_mu[k] > 0,
             "SELECTED_ORIGINAL_POSITIVE_SUPPORT")
        i, _fee = graph["keys"][k]
        need(type(action) is int and 0 <= action < 6 and graph["masks"][i][action]
             and action != graph["actions"][i], "CHANGED_LEGAL_SAVED_ACTION")
        q = q_vector(graph, k, action, baseline_values, eta, counts)
        delta = ae.difference(q, baseline_values[k])
        need(ae.locally_safe(delta), "STORED_TARGET_NOT_LOCALLY_SAFE")
        advantages[k] = delta
        full_policy[k] = action
    # This is not a new candidate: it is exactly the union of the frozen targets.
    old, mu0 = ae.forward(graph, {}, counts, "baseline")
    need(old == saved_pmf and mu0 == saved_mu, "SAVED_BASELINE_FORWARD_IDENTITY")
    need(ae.vector(old, eta) == baseline_values[0], "BASELINE_ROOT_VALUE_IDENTITY")
    actual, mu = ae.forward(graph, selections, counts, "composite")
    weighted, rows, selected_positive = zero(), [], 0
    for k, ((i, fee), occupancy) in enumerate(zip(graph["keys"], mu)):
        selected = k in selections
        action = full_policy[k]
        need(action == (selections[k] if selected else graph["actions"][i]),
             "COMPLETE_SUPPORT_DEFAULT_ACTION")
        delta = advantages[k] if selected else zero()
        if selected:
            add_scaled(weighted, delta, occupancy)
            selected_positive += int(occupancy > 0)
        if occupancy or selected:
            rows.append({"augmented_id": k, "physical_id": i, "fee": fee,
                "tick": graph["ticks"][i], "baseline_action": graph["actions"][i],
                "composite_action": action, "selected_in_frozen_table": selected,
                "baseline_occupancy": mu0[k], "composite_occupancy": occupancy,
                "newly_reached_fallback": mu0[k] == 0 and occupancy > 0,
                "baseline_q_advantage": delta})
        if mu0[k] == 0 and occupancy > 0:
            need(not selected and action == graph["actions"][i], "NEW_REACH_BASELINE_FALLBACK")
            counts["newly_reached_baseline_fallback_nodes"] += 1
    actual_delta = ae.difference(ae.vector(actual, eta), ae.vector(old, eta))
    need(actual_delta == weighted, "CANDIDATE_OCCUPANCY_PERFORMANCE_DIFFERENCE")
    counts["performance_difference_vector_checks"] += 1
    counts["performance_difference_component_checks"] += 3
    lower = ae.lower_gain(weighted)
    need(weighted["mean"] >= 0 and weighted["calls"] <= 0 and weighted["hinge"] <= 0,
         "COMPOSITE_COMPONENTWISE_DOMINANCE")
    need((not selections and lower == 0 and actual == old)
         or (selections and selected_positive > 0 and lower > 0),
         "FIRST_SELECTED_REACH_STRICTNESS")
    before, after = ae.tail_metrics(old, counts), ae.tail_metrics(actual, counts)
    slack = ae.bounded(eta + 20 * ae.vector(old, eta)["hinge"] - before["risk"])
    need(slack >= 0 and after["risk"] - before["risk"] <= slack + 20 * weighted["hinge"]
         and after["J"] - before["J"] >= lower - slack / 4, "WORLD_ANCHOR_SLACK_BOUND")
    counts["world_certificates_completed"] += 1
    return {"old_pmf": old, "composite_pmf": actual, "policy_bytes": bytes(full_policy),
        "occupancy_rows": rows, "report": {"mean_calls_hinge_change": weighted,
        "fixed_eta": eta, "J_lower_at_pooled_eta": lower, "baseline_eta_slack": slack,
        "baseline_metrics": before, "composite_metrics": after,
        "selected_nodes": len(selections), "selected_nodes_with_positive_composite_occupancy": selected_positive,
        "all_seven_ticks_composed": True, "candidate_occupancy_identity": True,
        "no_baseline_occupancy_sum_used_as_composite_prediction": True,
        "parameter_realizability_verified": False, "decision": None}}


def pooled_certificate(baseline, composite, summed_delta, eta, saved_baseline, counts):
    need(baseline == saved_baseline, "ORIGINAL_POOLED_BASELINE_IDENTITY")
    old = ae.tail_metrics(baseline, counts, ae.POOL_BITS, ae.MAX_POOL_ATOMS)
    new = ae.tail_metrics(composite, counts, ae.POOL_BITS, ae.MAX_POOL_ATOMS)
    need(old["eta"] == eta, "UNCHANGED_ORIGINAL_POOLED_OPTIMAL_ETA")
    before, after = ae.vector(baseline, eta, ae.POOL_BITS), ae.vector(composite, eta, ae.POOL_BITS)
    actual_delta = {name: ae.bounded(after[name] - before[name], ae.POOL_BITS) for name in FIELDS}
    need(actual_delta == summed_delta, "POOLED_CANDIDATE_OCCUPANCY_VECTOR_IDENTITY")
    lower = ae.bounded(summed_delta["mean"] - 5 * summed_delta["hinge"]
                       - ae.CALL_COST * summed_delta["calls"], ae.POOL_BITS)
    need(summed_delta["mean"] >= 0 and summed_delta["calls"] <= 0 and summed_delta["hinge"] <= 0
         and new["risk"] - old["risk"] <= 20 * summed_delta["hinge"]
         and new["J"] - old["J"] >= lower >= 0, "POOLED_SUFFICIENT_NDU_BOUND")
    counts["pooled_certificate_checks"] += 1
    return {"baseline": old, "composite": new, "fixed_eta": eta, "vector_change": summed_delta,
        "J_lower": lower, "actual_changes": {name: ae.bounded(new[name] - old[name], ae.POOL_BITS)
            for name in ("mean", "risk", "calls", "J")},
        "strict_J_certified_on_saved_TRAIN": lower > 0,
        "abstract_world_indexed_policy_only": True, "production_eligible": False,
        "parameter_realizability_verified": False, "decision": None}
