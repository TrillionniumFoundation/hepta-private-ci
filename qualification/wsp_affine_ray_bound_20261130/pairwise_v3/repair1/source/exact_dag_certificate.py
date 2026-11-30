"""Exact dyadic finite-DAG certificates for supplied, deployed action arrays.

No neural inference or optimizer is included. The caller must bind action arrays
to actual serialized-head forwards. This independent checker only binds their
bytes, source graph bytes and exact algebra under the stored numeric graph.
"""
from fractions import Fraction
import hashlib
import json
import math
from pathlib import Path
import time

TERMINAL = (0, 4, 5)
MAX_STATES = 20000


def rational(value):
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError("finite JSON number required")
    if isinstance(value, float) and not math.isfinite(value):
        raise ValueError("nonfinite source value")
    return Fraction(value)


def pair(value):
    return {"numerator": str(value.numerator), "denominator": str(value.denominator)}


def validate(graph, old_actions, new_actions):
    n = len(graph["states"])
    if graph["schema"] != "hepta-own-law-full-task-v1" or not 0 < n <= MAX_STATES:
        raise ValueError("full graph contract")
    if graph["public"]["deadline"] != 6:
        raise ValueError("fixed six-tick profile")
    order, masks, raw_edges = graph["order"], graph["masks"], graph["edges"]
    if (any(type(i) is not int for i in order) or sorted(order) != list(range(n))
            or len(masks) != n or len(raw_edges) != n):
        raise ValueError("complete graph dimensions")
    initial = graph["initial"]
    if isinstance(initial, bool) or not isinstance(initial, int) or not 0 <= initial < n:
        raise ValueError("initial node")
    for actions in (old_actions, new_actions):
        if len(actions) != n:
            raise ValueError("complete action array")
        for index, action in enumerate(actions):
            if isinstance(action, bool) or not isinstance(action, int) or not 0 <= action < 6:
                raise ValueError("integer action required")
            if len(masks[index]) != 6 or any(type(x) is not bool for x in masks[index]):
                raise ValueError("legal mask")
            if not masks[index][action]:
                raise ValueError("illegal deployed action")
    terminal = [[rational(x) for x in row] for row in graph["terminal"]]
    if len(terminal) != n or any(len(row) != 6 for row in terminal):
        raise ValueError("terminal payoff layout")
    position = {node: i for i, node in enumerate(order)}
    edges, max_probability_error, edge_count = [], Fraction(0), 0
    for node, row in enumerate(raw_edges):
        if len(row) != 3:
            raise ValueError("three continuation actions")
        tick = graph["states"][node]["tick"]
        if isinstance(tick, bool) or not isinstance(tick, int) or not 0 <= tick <= 6:
            raise ValueError("fixed integer tick")
        converted = []
        for offset, outgoing in enumerate(row):
            if (not masks[node][offset + 1] and outgoing) or len(outgoing) > 3:
                raise ValueError("original finite branch contract")
            cooked = []
            for entry in outgoing:
                if len(entry) != 3:
                    raise ValueError("edge layout")
                probability, after, fee = entry
                probability, fee = rational(probability), rational(fee)
                if isinstance(after, bool) or not isinstance(after, int) or not 0 <= after < n:
                    raise ValueError("edge destination")
                if probability < 0 or fee < 0 or position[after] <= position[node]:
                    raise ValueError("nonnegative acyclic graph required")
                if graph["states"][after]["tick"] != tick + 1:
                    raise ValueError("one-tick continuing edge")
                cooked.append((probability, after, fee))
                edge_count += 1
            if masks[node][offset + 1]:
                if not cooked:
                    raise ValueError("legal continuation without edges")
                error = abs(sum((p for p, _, _ in cooked), Fraction(0)) - 1)
                max_probability_error = max(max_probability_error, error)
            converted.append(cooked)
        edges.append(converted)
    if max_probability_error > Fraction(1, 50000000000):
        raise ValueError("source graph normalization contract")
    return n, order, initial, masks, terminal, edges, max_probability_error, edge_count


