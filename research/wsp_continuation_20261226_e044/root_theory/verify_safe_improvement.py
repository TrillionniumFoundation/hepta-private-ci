"""Independent exact-rational qualification of fixed CVaR support.

No checkpoints, fits, random worlds, holdouts, or remote calls. Forward path
enumeration and backward policy evaluation are independent routes.
"""
from collections import defaultdict
from fractions import Fraction as F
from itertools import product
import hashlib
import json
from pathlib import Path

BETA, TAIL, CALL = F(1, 4), F(1, 20), F(1, 100)
HINGE = BETA / TAIL


def terminal(rewards):
    return tuple((F(p), None, F(r)) for p, r in rewards)


def certain(reward):
    return terminal([(1, reward)])


def transition(child):
    return ((F(1), child, None),)


def utility(reward, eta):
    return reward - HINGE * max(-reward - eta, F(0))


def paths(graph, policy, initial=0):
    """Expand every path, without backward values or occupancy DP."""
    results = []

    def walk(node, mass, count, visited):
        assert node not in visited
        for probability, child, reward in graph[node][policy[node]]:
            assert 0 < probability <= 1
            next_mass = mass * probability
            if child is None:
                results.append((reward, next_mass, count + 1, visited + (node,)))
            else:
                assert child > node
                walk(child, next_mass, count + 1, visited + (node,))
        assert sum(x[0] for x in graph[node][policy[node]]) == 1

    walk(initial, F(1), 0, ())
    assert sum(row[1] for row in results) == 1
    return results


def summarize(rows, eta=None):
    pmf, calls = defaultdict(F), F(0)
    for reward, mass, count, _ in rows:
        pmf[reward] += mass
        calls += mass * count
    mean = sum((r * p for r, p in pmf.items()), F(0))
    remaining, total_loss = TAIL, F(0)
    for reward, mass in sorted(pmf.items()):
        take = min(remaining, mass)
        remaining -= take
        total_loss -= take * reward
        if not remaining:
            break
    assert remaining == 0
    cvar = total_loss / TAIL
    objective = mean - BETA * cvar - CALL * calls
    out = dict(mean=mean, cvar95=cvar, calls=calls, J=objective)
    if eta is not None:
        support = sum((p * utility(r, eta) for r, p in pmf.items()), F(0))
        support -= CALL * calls + BETA * eta
        out.update(F_eta=support, eta_gap=objective - support)
        assert objective >= support
    return out


def baseline_eta(rows):
    choices = sorted({-row[0] for row in rows})
    values = [summarize(rows, eta)["F_eta"] for eta in choices]
    index = max(range(len(choices)), key=lambda i: values[i])
    assert values[index] == summarize(rows)["J"]
    return choices[index]


def backward(graph, policy, eta):
    values, q = {}, {}
    for node in sorted(graph, reverse=True):
        row = []
        for edges in graph[node]:
            value = -CALL
            for p, child, reward in edges:
                value += p * (utility(reward, eta) if child is None else values[child])
            row.append(value)
        q[node], values[node] = row, row[policy[node]]
    return values, q


def occupancy_from_paths(rows):
    result = defaultdict(F)
    for _, mass, _, visited in rows:
        for node in visited:
            result[node] += mass
    return result


def all_policies(graph):
    nodes = sorted(graph)
    return [dict(zip(nodes, actions)) for actions in product(
        *(range(len(graph[node])) for node in nodes))]


def check_pairs(graph):
    checked = safe_pairs = strict_safe_pairs = 0
    for parent in all_policies(graph):
        parent_rows = paths(graph, parent)
        eta = baseline_eta(parent_rows)
        parent_metrics = summarize(parent_rows, eta)
        values, q = backward(graph, parent, eta)
        assert values[0] - BETA * eta == parent_metrics["J"]
        for candidate in all_policies(graph):
            candidate_rows = paths(graph, candidate)
            candidate_metrics = summarize(candidate_rows, eta)
            occupancy = occupancy_from_paths(candidate_rows)
            advantages = {s: q[s][candidate[s]] - values[s] for s in graph}
            difference = sum((d * advantages[s] for s, d in occupancy.items()), F(0))
            assert difference == candidate_metrics["F_eta"] - parent_metrics["F_eta"]
            assert candidate_metrics["J"] - parent_metrics["J"] >= difference
            if all(advantages[s] >= 0 for s in occupancy):
                safe_pairs += 1
                assert candidate_metrics["J"] >= parent_metrics["J"]
                if difference > 0:
                    strict_safe_pairs += 1
                    assert candidate_metrics["J"] > parent_metrics["J"]
            checked += 1
    return dict(policy_pairs=checked, safe_pairs=safe_pairs,
                strict_safe_pairs=strict_safe_pairs)


