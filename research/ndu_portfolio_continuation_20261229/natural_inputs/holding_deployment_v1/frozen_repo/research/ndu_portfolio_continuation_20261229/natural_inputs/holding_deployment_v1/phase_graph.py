"""Compile the exact finite phase quotient, without importing or running models."""
import argparse
import hashlib
import json
from pathlib import Path

from contract import (AXES, HORIZON, KINDS, MAC_BUDGETS, MAX_PROGRESS, MODEL_GENERATION,
    NEXT_COST, TICKS_PER_CU, canonical, cleanup_operations, cost_schema, digest,
    legal_actions, limits, objective, owner_remaining, phase, profile_words,
    remaining, slot_fee_ticks, spent, terminal_loss_ticks)


def build(mac_budget):
    limits(mac_budget)
    levels = [{(0, 0, 0)}]
    for slot in range(HORIZON):
        following = set()
        for progress in levels[-1]:
            following.update(next_progress for _, next_progress in legal_actions(slot, progress, mac_budget))
        if not following or len(following) > 128:
            raise ValueError("native per-layer state bound")
        levels.append(following)
    ordered = [(slot, progress) for slot, level in enumerate(levels) for progress in sorted(level)]
    if len(levels) > 40 or len(ordered) > 4096:
        raise ValueError("native total state bound including terminal")
    indices = {key:index for index, key in enumerate(ordered)}
    nodes, actions = [], []
    for state_id, (slot, progress) in enumerate(ordered):
        balance = remaining(mac_budget, progress)
        quota = owner_remaining(slot, progress)
        node = dict(id=state_id, layer=slot, progress=list(progress),
            phases={kind:phase(kind, value) for kind, value in zip(KINDS, progress)},
            completed={kind:value == maximum for kind, value, maximum in zip(KINDS, progress, MAX_PROGRESS)},
            resources_remaining=dict(zip(AXES, balance)), owner_operations_remaining=quota,
            cleanup_operations=cleanup_operations(progress),
            terminal_value_ticks=-terminal_loss_ticks(progress) if slot == HORIZON else None)
        nodes.append(node)
        for local_index, (action, following) in enumerate(legal_actions(slot, progress, mac_budget)):
            next_id = indices[(slot+1, following)]
            physical = NEXT_COST[action]
            op_cost = 1 + int(action != "wait")
            post_balance = remaining(mac_budget, following)
            post_quota = owner_remaining(slot+1, following)
            if tuple(a-b for a,b in zip(balance,physical)) != post_balance or quota-op_cost != post_quota:
                raise ValueError("quotient edge does not match physical/owner debit")
            if post_quota < HORIZON-slot-1 + cleanup_operations(following):
                raise ValueError("edge cannot preserve deadline and cleanup quota")
            actions.append(dict(state_id=state_id, local_index=local_index, action=action,
                next_state_id=next_id, count=1, resource_cost=dict(zip(AXES, physical)),
                owner_operation_cost=op_cost, fee_ticks=slot_fee_ticks(action, progress),
                next_resources_remaining=dict(zip(AXES, post_balance)),
                next_owner_operations_remaining=post_quota))
    if len(actions) > 16384:
        raise ValueError("native action-edge bound")
    state_map_digest = digest(nodes)
    declaration = objective(mac_budget)
    bindings = dict(objective_digest=digest(declaration), model_generation=MODEL_GENERATION,
                    cost_schema_digest=digest(cost_schema()), state_map_digest=state_map_digest)
    graph = dict(schema="hepta.holding-completion-phase-dag.v1", bindings=bindings,
        layer_count=len(levels), initial_state_id=indices[(0, (0, 0, 0))],
        profile_words=profile_words(), ticks_per_cu=TICKS_PER_CU,
        mac_budget=mac_budget, objective=declaration, nodes=nodes, actions=actions,
        counts=dict(states=len(nodes), actions=len(actions), atoms=len(actions),
                    layer_states=[len(level) for level in levels]),
        future_tensor_or_rng_execution=False, stochastic_continuation_claim=False)
    graph["semantic_graph_digest"] = digest(graph)
    return graph


def find_state(graph, slot, progress):
    target = list(progress)
    for node in graph["nodes"]:
        if node["layer"] == slot and node["progress"] == target:
            return node
    raise ValueError("actual phase is outside the frozen successful-execution graph")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", required=True)
    args = parser.parse_args()
    root = Path(args.output)
    root.mkdir(parents=True, exist_ok=False)
    records = []
    for budget in MAC_BUDGETS:
        graph = build(budget)
        raw = canonical(graph) + b"\n"
        filename = f"graph_{budget}.json"
        with (root/filename).open("xb") as handle:
            handle.write(raw)
        records.append(dict(name=filename, bytes=len(raw), sha256=hashlib.sha256(raw).hexdigest(),
                            counts=graph["counts"], semantic_graph_digest=graph["semantic_graph_digest"]))
    print(json.dumps(dict(graphs=records, model_execution=False, native_ndu_execution=False)))


if __name__ == "__main__":
    main()
