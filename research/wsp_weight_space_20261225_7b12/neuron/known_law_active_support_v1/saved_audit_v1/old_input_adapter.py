"""Decode pinned existing coefficients and PMFs; never reconstruct an environment."""
from fractions import Fraction as F
import hashlib
import json
from pathlib import Path
import codec_slots
import codec_pmf
from lp_core import need, ALPHA, GAMMA, LAMBDA, COST


def pin(raw):
    return {'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()}


def statistics(distribution, calls):
    need(sum(distribution.values(), F()) == 1, 'PMF_MASS')
    mean = sum((r * p for r, p in distribution.items()), F())
    remaining, total = 1 - ALPHA, F()
    for reward, probability in sorted(distribution.items()):
        take = min(remaining, probability)
        total -= reward * take;remaining -= take
        if not remaining:
            break
    need(remaining == 0, 'TAIL_MASS')
    risk = total / (1 - ALPHA)
    return {'mean': mean, 'risk': risk, 'calls': calls,
            'J': mean - GAMMA * risk - COST * calls}


def load(directory, references):
    directory = Path(directory)
    bodies = {}
    for name, expected in references['files'].items():
        raw = (directory / name).read_bytes()
        need(pin(raw) == {k: expected[k] for k in ('bytes', 'sha256')}, 'INPUT_PIN')
        bodies[name] = raw
    inherited = json.loads(bodies['UPPER_REUSE_INPUTS.json'])['files']
    aliases = {'CLOSURE_LAYOUT.private.json': 'full_closure',
               'AUGMENTED_KEYS.private.json': 'full_keys',
               'OLD_GLOBAL_RESULT.json': 'old_result',
               'OLD_GLOBAL_PROTOCOL.json': 'old_protocol',
               'learned_exact_e6.pmf.bin': 'learned_exact_e6_pmf'}
    for i in range(4):
        aliases['CLOSURE_PART%d.private.bin' % i] = 'closure_part_%d' % i
    for i in range(2):
        aliases['ETA_PART%d.private.bin' % i] = 'eta_part_%d' % i
    for name, identity in aliases.items():
        need(pin(bodies[name]) == inherited[identity]['pin'], 'ORIGINAL_UPPER_IDENTITY')
    reviewed = json.loads(bodies['UPPER_REUSE_RESULT.json'])
    need(reviewed['completed'] is True and reviewed['counts']['complete_eta_scores'] == 276
         and reviewed['upper_is_reused_DAG_execution_not_repriced'] is True, 'UPPER_REUSE_STATUS')
    manifest = json.loads(bodies['BUNDLE_MANIFEST.json'])['files']
    for name in ('safe.policy', 'learned_exact_safe.pmf.bin', 'learned_exact_e6.pmf.bin',
                 'CLOSURE_LAYOUT.private.json'):
        need(pin(bodies[name]) == manifest[name], 'SAME_BUNDLE_IDENTITY')
    protocol = json.loads(bodies['OLD_GLOBAL_PROTOCOL.json'])
    need((F(protocol['alpha']), F(protocol['gamma']), F(protocol['hinge_multiplier']),
          F(protocol['inclusive_call_cost'])) == (ALPHA, GAMMA, LAMBDA, COST), 'COST_RISK_CONTRACT')
    old = json.loads(bodies['OLD_GLOBAL_RESULT.json'])
    need(old['completed'] is True and old['completed_eta_count'] == 276, 'OLD_COMPLETENESS')
    closure = json.loads(bodies['CLOSURE_LAYOUT.private.json'])
    keys = json.loads(bodies['AUGMENTED_KEYS.private.json'])
    scalars = []
    for i, part in enumerate(closure['parts']):
        raw = bodies['CLOSURE_PART%d.private.bin' % i]
        need(pin(raw) == {k: part[k] for k in ('bytes', 'sha256')}, 'CLOSURE_PART_PIN')
        first, rows = codec_slots.slots(raw)
        need(first == len(scalars) and part['width'] == 1 and len(rows) == part['rows'], 'CLOSURE_PART_LAYOUT')
        scalars.extend(row[0] for row in rows)
    need(len(scalars) == 833 and all(0 <= p <= 1 for p in scalars), 'CLOSURE_SCALARS')
    need(len(closure['nodes']) == len(keys) == 396, 'COMPLETE_GRAPH')
    nodes, used = [], []
    for i, node in enumerate(closure['nodes']):
        need([node['state'], node['fee']] == keys[i] and node['reachable'] is True, 'COMPLETE_NODE')
        used.append(node['positive_index'])
        edges = {}
        for action, branches in node['edges'].items():
            edges[int(action)] = tuple((scalars[b['probability_index']], b['child']) for b in branches)
            used.extend(b['probability_index'] for b in branches)
        nodes.append({'tick': node['tick'], 'fee': F(node['fee']),
                      'positive': scalars[node['positive_index']],
                      'legal': tuple(node['legal']), 'edges': edges})
    need(sorted(used) == list(range(833)), 'CLOSURE_USAGE')
    eta_rows = []
    for i, part in enumerate(old['eta_parts']):
        raw = bodies['ETA_PART%d.private.bin' % i]
        need(pin(raw) == {k: part[k] for k in ('bytes', 'sha256')}, 'ETA_PART_PIN')
        first, rows = codec_slots.slots(raw)
        need(first == len(eta_rows) and len(rows) == 138 and part['width'] == 2, 'ETA_PART_LAYOUT')
        eta_rows.extend(rows)
    need(len(eta_rows) == 276 and [x[0] for x in eta_rows]
         == sorted({F(fee) + offset for _, fee in keys for offset in (-1, 0, 1)}), 'ALL_ETA_KNOTS')
    need(all(max(abs(eta.numerator).bit_length(), eta.denominator.bit_length()) <= 128
             for eta, _ in eta_rows), 'ORIGINAL_ETA_BIT_BOUND')
    parent_distribution, parent_calls = codec_pmf.pmf(bodies['learned_exact_e6.pmf.bin'])
    safe_distribution, safe_calls = codec_pmf.pmf(bodies['learned_exact_safe.pmf.bin'])
    parent = statistics(parent_distribution, parent_calls)
    safe = statistics(safe_distribution, safe_calls)
    policy = bodies['safe.policy']
    need(len(policy) == 396 and all(a in n['legal'] for a, n in zip(policy, nodes)), 'SAFE_POLICY')
    need(policy[0] in (4, 5) and nodes[0]['fee'] == 0 and safe_calls == 1, 'SAFE_IMMEDIATE_SUBMIT')
    win = nodes[0]['positive'] if policy[0] == 5 else 1 - nodes[0]['positive']
    expected_safe = {r: p for r, p in ((F(1), win), (F(-1), 1 - win)) if p}
    need(safe_distribution == expected_safe, 'SAFE_SAME_PRIMARY_TERMINAL_LAW')
    need(safe['mean'] >= parent['mean'] and safe['risk'] <= parent['risk']
         and safe['calls'] <= parent['calls'], 'FIXED_LOWER_INFEASIBLE')
    need(parent['calls'] == 7, 'PARENT_CALL_BOUND')
    return {'nodes': nodes, 'eta_rows': tuple(eta_rows), 'parent': parent, 'safe': safe,
            'input_pins': {n: pin(r) for n, r in bodies.items()},
            'same_law_and_cost_binding': True,
            'old_upper_source': 'pinned original all-eta exact DAG run, reused not repriced',
            'new_graph_probability_propagation': 0,
            'safe_immediate_terminal_distribution_identity_checks': 1}
