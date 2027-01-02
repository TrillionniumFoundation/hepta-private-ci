"""One frozen diagnostic: stored weighted DAG versus row-normalized law.

Four already sealed policies, no optimization, no policy selection, no model
forward and no modification of the source graph or checkpoint. Every value is
an exact rational evaluation of the supplied F64 words.
"""
import argparse
from collections import Counter
from fractions import Fraction as F
import gzip
import hashlib
import io
import json
import math
import os
from pathlib import Path
import resource
import signal
import struct
import time
import zipfile

POLICIES = ('ORIGINAL/KEEP', 'ORIGINAL/SEALED_DIRECT',
            'ORIGINAL/SEALED_BP_RAW_DESCRIPTIVE', 'ZERO_CHARGES/KEEP')
LAWS = ('ORIGINAL_STORED_WEIGHTS', 'DIAGNOSTIC_EXACT_ROW_NORMALIZATION')
TERMINAL = (0, 4, 5)


def need(ok, message):
    if not ok:
        raise ValueError(message)


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(',', ':'), allow_nan=False).encode()


def packed(value):
    return {'numerator_hex': format(value.numerator, 'x'), 'denominator_hex': format(value.denominator, 'x')}


def historical(value):
    return F(int(value['numerator']), int(value['denominator']))


def dyadic(value):
    need(type(value) in (int, float) and math.isfinite(value), 'finite original scalar')
    return F.from_float(float(value))


def read(spec):
    need(set(spec) == {'path', 'bytes', 'sha256'}, 'whole input identity')
    raw = Path(spec['path']).read_bytes()
    need(len(raw) == spec['bytes'] and digest(raw) == spec['sha256'], 'whole input bytes: '+spec['path'])
    return raw


def save(path, value, compressed=False):
    raw = canonical(value)+b'\n'
    if compressed:
        raw = gzip.compress(raw, mtime=0)
    with path.open('xb') as stream:
        stream.write(raw)
        stream.flush()
        os.fsync(stream.fileno())
    return {'path': str(path), 'bytes': len(raw), 'sha256': digest(raw)}


class Budget:
    def __init__(self):
        self.wall = time.monotonic()

    def spent(self):
        u = resource.getrusage(resource.RUSAGE_SELF)
        return {'whole_child_CPU_seconds': u.ru_utime+u.ru_stime,
                'child_phase_wall_seconds': time.monotonic()-self.wall,
                'maxrss_KiB': u.ru_maxrss}

    def check(self):
        v = self.spent()
        need(v['whole_child_CPU_seconds'] < 27 and v['child_phase_wall_seconds'] < 42,
             'fixed full-run reserve reached; no retry')
        need(v['maxrss_KiB'] < 1000000, 'bounded resident memory')


def bound_sequence(epsilon, reward, cost):
    values = [F()]
    for h in range(1, 7):
        values.append((1+epsilon)*values[-1]+epsilon*(reward+h*cost))
    return values


def exact_values(g, actions, edges, normalized, work, budget):
    n = len(actions)
    values = [None]*n
    # Every admitted edge increases tick. This is a structural proof of the
    # six-decision horizon, not an unverified interpretation of tick units.
    for count, s in enumerate(reversed(g['order'])):
        if count % 256 == 0:
            budget.check()
        action = actions[s]
        need(g['masks'][s][action], 'stored policy action remains legal')
        if action in TERMINAL:
            value = dyadic(g['terminal'][s][action])
            work['terminal_value_equations'] += 1
        else:
            row = edges[s][action-1]
            need(row and all(values[t] is not None for _, t, _ in row), 'all successors precede exact evaluation')
            mass = sum((prob for prob, _, _ in row), F())
            need(mass > 0, 'nonterminal action has positive mass')
            value = sum((prob*(values[t]-fee) for prob, t, fee in row), F())
            if normalized:
                value /= mass
            work['continuation_value_equations'] += 1
            work['policy_edge_terms'] += len(row)
        values[s] = value
    need(all(v is not None for v in values), 'complete all-state exact vector')
    work['exact_policy_value_evaluations'] += 1
    work['exact_policy_state_equations'] += n
    return values


