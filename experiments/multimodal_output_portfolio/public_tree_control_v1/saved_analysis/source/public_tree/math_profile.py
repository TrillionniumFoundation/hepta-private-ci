"""Finite saved-data arithmetic; original edge order, no model or autodiff."""
import math

from .config import DEPTHS, VALUE_ATOL


def children(node):
    return tuple(range(1, 5)) if node == 0 else tuple(range(5 + 4 * (node - 1), 9 + 4 * (node - 1)))


def flow(value, growth, budget):
    budget.add("flow_calls")
    if not math.isfinite(value) or not math.isfinite(growth) or growth < 1.0:
        raise ValueError("flow_input")
    denominator = 4.0 + (1.0 - growth) * value
    if denominator <= 0:
        raise ValueError("flow_denominator")
    result = 4.0 * growth * value / denominator
    if not math.isfinite(result):
        raise ValueError("flow_output")
    return result


def actor_nodes(terminal, probabilities, growth, objective, budget, trace):
    """Raw conditional weights, with no renormalization or flattened NDU mixture."""
    values = {i: terminal[i] for i in range(5, 21)}
    trace["values_prefix"] = values
    for node in (4, 3, 2, 1, 0):
        budget.add("reconstructed_nodes")
        trace["current_node"] = node
        q = [terminal[node]]
        trace["action_values_prefix"] = q
        for child in children(node):
            trace["current_child"] = child
            q.append(values[child] if objective == "risk_neutral" else flow(values[child], growth, budget))
        values[node] = math.fsum(p * value for p, value in zip(probabilities[node], q))
        if not math.isfinite(values[node]) or values[node] < -4.0 - VALUE_ATOL or values[node] > VALUE_ATOL:
            raise ValueError("reconstructed_node_domain")
    return values


def enumerate_path_scores(terminal, growth, objective, budget, trace):
    """All 21 paths, preserving the original one-flow-per-edge operation order."""
    scores = []
    trace["path_score_prefix"] = scores
    for index, depth in enumerate(DEPTHS):
        budget.add("path_scores")
        value = terminal[index]
        trace["current_path"] = {"index": index, "depth": depth, "completed_flows": 0, "value": value}
        if objective != "risk_neutral":
            for _ in range(depth):
                value = flow(value, growth, budget)
                trace["current_path"]["completed_flows"] += 1
                trace["current_path"]["value"] = value
        scores.append(value)
    optimum = max(scores)
    ties = [i for i, value in enumerate(scores) if value == optimum]
    return scores, optimum, ties


def bellman_max(terminal, growth, objective, budget, trace):
    """Independent backward maximum over STOP and four continuation actions."""
    values = {i: terminal[i] for i in range(5, 21)}
    choices = {i: [i] for i in range(5, 21)}
    trace["Bellman_values_prefix"], trace["Bellman_choices_prefix"] = values, choices
    for node in (4, 3, 2, 1, 0):
        budget.add("dp_nodes")
        alternatives = [(terminal[node], [node])]
        trace["current_Bellman_node"] = node
        trace["current_Bellman_actions"] = alternatives
        for child in children(node):
            value = values[child] if objective == "risk_neutral" else flow(values[child], growth, budget)
            alternatives.append((value, choices[child]))
        best = max(value for value, _ in alternatives)
        values[node] = best
        choices[node] = sorted(i for value, paths in alternatives if value == best for i in paths)
    return values, choices


def solve_tree(terminal, growth, objective, budget, comparisons, trace):
    scores, optimum, ties = enumerate_path_scores(terminal, growth, objective, budget, trace)
    nodes, node_ties = bellman_max(terminal, growth, objective, budget, trace)
    comparisons.close("path_max_vs_Bellman_max", optimum, nodes[0], VALUE_ATOL)
    for index in node_ties[0]:
        comparisons.close("Bellman_selected_path_score", scores[index], optimum, VALUE_ATOL)
    near = [i for i, value in enumerate(scores) if optimum - value <= VALUE_ATOL]
    remaining = [optimum - value for value in scores if value != optimum]
    return {"path_scores": scores, "path_score_hex": [x.hex() for x in scores],
        "optimum": optimum, "ties": ties, "selected": min(ties),
        "near_ties_within_numeric_atol": near,
        "margin_to_next_distinct_score": min(remaining) if remaining else 0.0,
        "bellman_nodes": {str(i): nodes[i] for i in range(21)},
        "bellman_tied_path_indices": {str(i): node_ties[i] for i in range(21)},
        "path_and_Bellman_ties_identical": node_ties[0] == ties,
        "Bellman_minus_enumerated_optimum": nodes[0] - optimum,
        "numerical_certificate": False}


def analytic_semigroup_diagnostic(terminal, sequential_scores, growth_by_depth, budget, comparisons):
    """Single exp(depth*kappa) flow is a labeled diagnostic, never a selector."""
    rows = []
    for index, depth in enumerate(DEPTHS):
        direct = terminal[index] if depth == 0 else flow(terminal[index], growth_by_depth[depth], budget)
        comparisons.close("analytic_single_flow_vs_original_edge_order", direct, sequential_scores[index], VALUE_ATOL)
        rows.append({"path_index": index, "depth": depth, "single_flow_value": direct,
            "edge_order_value": sequential_scores[index],
            "single_minus_edge_order": direct - sequential_scores[index],
            "single_flow_hex": direct.hex(), "edge_order_hex": sequential_scores[index].hex(),
            "bitwise_equal": direct.hex() == sequential_scores[index].hex()})
    return {"rows": rows, "used_for_selection": False,
            "real_semigroup_is_not_a_binary64_identity_claim": True}