def unreachable_counterexample(graph):
    parent, candidate = {0: 0, 1: 0}, {0: 1, 1: 1}
    parent_rows, candidate_rows = paths(graph, parent), paths(graph, candidate)
    eta = baseline_eta(parent_rows)
    values, q = backward(graph, parent, eta)
    old_occupancy = occupancy_from_paths(parent_rows)
    new_occupancy = occupancy_from_paths(candidate_rows)
    advantages = {s: q[s][candidate[s]] - values[s] for s in graph}
    assert set(old_occupancy) == {0}
    assert all(advantages[s] >= 0 for s in old_occupancy)
    assert advantages[1] < 0 and new_occupancy[1] == 1
    before, after = summarize(parent_rows, eta), summarize(candidate_rows, eta)
    assert after["J"] < before["J"]
    return dict(eta=eta, before=before, after=after, advantages=advantages,
                old_occupancy=dict(old_occupancy), new_occupancy=dict(new_occupancy))


def pooling_counterexample():
    world_a = {0: [terminal([(F(1, 20), -3), (F(1, 20), 0), (F(9, 10), 1)]),
                   terminal([(F(1, 10), -2), (F(9, 10), 1)])]}
    world_b = {0: [certain(1), certain(1)]}
    parents = [paths(world_a, {0: 0}), paths(world_b, {0: 0})]
    candidates = [paths(world_a, {0: 1}), paths(world_b, {0: 1})]
    individual_etas = [F(2), F(-1)]
    gains = []
    for old, new, eta in zip(parents, candidates, individual_etas):
        before, after = summarize(old, eta), summarize(new, eta)
        assert before["eta_gap"] == 0
        gain = after["F_eta"] - before["F_eta"]
        assert gain >= 0
        gains.append(gain)
    pool = lambda groups: [(r, p / 2, n, v) for rows in groups for r, p, n, v in rows]
    old_pool, new_pool = pool(parents), pool(candidates)
    eta = baseline_eta(old_pool)
    before, after = summarize(old_pool, eta), summarize(new_pool, eta)
    assert after["J"] < before["J"]
    return dict(individual_etas=individual_etas, individual_support_gains=gains,
                pooled_eta=eta, pooled_before=before, pooled_after=after)


def fee_alias_example():
    eta, rows, safe_sets = F(1, 2), [], []
    for fee in (F(0), F(1, 2)):
        graph = {0: [certain(-fee), transition(1)],
                 1: [terminal([(F(4, 5), 1 - fee), (F(1, 5), -1 - fee)])]}
        values, q = backward(graph, {0: 0, 1: 0}, eta)
        safe = [a for a, value in enumerate(q[0]) if value >= values[0]]
        safe_sets.append(set(safe))
        rows.append(dict(fee=fee, baseline_action=0, safe_actions=safe,
                         continue_advantage=q[0][1] - values[0]))
    intersection = sorted(set.intersection(*safe_sets))
    assert intersection == [0]
    assert rows[0]["continue_advantage"] > 0 and rows[1]["continue_advantage"] < 0
    return dict(eta=eta, rows=rows, common_hidden_safe_intersection=intersection,
                meaning="A shared deterministic readout cannot realize a safe strict change here.")


def tie_envelope():
    anchor, safe, checked = 1, {1, 3}, 0
    for q in product((-1, 0, 1, 2), repeat=4):
        if not (F(q[0]) <= F(q[anchor]) - F(1, 10) and q[2] <= q[anchor]):
            continue
        action = max(range(4), key=lambda a: q[a])
        assert action in safe
        checked += 1
    zero_margin_q = (1, 1, 0, 0)
    assert zero_margin_q[0] <= zero_margin_q[anchor]
    assert max(range(4), key=lambda a: zero_margin_q[a]) not in safe
    return dict(qualified_score_vectors=checked, zero_margin_counterexample=zero_margin_q)


def encode(value):
    if isinstance(value, F):
        return {"exact": str(value), "display": float(value)}
    raise TypeError(type(value))


def main():
    graph_a = {0: [certain(0), transition(1), certain(F(1, 4))],
               1: [certain(1), certain(-1), certain(0)]}
    graph_b = {0: [terminal([(F(19, 20), 1), (F(1, 20), -2)]),
                    ((F(1, 2), 1, None), (F(1, 2), 2, None))],
               1: [certain(0), terminal([(F(3, 4), 1), (F(1, 4), -1)])],
               2: [certain(F(-1, 2)), certain(F(1, 2))]}
    output = dict(schema="wsp-fixed-support-exact-qualification-v1",
                  source_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
                  kind="exact finite illustrative qualification; no fitted or empirical model claims",
                  constants=dict(beta=BETA, tail=TAIL, call=CALL, hinge=HINGE),
                  exhaustive=[check_pairs(graph_a), check_pairs(graph_b)],
                  old_occupancy_counterexample=unreachable_counterexample(graph_a),
                  per_world_eta_counterexample=pooling_counterexample(),
                  fee_alias=fee_alias_example(), safe_envelope_ties=tie_envelope(),
                  new_models=0, new_worlds=0, checkpoint_reads=0, holdout_reads=0,
                  result="PASS")
    print(json.dumps(output, indent=2, default=encode))


if __name__ == "__main__":
    main()
