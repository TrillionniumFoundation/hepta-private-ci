"""Extract fixed-policy NDU safe actions from an already qualified finite graph.

Uses the retained independent Fraction/simplex algebra, not a neural model.
Prior native NDU qualification is rechecked before exporting a new safe mask.
"""
from collections import Counter
from fractions import Fraction as Q
import hashlib
import struct
import time

import independent_ndu as ndu


def ensure_time(deadline):
    assert time.monotonic() < deadline


def closure(rows, edges, deadline):
    domain = {(i, 0) for i in range(len(rows))}
    frontier = sorted(domain)
    for i, cost in frontier:
        ensure_time(deadline)
        for action in (1, 2, 3):
            group = edges[i][action]
            assert bool(group) == rows[i]['legal'][action]
            for target, fee, _ in group:
                assert rows[i]['state']['tick'] < rows[target]['state']['tick'] <= 6
                new_cost = cost + fee
                assert 0 <= new_cost <= 6 * ndu.S
                item = target, new_cost
                if item not in domain:
                    domain.add(item)
                    frontier.append(item)
                    assert len(domain) <= 65536
    assert all((i, 0) in domain for i in range(len(rows)))
    return domain


def selected(endpoints, edges, table, i, cost, action):
    if cost >= 2 * ndu.S:
        return (Q(-1), Q(-1))
    if action in ndu.TERMINAL:
        return ndu.terminal_value(endpoints[i], action, cost)
    group = edges[i][action]
    assert group
    return ndu.expectation([e[2] for e in group],
                           [table[e[0], cost + e[1]] for e in group])


def baseline_values(rows, endpoints, edges, domain, deadline):
    table = {}
    for i, cost in sorted(domain, key=lambda x: (rows[x[0]]['state']['tick'], x), reverse=True):
        ensure_time(deadline)
        action = rows[i]['baseline_action']
        assert rows[i]['legal'][action]
        table[i, cost] = selected(endpoints, edges, table, i, cost, action)
    assert len(table) == len(domain)
    return table


def advantage(rows, endpoints, edges, baseline, i, cost, action):
    assert rows[i]['legal'][action]
    old = rows[i]['baseline_action']
    assert rows[i]['legal'][old]
    if action == old or cost >= 2 * ndu.S:
        return ndu.ZERO
    if old in ndu.TERMINAL and action in ndu.TERMINAL:
        return ndu.terminal_delta(endpoints[i], old, action, cost)
    return ndu.sub(selected(endpoints, edges, baseline, i, cost, action), baseline[i, cost])


def summarize(rows, endpoints, edges, domain, baseline, deadline):
    by_state = [[] for _ in rows]
    for i, cost in sorted(domain):
        by_state[i].append(cost)
    digest = hashlib.sha256(b'hepta.joint-safe.ndu-action-advantage-table.v1\0')
    records = []
    root = None
    counter = Counter()
    for i, costs in enumerate(by_state):
        ensure_time(deadline)
        assert costs == sorted(set(costs)) and costs[0] == 0
        actions = {}
        for action, legal in enumerate(rows[i]['legal']):
            if not legal:
                continue
            minimum_lower = minimum_upper = None
            lower_cost = upper_cost = first_negative = first_uncertain = None
            c0 = None
            for cost in costs:
                ensure_time(deadline)
                value = advantage(rows, endpoints, edges, baseline, i, cost, action)
                assert value[0] <= value[1]
                digest.update(struct.pack('<QQQ', i, cost, action))
                for bound in value:
                    ndu.hash_value(digest, bound)
                counter['action_contexts'] += 1
                if cost == 0:
                    c0 = value
                if minimum_lower is None or value[0] < minimum_lower:
                    minimum_lower, lower_cost = value[0], cost
                if minimum_upper is None or value[1] < minimum_upper:
                    minimum_upper, upper_cost = value[1], cost
                if value[1] < 0 and first_negative is None:
                    first_negative = {'cost': cost, 'band': list(map(str, value))}
                if value[0] < 0 <= value[1] and first_uncertain is None:
                    first_uncertain = {'cost': cost, 'band': list(map(str, value))}
            assert c0 is not None and minimum_lower <= minimum_upper
            safe = minimum_lower >= 0
            status = 'CERTIFIED_ALL_COSTS_NONNEGATIVE' if safe else (
                'CERTIFIED_NEGATIVE_COST_EXISTS' if first_negative is not None else 'UNCERTAIN_COST_EXISTS')
            counter[status] += 1
            actions[str(action)] = {
                'minimum_lower': str(minimum_lower), 'minimum_upper': str(minimum_upper),
                'lower_minimizing_cost': lower_cost, 'upper_minimizing_cost': upper_cost,
                'first_certified_negative': first_negative, 'first_uncertain': first_uncertain,
                'at_zero': list(map(str, c0)), 'all_closed_costs_safe': safe, 'status': status,
            }
        assert actions[str(rows[i]['baseline_action'])]['minimum_lower'] == '0'
        assert actions[str(rows[i]['baseline_action'])]['minimum_upper'] == '0'
        records.append({'costs': costs, 'actions': actions})
        if i == 0:
            root = {a: v['at_zero'] for a, v in actions.items()}
    return records, root, digest.hexdigest(), dict(counter)


def extract(audit, native_quality, feature_world, deadline):
    """Validate retained old qualification, then compute a new original-policy mask."""
    prior, _ = ndu.evaluate(audit, native_quality, deadline)
    rows = audit['rows']
    assert len(rows) == len(feature_world['rows']) == native_quality['native_states']
    assert audit['public_sha256'] == feature_world['public_sha256'] == native_quality['public_sha256']
    assert audit['environment_graph_sha256'] == feature_world['environment_graph_sha256'] == native_quality['environment_graph_sha256']
    protected = ('native_state_index', 'state_key_hex', 'state_sha256', 'state', 'legal',
                 'baseline_action', 'baseline_scores_f64_le_hex', 'branches',
                 'reference_endpoint_f64_le_hex')
    endpoints, edges = [], []
    for row, feature in zip(rows, feature_world['rows'], strict=True):
        ensure_time(deadline)
        assert all(row[k] == feature[k] for k in protected)
        assert feature['baseline_action'] == feature['candidate_action']
        assert feature['baseline_scores_f64_le_hex'] == feature['candidate_scores_f64_le_hex']
        endpoints.append(ndu.probability(row['reference_endpoint_f64_le_hex']))
        groups = {}
        for action in (1, 2, 3):
            converted = []
            for e in (e for e in row['branches'] if e['action'] == action):
                fee, = ndu.words(e['fee_f64_le_hex'], 1)
                converted.append((e['next_native_state_index'], ndu.round_fee(fee),
                                  ndu.probability(e['normalized_probability_f64_le_hex'])))
            if converted:
                ndu.vertices(tuple(e[2] for e in converted))
            groups[action] = converted
        edges.append(groups)
    domain = closure(rows, edges, deadline)
    assert len(domain) == native_quality['augmented_states']
    baseline = baseline_values(rows, endpoints, edges, domain, deadline)
    assert baseline[0, 0] == ndu.exact_band(native_quality['root_baseline_value'])
    records, root, digest, counter = summarize(rows, endpoints, edges, domain, baseline, deadline)
    return {'records': records, 'root_advantages_at_zero': root,
            'native_states': len(rows), 'augmented_states': len(domain),
            'original_ndu_root_value': list(map(str, baseline[0, 0])),
            'advantage_table_sha256': digest, 'counts': counter,
            'prior_exact_native_readback': prior, 'new_model_calls': 0}