def certify(graph, old_actions, new_actions):
    started = time.process_time()
    n, order, initial, masks, terminal, edges, probability_error, edge_count = validate(
        graph, old_actions, new_actions)

    def evaluate(actions):
        values = [Fraction(0) for _ in range(n)]
        for node in reversed(order):
            action = actions[node]
            values[node] = terminal[node][action] if action in TERMINAL else sum(
                (p * (values[after] - fee) for p, after, fee in edges[node][action - 1]), Fraction(0))
        return values

    old, new = evaluate(old_actions), evaluate(new_actions)
    selected_advantage = []
    for node, action in enumerate(new_actions):
        q = terminal[node][action] if action in TERMINAL else sum(
            (p * (old[after] - fee) for p, after, fee in edges[node][action - 1]), Fraction(0))
        selected_advantage.append(q - old[node])
    occupancy = [Fraction(0) for _ in range(n)]
    occupancy[initial] = Fraction(1)
    for node in order:
        action = new_actions[node]
        if action not in TERMINAL:
            for p, after, _ in edges[node][action - 1]:
                occupancy[after] += occupancy[node] * p
    delta = new[initial] - old[initial]
    advantage_sum = sum((d * a for d, a in zip(occupancy, selected_advantage)), Fraction(0))
    reward = sum((occupancy[i] * terminal[i][new_actions[i]] for i in order
                  if new_actions[i] in TERMINAL), Fraction(0))
    expense = sum((occupancy[i] * p * fee for i in order if new_actions[i] not in TERMINAL
                   for p, _, fee in edges[i][new_actions[i] - 1]), Fraction(0))
    if delta != advantage_sum or new[initial] != reward - expense:
        raise ArithmeticError("independent exact PDI/payoff identity failed")
    harmful = [i for i, a in enumerate(selected_advantage) if a < 0]
    reached_harmful = [i for i in harmful if occupancy[i] > 0]
    positive_reached = [i for i, a in enumerate(selected_advantage) if a > 0 and occupancy[i] > 0]
    differences = [b - a for a, b in zip(old, new)]
    return dict(
        schema="hepta-exact-dyadic-policy-certificate-v1",
        status="EXACT_STORED_GRAPH_ALGEBRA_COMPLETED",
        state_count=n, edge_count=edge_count, initial=initial,
        old_initial_value=pair(old[initial]), new_initial_value=pair(new[initial]),
        initial_delta=pair(delta), incumbent_advantage_sum=pair(advantage_sum),
        expected_reward=pair(reward), expected_expense=pair(expense),
        exact_PDI_residual=pair(delta - advantage_sum),
        all_graph_selected_advantages_nonnegative=not harmful,
        negative_advantage_nodes=len(harmful), negative_advantage_nodes_first32=harmful[:32],
        reached_negative_advantage_nodes=len(reached_harmful),
        positive_advantage_reached_nodes=len(positive_reached),
        minimum_selected_advantage=pair(min(selected_advantage)),
        all_state_values_nondecreasing=min(differences) >= 0,
        minimum_state_value_delta=pair(min(differences)),
        initial_value_strictly_increases=delta > 0,
        conditional_monotone_policy_theorem_applies=not harmful,
        terminal_mass=pair(sum((occupancy[i] for i in order if new_actions[i] in TERMINAL), Fraction(0))),
        maximum_exact_outgoing_normalization_error=pair(probability_error),
        numeric_scope="Exact rational operations on stored JSON binary64 values; no renormalization.",
        law_scope="Nonnegative weighted finite DAG; physical law and graph completeness remain source-contract assumptions.",
        action_binding="Action bytes checked by CLI; actual serialized head-to-action forward remains caller responsibility.",
        full_model_forwards=0, optimizer_steps=0, neural_derivatives=0,
        exact_policy_DPs=2, exact_candidate_occupancy_passes=1,
        cpu_seconds=time.process_time() - started)


def read_json_bytes(path, cap):
    with Path(path).open("rb") as handle:
        raw = handle.read(cap + 1)
    if len(raw) > cap:
        raise ValueError("input byte cap")
    if Path(path).suffix == ".gz":
        import gzip
        import io
        with gzip.GzipFile(fileobj=io.BytesIO(raw)) as handle:
            decoded = handle.read(cap + 1)
        if len(decoded) > cap:
            raise ValueError("decompressed input cap")
    else:
        decoded = raw
    def unique(pairs):
        result = {}
        for key, value in pairs:
            if key in result:
                raise ValueError("duplicate JSON key")
            result[key] = value
        return result
    def invalid(value):
        raise ValueError("nonfinite JSON constant: " + value)
    data = json.loads(decoded, object_pairs_hook=unique, parse_constant=invalid)
    return data, hashlib.sha256(raw).hexdigest()


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser()
    parser.add_argument("--graph", type=Path, required=True)
    parser.add_argument("--actions", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    graph, graph_sha = read_json_bytes(args.graph, 32 * 1024 * 1024)
    actions, actions_sha = read_json_bytes(args.actions, 1024 * 1024)
    answer = certify(graph, actions["old_actions"], actions["candidate_actions"])
    answer.update(graph_sha256=graph_sha, actions_sha256=actions_sha,
                  checker_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest())
    with args.output.open("x") as handle:
        json.dump(answer, handle, sort_keys=True, indent=1, allow_nan=False)
        handle.write("\n")