def process_world(spec, model_records, out, work, budget):
    raw = read(spec)
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        names = z.namelist()
        need(len(names) == len(set(names)), 'no duplicate archive members')
        manifest = json.loads(z.read('MEMBER_SHA256.json'))

        def member(name):
            value = z.read(name)
            pin = manifest[name]
            need(set(pin) == {'bytes', 'sha256'} and len(value) == pin['bytes'] and digest(value) == pin['sha256'],
                 'whole original archive member: '+name)
            work['archive_members_verified'] += 1
            return value

        g = json.loads(member('GRAPH.json'))
        b = json.loads(member('BINDINGS.json'))
        n = len(g['states'])
        need(g['schema'] == 'hepta-own-law-full-task-v1' and b['states'] == n, 'same explicit graph profile')
        need(g['initial'] == 0 and sorted(g['order']) == list(range(n)), 'complete original order and root')
        need(all(len(g[key]) == n for key in ('masks', 'terminal', 'edges')), 'full graph extents')
        need(all(type(s['tick']) is int and 0 <= s['tick'] <= 6 for s in g['states']), 'finite six-tick state domain')
        rank = {s: k for k, s in enumerate(g['order'])}
        edges = []
        epsilon, reward, cost = F(), F(), F()
        row_records = []
        nonunit = 0
        for s in range(n):
            if s % 128 == 0:
                budget.check()
            need(len(g['masks'][s]) == len(g['terminal'][s]) == 6 and len(g['edges'][s]) == 3,
                 'six actions and three continuation rows')
            need(all(type(v) is bool for v in g['masks'][s]), 'explicit boolean legality')
            for action in TERMINAL:
                value = dyadic(g['terminal'][s][action])
                if g['masks'][s][action]:
                    reward = max(reward, abs(value))
            rows = []
            for offset, original_row in enumerate(g['edges'][s]):
                action = offset+1
                need(bool(original_row) == g['masks'][s][action], 'each legal continuation has a row, no hidden illegal row')
                row = []
                for prob, t, fee in original_row:
                    need(type(t) is int and 0 <= t < n and rank[t] > rank[s], 'closed acyclic original successor')
                    need(g['states'][t]['tick'] > g['states'][s]['tick'], 'every edge consumes at least one of six ticks')
                    p, c = dyadic(prob), dyadic(fee)
                    need(p >= 0, 'nonnegative original weight')
                    cost = max(cost, abs(c))
                    row.append((p, t, c))
                    work['graph_edges_admitted'] += 1
                if row:
                    mass = sum((p for p, _, _ in row), F())
                    need(mass > 0, 'row normalization is defined')
                    defect = abs(mass-1)
                    epsilon = max(epsilon, defect)
                    nonunit += mass != 1
                    row_records.append({'state': s, 'action': action, 'mass': packed(mass),
                                        'absolute_mass_defect': packed(defect)})
                    work['exact_row_masses_checked'] += 1
                rows.append(row)
            edges.append(rows)
        bounds = bound_sequence(epsilon, reward, cost)
        bound_file = save(out/(b['label']+'.MASS_BOUND_PRIVATE.json.gz'), {
            'world': b['label'], 'source_archive': spec, 'rows': row_records,
            'epsilon': packed(epsilon), 'terminal_absolute_R': packed(reward), 'edge_absolute_C': packed(cost),
            'Delta_0_through_6': [packed(v) for v in bounds], 'strict_tick_advance_verified': True}, True)
        values, policy_results, vector_files = {}, {}, {}
        for policy in POLICIES:
            stem = policy.replace('/', '_')
            action_raw = member(stem+'_actions.i64le')
            binding = b['arrays'][stem+'_actions.i64le']
            need(binding == {'dtype': '<i8', 'sha256': digest(action_raw), 'shape': [n]} and len(action_raw) == n*8,
                 'original stored policy action vector identity and extent')
            actions = [v[0] for v in struct.iter_unpack('<q', action_raw)]
            need(all(0 <= a < 6 for a in actions), 'six fixed policy actions')
            metadata = b['metadata'][policy]
            need(metadata['model_identity'] == model_records[policy]['model_identity'] and
                 metadata['model_file'] == model_records[policy]['model_file'], 'full model/action capture identity')
            paired = [exact_values(g, actions, edges, law_index == 1, work, budget) for law_index in range(2)]
            need(paired[0][g['initial']] == historical(b['exact_roots'][policy]), 'reproduce historical exact weighted root')
            per_state_errors = [abs(a-c) for a, c in zip(*paired)]
            need(all(e <= bounds[6-g['states'][s]['tick']] for s, e in enumerate(per_state_errors)),
                 'the proved row-mass bound holds at every state')
            file = save(out/(b['label']+'.'+stem+'.VALUES_PRIVATE.json.gz'), {
                'world': b['label'], 'policy': policy, 'model_sha256': model_records[policy]['model_file']['sha256'],
                'action_sha256': digest(action_raw), 'state_order_sha256': g['state_order_sha256'],
                'laws': list(LAWS), 'values': [[packed(v) for v in vector] for vector in paired]}, True)
            vector_files[policy] = file
            values[policy] = paired
            policy_results[policy] = {
                'model_sha256': model_records[policy]['model_file']['sha256'],
                'action_sha256': digest(action_raw), 'historical_exact_weighted_root_matches': True,
                'root_weighted': packed(paired[0][0]), 'root_normalized': packed(paired[1][0]),
                'root_signed_change_from_normalization': packed(paired[1][0]-paired[0][0]),
                'maximum_all_state_absolute_normalization_change': packed(max(per_state_errors)),
                'states_changed_by_normalization': sum(v != 0 for v in per_state_errors),
                'all_state_error_bound_verified': True}
        comparisons = {}
        for policy in POLICIES[1:]:
            deltas = [[a-bv for a, bv in zip(values[policy][k], values[POLICIES[0]][k])] for k in range(2)]
            need(all(abs(deltas[0][s]-deltas[1][s]) <= 2*bounds[6-g['states'][s]['tick']] for s in range(n)),
                 'uniform two-policy improvement bridge')
            comparisons[policy] = {
                'against': POLICIES[0],
                'root_gain_weighted': packed(deltas[0][0]), 'root_gain_normalized': packed(deltas[1][0]),
                'negative_states_weighted': sum(v < 0 for v in deltas[0]),
                'negative_states_normalized': sum(v < 0 for v in deltas[1]),
                'strictly_positive_states_weighted': sum(v > 0 for v in deltas[0]),
                'strictly_positive_states_normalized': sum(v > 0 for v in deltas[1]),
                'minimum_delta_weighted': packed(min(deltas[0])), 'minimum_delta_normalized': packed(min(deltas[1])),
                'weighted_nonnegative_became_normalized_negative': [s for s in range(n) if deltas[0][s] >= 0 and deltas[1][s] < 0],
                'weighted_positive_became_normalized_nonpositive': [s for s in range(n) if deltas[0][s] > 0 and deltas[1][s] <= 0],
                'two_policy_difference_bound_verified': True}
    work['worlds_completed'] += 1
    work['states_admitted'] += n
    return {'world': b['label'], 'states': n, 'archive': spec,
            'epsilon': packed(epsilon), 'terminal_absolute_R': packed(reward), 'edge_absolute_C': packed(cost),
            'Delta_0_through_6': [packed(v) for v in bounds], 'nonunit_exact_rows': nonunit,
            'continuation_rows': len(row_records), 'policy_results': policy_results,
            'comparisons': comparisons, 'mass_bound_file': bound_file, 'vector_files': vector_files}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--protocol', required=True)
    parser.add_argument('--protocol-sha256', required=True)
    args = parser.parse_args()
    protocol_raw = Path(args.protocol).read_bytes()
    need(digest(protocol_raw) == args.protocol_sha256, 'whole frozen protocol')
    p = json.loads(protocol_raw)
    need(p['status'] == 'APPROVED_FIXED_DIAGNOSTIC' and p['budget'] == {'cpu_seconds': 30, 'wall_seconds': 45}, 'fixed authorized scope')
    need(read(p['source']) == Path(__file__).read_bytes(), 'whole program source')
    need(tuple(p['policies']) == POLICIES and tuple(p['laws']) == LAWS, 'fixed four policies and two laws')
    out = Path(p['output'])
    out.mkdir(parents=True, exist_ok=False)
    budget, work = Budget(), Counter()
    work.update({key: 0 for key in ('new_neural_forwards', 'new_gradients', 'new_optimizer_steps',
        'new_checkpoints', 'new_policy_selection', 'new_worlds', 'new_optimal_policy_DP', 'original_graph_mutations')})
    signal.signal(signal.SIGALRM, lambda *_: (_ for _ in ()).throw(TimeoutError('fixed43second wall guard')))
    signal.signal(signal.SIGXCPU, lambda *_: (_ for _ in ()).throw(TimeoutError('fixed28second CPU guard')))
    resource.setrlimit(resource.RLIMIT_CPU, (28, 29))
    signal.setitimer(signal.ITIMER_REAL, 43)
    try:
        claim = save(out/'CLAIM.json', {'source': p['source'], 'protocol_sha256': args.protocol_sha256,
            'policies': list(POLICIES), 'laws': list(LAWS), 'diagnostic_law_does_not_replace_original_objective': True,
            'actual_new_exact_policy_DP_evaluations': 128, 'no_new_model_forward_or_training': True})
        with zipfile.ZipFile(io.BytesIO(read(p['model_archive']))) as z:
            registry = json.loads(z.read('REGISTRY.json'))
            all_records = {r['id']: r for r in registry['arms']}
            need(len(all_records) == len(registry['arms']) and set(POLICIES).issubset(all_records),
                 'unique original registry containing every fixed selected policy')
            records = {policy: all_records[policy] for policy in POLICIES}
            for policy in POLICIES:
                model_raw = z.read(policy.replace('/', '_')+'.MODEL.json')
                pin = records[policy]['model_file']
                need(len(model_raw) == pin['bytes'] and digest(model_raw) == pin['sha256'], 'whole checkpoint capture binding')
        need(len(p['world_archives']) == 16, 'same fixed original sixteen worlds')
        worlds = [process_world(spec, records, out, work, budget) for spec in p['world_archives']]
        need(work['states_admitted'] == 8688 and work['graph_edges_admitted'] == 9449 and
             work['worlds_completed'] == 16 and work['exact_policy_value_evaluations'] == 128 and
             work['exact_policy_state_equations'] == 69504, 'all predeclared actual graph and DP work completed')
        need(len({w['world'] for w in worlds}) == 16, 'distinct fixed original worlds')
        result = {'status': 'COMPLETE_EXACT_WEIGHTED_TO_NORMALIZED_VALUE_BRIDGE', 'source': p['source'],
            'protocol_sha256': args.protocol_sha256, 'claim': claim, 'worlds': worlds, 'work': dict(work),
            'cost_before_result_write': budget.spent(),
            'all_historical_weighted_roots_reproduced': True,
            'all_state_value_error_bounds_verified': True,
            'original_graph_and_checkpoint_bytes_unchanged': all(digest(read(s)) == s['sha256'] for s in p['world_archives']+[p['model_archive']]),
            'seen_development_data_only': True,
            'no_deployment_or_market_law_validation': True,
            'no_training_cost_or_independent_selection_budget_equivalence_claim': True,
            'no_new_policy_or_checkpoint_selected': True,
            'scope': 'Exact arithmetic on existing sealed policies. Row normalization defines a separate diagnostic probability law. No new features, learned weights, actions, optimization, external law or financial contract.'}
        save(out/'RESULT.json', result)
        budget.check()
        print(json.dumps({'status': result['status'], 'work': dict(work)}, sort_keys=True), flush=True)
    except BaseException as error:
        signal.setitimer(signal.ITIMER_REAL, 0)
        save(out/'FAILURE.json', {'type': type(error).__name__, 'message': str(error), 'work': dict(work), 'no_retry': True})
        raise
    finally:
        signal.setitimer(signal.ITIMER_REAL, 0)
        save(out/'COMPLETE_COST.json', {**budget.spent(), 'source': p['source'],
            'protocol_sha256': args.protocol_sha256, 'work': dict(work)})


if __name__ == '__main__':
    main()
