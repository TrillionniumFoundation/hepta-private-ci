"""Exact finite-model mean/CVaR/task-count planning on one fixed TRAIN world.

The complete source graph is pinned before execution. Terminal rewards already
include the exact accumulated fee. This computes a reference policy in the
complete state/history class; it does not fit a neural policy or reuse TEST data.
"""
from collections import defaultdict
from fractions import Fraction as F
from pathlib import Path
import argparse
import gzip
import hashlib
import importlib.util
import json
import math
import struct
import sys
import time

GRAPH_SHA = '8a13139dc52488b466ed451598828fdc3f8babfcbf11e7da8f80eabefd2f6ed7'
CHECKPOINT_SHA = 'da7e77018f55126fe75cb83b1013ac117b444314228438a1e1abde866b620e3d'


def need(ok, message):
    if not ok:
        raise ValueError(message)


def pin(raw):
    return {'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()}


def wire(value):
    return (json.dumps(value, sort_keys=True, separators=(',', ':'), allow_nan=False) + '\n').encode()


def save(path, value):
    raw = wire(value)
    path.write_bytes(raw)
    return pin(raw)


def exact_graph(obj):
    nodes, physical = obj['nodes'], obj['physical_states']
    need([x['id'] for x in nodes] == list(range(len(nodes))), 'NODE_IDS')
    need([x['id'] for x in physical] == list(range(len(physical))), 'PHYSICAL_IDS')
    need((len(nodes), len(physical), len(obj['actions'])) == (569, 554, 2195), 'FIXED_GRAPH_SIZE')
    by_node = [[] for _ in nodes]
    losses = set()
    for row in obj['actions']:
        need(row['task_decision_cost'] == 1, 'ONE_TASK_DECISION')
        node = nodes[row['node']]
        item = {'action': row['action'], 'id': row['id']}
        if 'terminal' in row:
            terminal = [(F(r), F(p)) for r, p in row['terminal']]
            need(sum((p for _, p in terminal), F()) == 1 and all(p > 0 for _, p in terminal), 'TERMINAL_MASS')
            need(row['terminal_task_decisions'] == node['tick'] + 1, 'TERMINAL_TASK_COUNT')
            item['terminal'] = terminal
            losses.update(-r for r, _ in terminal)
        else:
            edges = [(e['child'], F(e['probability'])) for e in row['edges']]
            need(sum((p for _, p in edges), F()) == 1 and all(p > 0 for _, p in edges), 'TRANSITION_MASS')
            for edge in row['edges']:
                child = nodes[edge['child']]
                need(child['tick'] == node['tick'] + 1, 'ACYCLIC_ONE_TICK')
                need(F(child['past_fee']) == F(node['past_fee']) + F(edge['fee_increment']), 'FEE_ACCUMULATOR')
            item['edges'] = edges
        by_node[row['node']].append(item)
    for node, actions in zip(nodes, by_node):
        actions.sort(key=lambda r: r['action'])
        need([a['action'] for a in actions] == node['legal'], 'COMPLETE_LEGAL_ACTIONS')
        need(physical[node['state_id']]['state']['tick'] == node['tick'], 'PHYSICAL_TICK')
    thresholds = sorted(F(x) for x in obj['loss_threshold_support'])
    need(len(thresholds) == len(set(thresholds)) == 237 and losses == set(thresholds), 'COMPLETE_LOSS_SUPPORT')
    order = sorted(range(len(nodes)), key=lambda i: (nodes[i]['tick'], i))
    need(nodes[0]['tick'] == 0 and F(nodes[0]['past_fee']) == 0, 'ROOT')
    return nodes, physical, by_node, thresholds, order


def distribution(policy, nodes, by_node, order):
    reached = [F() for _ in nodes]
    reached[0] = F(1)
    joint = defaultdict(F)
    count_from_flow = F()
    for i in order:
        if not reached[i]:
            continue
        count_from_flow += reached[i]
        row = next(a for a in by_node[i] if a['action'] == policy[i])
        if 'terminal' in row:
            for reward, probability in row['terminal']:
                joint[reward, nodes[i]['tick'] + 1] += reached[i] * probability
        else:
            for child, probability in row['edges']:
                reached[child] += reached[i] * probability
    need(sum(joint.values(), F()) == 1, 'COMPLETE_POLICY_PMF')
    count = sum((p * n for (r, n), p in joint.items()), F())
    need(count == count_from_flow, 'OCCUPANCY_EQUALS_TERMINAL_TASK_COUNT')
    mean = sum((p * r for (r, n), p in joint.items()), F())
    thresholds = sorted({-r for r, n in joint})
    eta_values = [(eta, eta + 20 * sum((p * max(-r - eta, F()) for (r, n), p in joint.items()), F())) for eta in thresholds]
    eta, risk = min(eta_values, key=lambda x: (x[1], x[0]))
    value = mean - risk / 4 - count / 100
    return {'joint': joint, 'reached': reached, 'mean': mean, 'CVaR95_loss': risk,
            'calls': count, 'J': value, 'minimizing_eta': eta}


def public_metrics(dist):
    keys = ('mean', 'CVaR95_loss', 'calls', 'J')
    return {**{key: str(dist[key]) for key in keys},
            'display': {key: float(dist[key]) for key in keys},
            'positive_reach_augmented_states': sum(p > 0 for p in dist['reached']),
            'terminal_atoms': len(dist['joint']), 'minimizing_eta': str(dist['minimizing_eta'])}


def private_distribution(dist):
    return {**public_metrics(dist),
            'joint': [{'reward': str(r), 'calls': n, 'mass': str(p)} for (r, n), p in sorted(dist['joint'].items())],
            'reach': [str(p) for p in dist['reached']]}


def dp_at_threshold(eta, by_node, order):
    values = [F() for _ in by_node]
    actions = [None for _ in by_node]
    for i in reversed(order):
        best, chosen = None, None
        for row in by_node[i]:
            if 'terminal' in row:
                value = sum((p * (reward - 5 * max(-reward - eta, F())) for reward, p in row['terminal']), F())
            else:
                value = sum((p * values[child] for child, p in row['edges']), F())
            value -= F(1, 100)
            if best is None or value > best:
                best, chosen = value, row['action']
        values[i], actions[i] = best, chosen
    return values[0] - eta / 4, actions, values


def run(args):
    started_cpu, started_wall = time.process_time(), time.monotonic()
    args.output.mkdir(parents=True, exist_ok=False)
    graph_raw, checkpoint_raw = args.graph.read_bytes(), args.checkpoint.read_bytes()
    need(pin(graph_raw)['sha256'] == GRAPH_SHA, 'FROZEN_GRAPH')
    need(pin(checkpoint_raw)['sha256'] == CHECKPOINT_SHA, 'FROZEN_CHECKPOINT')
    obj, artifact = json.loads(gzip.decompress(graph_raw)), json.loads(gzip.decompress(checkpoint_raw))
    nodes, physical, by_node, thresholds, order = exact_graph(obj)
    protocol = {'schema': 'hepta.wsp.fixed-train-exact-cvar-reference-protocol.v1',
                'graph': pin(graph_raw), 'checkpoint': pin(checkpoint_raw), 'source': pin(Path(__file__).read_bytes()),
                'fixed_TRAIN_index': 0, 'new_worlds': 0, 'threshold_count': 237,
                'objective': 'E[R] - CVaR_0.95(-R)/4 - E[task decisions]/100',
                'terminal_reward_already_includes_all_exact_fees': True,
                'threshold_grid': 'all possible terminal loss atoms in the complete fixed graph',
                'recursion': 'V_eta(z) = max_a (terminal E[R-5*(-R-eta)+] or E[V_eta(child)]) - 1/100',
                'root_objective': 'V_eta(root) - eta/4',
                'ties': 'lowest legal action, then smallest eta',
                'policy_class': 'deterministic policies on the observable state/history plus exact accumulated fee',
                'scope': 'one fixed finite normalized own-model law; no out-of-sample or neural realizability claim',
                'fitting': False, 'gradient_updates': 0, 'LP_solves': 0,
                'protocol_written_before_parent_Actor_and_DP': True}
    protocol_pin = save(args.output / 'PROTOCOL.public.json', protocol)
    loader_path = args.source_root / 'actor_loader.py'
    need(pin(loader_path.read_bytes()) == obj['inventory']['source_pins']['actor_loader.py'], 'PINNED_ACTOR_LOADER')
    spec = importlib.util.spec_from_file_location('pinned_wsp_actor_loader', loader_path)
    loader = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(loader)
    import numpy as np
    source_bytes = {name: (args.source_root / 'reference' / name).read_bytes() for name in loader.PINS}
    counts = defaultdict(int)
    Policy, legal, choose, identity = loader.load(np, source_bytes, counts)
    counts['parent_full_actor_constructor_attempts'] += 1
    actor = Policy(artifact)
    counts['parent_full_actor_constructor_returns'] += 1
    parent_actions, predictions = [], []
    for item in physical:
        state = item['state']
        before = wire(state)
        counts['parent_full_Actor_predict_attempts'] += 1
        pred = actor.predict(obj['public'], state)
        counts['parent_full_Actor_predict_returns'] += 1
        mask = legal(obj['public'], state)
        action = choose(pred, mask)
        need(wire(state) == before and type(action) is int and mask[action], 'ORIGINAL_PARENT_ACTION')
        values = pred['q'] + [pred['belief'], pred['logit']] + pred['mass'] + pred['bank']
        need(len(values) == 50 and all(math.isfinite(v) for v in values), 'FINITE_COMPLETE_PREDICTION')
        parent_actions.append(action)
        predictions.append({'physical_id': item['id'], 'action': action,
                            'prediction_f64le': struct.pack('<' + 'd' * len(values), *values).hex()})
    baseline_policy = [parent_actions[node['state_id']] for node in nodes]
    baseline = distribution(baseline_policy, nodes, by_node, order)
    archived_check = {'supplied': args.archived_train_pmf is not None}
    if args.archived_train_pmf is not None:
        raw = args.archived_train_pmf.read_bytes()
        records = json.loads(gzip.decompress(raw))
        record = next(r for r in records if r['world'] == '0000')
        archived = {(F(r['reward']), r['calls']): F(r['mass']) for r in record['parent']}
        archived_check.update({'source': pin(raw), 'parent_PMF_exact_match': archived == baseline['joint'],
                               'cross_contract_comparison_only': True})
    grid, best_value, selected_eta, selected_policy, selected_values = [], None, None, None, None
    dp_cpu = time.process_time()
    for eta in thresholds:
        value, policy, values = dp_at_threshold(eta, by_node, order)
        grid.append({'eta': str(eta), 'optimal_transformed_objective': str(value)})
        if best_value is None or value > best_value:
            best_value, selected_eta, selected_policy, selected_values = value, eta, policy, values
    dp_seconds = time.process_time() - dp_cpu
    optimal = distribution(selected_policy, nodes, by_node, order)
    need(optimal['J'] == best_value, 'DP_EQUALS_EXACT_PMF_OBJECTIVE')
    transformed = selected_eta + 20 * sum((p * max(-r - selected_eta, F()) for (r, n), p in optimal['joint'].items()), F())
    need(transformed == optimal['CVaR95_loss'], 'SELECTED_THRESHOLD_MINIMIZES_ACTUAL_CVAR')
    delta = {'mean_improvement': optimal['mean'] - baseline['mean'],
             'CVaR_reduction': baseline['CVaR95_loss'] - optimal['CVaR95_loss'],
             'task_calls_saved': baseline['calls'] - optimal['calls'],
             'J_improvement': optimal['J'] - baseline['J']}
    nondegrade = all(value >= 0 for key, value in delta.items() if key != 'J_improvement')
    aliases = defaultdict(list)
    for i, node in enumerate(nodes):
        if optimal['reached'][i]:
            aliases[node['state_id']].append({'node': i, 'action': selected_policy[i], 'past_fee': node['past_fee']})
    conflicts = [rows for rows in aliases.values() if len({r['action'] for r in rows}) > 1]
    private = {'baseline': private_distribution(baseline), 'optimal': private_distribution(optimal),
               'baseline_actions': baseline_policy, 'optimal_actions': selected_policy,
               'selected_eta': str(selected_eta), 'selected_dp_values': [str(v) for v in selected_values],
               'grid': grid, 'baseline_predictions': predictions,
               'positive_reach_fee_alias_action_conflicts': conflicts, 'actor_identity': identity}
    private_raw = gzip.compress(wire(private), mtime=0)
    (args.output / 'REFERENCE.private.json.gz').write_bytes(private_raw)
    need(args.graph.read_bytes() == graph_raw and args.checkpoint.read_bytes() == checkpoint_raw, 'UNCHANGED_INPUTS')
    report = {'schema': 'hepta.wsp.fixed-train-exact-cvar-reference.v1', 'passed': True,
              'protocol': protocol_pin, 'private_evidence': pin(private_raw),
              'fixed_TRAIN_index': 0, 'graph': pin(graph_raw), 'checkpoint': pin(checkpoint_raw),
              'physical_states': len(physical), 'exact_fee_states': len(nodes),
              'legal_action_rows': len(obj['actions']), 'thresholds_enumerated': len(thresholds),
              'parent': public_metrics(baseline), 'optimal_reference': public_metrics(optimal),
              'improvements': {k: str(v) for k, v in delta.items()},
              'improvements_display': {k: float(v) for k, v in delta.items()},
              'reference_satisfies_all_three_parent_component_constraints': nondegrade,
              'also_solves_component_constrained_problem': nondegrade,
              'selected_eta': str(selected_eta), 'archived_parent_PMF_comparison': archived_check,
              'positive_reach_fee_alias_action_conflicts': len(conflicts),
              'positive_reach_actions_different_from_parent': sum(optimal['reached'][i] > 0 and selected_policy[i] != baseline_policy[i] for i in range(len(nodes))),
              'counts': dict(counts), 'exact_policy_PMF_evaluations': 2,
              'new_worlds': 0, 'new_holdout': False, 'new_weights': False, 'gradient_steps': 0,
              'neural_realizability_proven': False, 'external_population_validity': False,
              'full_NDU_auxiliary_compute_in_objective': False, 'deployment_eligible': False,
              'mathematical_scope': protocol['policy_class'] + '; includes randomized/history policies through finite eta maximization',
              'numeric_profile': {'python': sys.version, 'numpy': np.__version__},
              'dp_CPU_seconds': dp_seconds, 'CPU_seconds': time.process_time() - started_cpu,
              'wall_seconds': time.monotonic() - started_wall}
    result_pin = save(args.output / 'RESULT.public.json', report)
    print(json.dumps({'passed': True, 'parent': report['parent']['display'],
                      'optimal': report['optimal_reference']['display'], 'delta': report['improvements_display'],
                      'component_constraints': nondegrade, 'archived_match': archived_check,
                      'CPU_seconds': report['CPU_seconds'], 'result': result_pin}, sort_keys=True))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--graph', type=Path, required=True)
    parser.add_argument('--checkpoint', type=Path, required=True)
    parser.add_argument('--source-root', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--archived-train-pmf', type=Path)
    run(parser.parse_args())
