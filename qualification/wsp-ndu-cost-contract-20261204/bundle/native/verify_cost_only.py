"""Independent exact rational audit of retained native cost-only gate outputs.

Uses simplex-box vertex enumeration, not the Rust interval product-sum kernel.
This audits content and arithmetic, not the authenticity of arbitrary binaries.
"""
import argparse
from collections import deque
from fractions import Fraction as F
from functools import lru_cache
import hashlib
import itertools
import json
import math
from pathlib import Path
import struct
import sys
import time

S = 1 << 32
ZERO = (F(0), F(0))


def require(condition, message):
    if not condition:
        raise ValueError(message)


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def words(raw):
    b = bytes.fromhex(raw)
    require(len(b) % 8 == 0, 'F64 word length')
    v = struct.unpack('<' + 'd' * (len(b) // 8), b)
    require(all(math.isfinite(x) for x in v), 'finite F64 words')
    return tuple(F(x) for x in v)


def q32(word):
    value, = words(word)
    require(0 <= value <= 1, 'fee interval')
    quotient, remainder = divmod(value.numerator * S, value.denominator)
    return quotient + int(2 * remainder > value.denominator or
                          (2 * remainder == value.denominator and quotient % 2))


def sub(a, b):
    return a[0] - b[1], a[1] - b[0]


def intersection(a, b):
    v = max(a[0], b[0]), min(a[1], b[1])
    require(v[0] <= v[1], 'empty exact interval intersection')
    return v


def affine(p, intercept, slope):
    values = [intercept + slope * v for v in p]
    return min(values), max(values)


def expectation(probabilities, values):
    n = len(probabilities)
    require(1 <= n <= 3, 'native branch count')
    vertices = set()
    for pivot in range(n):
        others = [j for j in range(n) if j != pivot]
        for ends in itertools.product((0, 1), repeat=n - 1):
            p = [F(0)] * n
            for j, end in zip(others, ends):
                p[j] = probabilities[j][end]
            p[pivot] = 1 - sum(p)
            if probabilities[pivot][0] <= p[pivot] <= probabilities[pivot][1]:
                vertices.add(tuple(p))
    require(bool(vertices), 'empty probability simplex-box')
    return (min(sum(p * v[0] for p, v in zip(vertex, values)) for vertex in vertices),
            max(sum(p * v[1] for p, v in zip(vertex, values)) for vertex in vertices))


def coefficients(action, cost):
    require(action in (0, 4, 5), 'terminal action')
    if action == 0:
        return F(max(-S, -cost), S), F(0)
    low, high = F(-1), F(max(-S, S - cost), S)
    return (low, high - low) if action == 5 else (high, low - high)


def enclosed(exact, native, where):
    lo, hi = F(native['lo']), F(native['hi'])
    require(lo <= exact[0] <= exact[1] <= hi, 'native enclosure: ' + where)


def counts(values):
    rows = list(values)
    return {'total': len(rows), 'strict_negative': sum(x[1] < 0 for x in rows),
            'strict_positive': sum(x[0] > 0 for x in rows),
            'exact_zero': sum(x == ZERO for x in rows),
            'all_nonnegative': all(x[0] >= 0 for x in rows)}


def audit_world(world):
    rows = world['rows']
    n = len(rows)
    actions = {'baseline': [], 'candidate': []}
    edges, posterior, by_cost = [], [], []
    h = hashlib.sha256(b'hepta.fit53.reference-law-full-state-graph.v1\0')
    for i, row in enumerate(rows):
        require(row['native_state_index'] == i, 'native state order')
        key = bytes.fromhex(row['state_key_hex'])
        require(sha(key) == row['state_sha256'] and json.loads(key) == row['state'], 'state identity')
        require(len(row['legal']) == 6 and row['state']['tick'] <= 6, 'state domain')
        for label in actions:
            scores = words(row[label + '_scores_f64_le_hex'])
            require(len(scores) == 6, 'score dimension')
            action = max((a for a in range(6) if row['legal'][a]), key=lambda a: (scores[a], -a))
            require(action == row[label + '_action'], 'native argmax')
            actions[label].append(action)
        p = words(row['endpoint_f64_le_hex'])
        require(len(p) == 2 and 0 <= p[0] <= p[1] <= 1, 'posterior band')
        posterior.append(p)
        groups = {1: [], 2: [], 3: []}
        for edge in row['branches']:
            action, j = edge['action'], edge['next_native_state_index']
            require(action in groups and row['legal'][action] and 0 <= j < n, 'legal branch')
            require(rows[j]['state']['tick'] > row['state']['tick'], 'strict tick advance')
            fee = q32(edge['fee_f64_le_hex'])
            require(fee == edge['fee_q32'], 'exact Q32 conversion')
            probability = words(edge['probability_f64_le_hex'])
            require(len(probability) == 2 and 0 <= probability[0] <= probability[1] <= 1, 'branch probability')
            groups[action].append((j, fee, probability, edge))
        for a in groups:
            require(bool(groups[a]) == row['legal'][a], 'complete legal continuation groups')
            if groups[a]:
                require(expectation([x[2] for x in groups[a]], [ZERO] * len(groups[a])) == ZERO,
                        'normalized branch law')
        edges.append(groups)
        stored = {r['cost_q32']: r for r in row['contexts']}
        require(len(stored) == len(row['contexts']), 'no duplicate context rows')
        by_cost.append(stored)
        h.update(struct.pack('<QQ', i, len(key)));h.update(key)
        h.update(bytes.fromhex(row['endpoint_f64_le_hex']))
        for a in (1, 2, 3):
            h.update(struct.pack('<QQ', a, len(groups[a])))
            for j, _, _, raw in groups[a]:
                h.update(struct.pack('<Q', j));h.update(bytes.fromhex(raw['probability_f64_le_hex']))
                h.update(bytes.fromhex(raw['fee_f64_le_hex']))
    require(h.hexdigest() == world['environment_graph_sha256'], 'graph digest')
    domain = {(i, 0) for i in range(n)}
    queue = deque(domain)
    while queue:
        i, cost = queue.popleft()
        for group in edges[i].values():
            for j, fee, _, _ in group:
                entry = (j, cost + fee)
                require(entry[1] <= 6 * S, 'path cost domain')
                if entry not in domain:
                    domain.add(entry);queue.append(entry)
                    require(len(domain) <= 65536, 'context budget')
    require(domain == {(i, cost) for i, row in enumerate(by_cost) for cost in row}, 'complete closure equality')

    @lru_cache(None)
    def value(label, i, cost):
        if cost >= 2 * S:
            return F(-1), F(-1)
        action = actions[label][i]
        if action in (0, 4, 5):
            return affine(posterior[i], *coefficients(action, cost))
        group = edges[i][action]
        return expectation([x[2] for x in group], [value(label, j, cost + fee) for j, fee, _, _ in group])

    @lru_cache(None)
    def delta(i, cost):
        direct = sub(value('candidate', i, cost), value('baseline', i, cost))
        old, new = actions['baseline'][i], actions['candidate'][i]
        if cost >= 2 * S:
            coupled = ZERO
        elif old in (0, 4, 5) and new in (0, 4, 5):
            bo, so = coefficients(old, cost);bn, sn = coefficients(new, cost)
            coupled = affine(posterior[i], bn - bo, sn - so)
        elif old == new:
            group = edges[i][old]
            coupled = expectation([x[2] for x in group], [delta(j, cost + fee) for j, fee, _, _ in group])
        else:
            coupled = direct
        return intersection(direct, coupled)

    for i, cost in sorted(domain):
        row = by_cost[i][cost]
        for label in actions:
            enclosed(value(label, i, cost), row[label], f'{label}/{i}/{cost}')
        enclosed(delta(i, cost), row['delta'], f'delta/{i}/{cost}')
    state_counts = counts(delta(i, 0) for i in range(n))
    context_counts = counts(delta(i, cost) for i, cost in domain)
    require(n == world['native_states'] and len(domain) == world['augmented_contexts'], 'domain counts')
    require(world['complete_legal_cost_closure'], 'closure claim')
    native_nonnegative = all(r['delta']['lo'] >= 0 for row in by_cost for r in row.values())
    require(native_nonnegative == world['accepted'], 'world gate aggregation')
    require(not world['accepted'] or context_counts['all_nonnegative'], 'no false positive acceptance')
    enclosed(delta(0, 0), world['root_gain'], 'world root')
    return {'native_states': n, 'contexts': len(domain), 'state_counts': state_counts,
            'context_counts': context_counts, 'root_exact': [str(x) for x in delta(0, 0)],
            'root_display': [float(x) for x in delta(0, 0)], 'graph_sha256': h.hexdigest(),
            'argmax_checks': 2 * n, 'interval_enclosure_checks': 3 * len(domain),
            'fee_conversion_checks': sum(len(x) for groups in edges for x in groups.values())}


def main():
    p = argparse.ArgumentParser();p.add_argument('--evidence', type=Path, required=True)
    p.add_argument('--report', type=Path, required=True);a = p.parse_args()
    require(not a.report.exists(), 'new report path required')
    start = time.perf_counter()
    execution = json.loads((a.evidence/'EXECUTION.json').read_bytes())
    require(execution['status'] == 'PASS' and len(execution['cases']) == 10, 'complete fixed execution matrix')
    records = []
    for case in execution['cases']:
        raw = (a.evidence/case['response_path']).read_bytes()
        require(sha(raw) == case['response_sha256'], 'response identity')
        response = json.loads(raw);q = response['quality']
        require(response['candidate_sha256'] == case['candidate_sha256'] and
                response['original_sha256'] == case['baseline_sha256'], 'model identities')
        require(not response['effect_authorized'] and not response['production_eligible'], 'read-only execution')
        worlds = [audit_world(w) for w in q['worlds']]
        root = tuple(sum(F(w['root_exact'][i]) for w in worlds) / len(worlds) for i in (0, 1))
        enclosed(root, q['uniform_cohort_mean_gross_gain'], 'cohort gross')
        require(q['complete_requested_cohort_evaluated'] and q['worlds_checked'] == 2, 'complete cohort')
        native_all = all(w['accepted'] for w in q['worlds'])
        require(q['all_context_noninferiority'] == native_all, 'cohort retention gate')
        require(q['accepted'] == (native_all and q['uniform_cohort_mean_net_gain']['lo'] > q['minimum_net_gain']),
                'strict root gain gate')
        records.append({'name':case['name'],'law':q['environment_law'],'accepted':q['accepted'],
                        'worlds':worlds,'native_wall_seconds':response['wall_seconds']})
    lookup = {r['name']: r for r in records}
    expected = {'b49_joint_stored_normalized': 10, 'b49_joint_fixed_reference': 34,
                'b49_v1_stored_normalized': 0, 'b49_v1_fixed_reference': 24,
                'b49_gradient_stored_normalized': 0, 'b49_gradient_fixed_reference': 24}
    for name, negatives in expected.items():
        require(sum(w['context_counts']['strict_negative'] for w in lookup[name]['worlds']) == negatives,
                'known negative control: ' + name)
    for name in ('b49_identity_stored_normalized','b49_identity_fixed_reference','trained_identity_fixed_reference'):
        require(not lookup[name]['accepted'] and all(w['context_counts']['exact_zero'] == w['contexts']
                for w in lookup[name]['worlds']), 'identity cancellation and strict gain: ' + name)
    result={'schema':'hepta.cost-only-native-independent-fraction-audit.v1','status':'PASS','cases':records,
            'independent_algorithm':'exact Fraction simplex-box vertices plus complete BFS context closure',
            'execution_attestation_claimed':False,'new_native_calls':0,'new_optimizer_calls':0,
            'execution_sha256':sha((a.evidence/'EXECUTION.json').read_bytes()),
            'wall_seconds':time.perf_counter()-start}
    with a.report.open('x') as f:json.dump(result,f,sort_keys=True,indent=2);f.write('\n')
    print(json.dumps({'status':result['status'],'cases':len(records),'wall_seconds':result['wall_seconds'],
                      'enclosure_checks':sum(w['interval_enclosure_checks'] for r in records for w in r['worlds'])}))


if __name__ == '__main__':
    if sys.flags.optimize:raise SystemExit('normal Python execution required')
    main()
