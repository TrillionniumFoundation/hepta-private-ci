"""Independently reconstruct retained TRAIN64 algebra; no producer imports or fitting."""
import ast
from collections import Counter, defaultdict
from datetime import datetime, timezone
from fractions import Fraction as Q
import gzip
import hashlib
import json
import math
import os
from pathlib import Path
import resource
import signal
import struct
import time
import traceback

HERE = Path(__file__).resolve().parent
FEATURE = Path('/home/qian-qi/.local/state/wsp-train64-features-20261204-v3')
PRIMARY = Path('/home/qian-qi/.local/state/wsp-train64-affine-analysis-20261204-v1')
NATIVE = Path('/home/qian-qi/.local/state/wsp-train64-native-domain-20261204-v1')
DELTA = Q(1, 2**20)
ERROR = Q(1, 2**18)
COUNTS = Counter()
PINS = {}


def demand(condition, label):
    if not condition:
        raise AssertionError(label)
    COUNTS[label] += 1


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def read(path):
    path = str(path)
    demand(path in PINS, 'declared_input')
    raw = Path(path).read_bytes()
    pin = PINS[path]
    demand(len(raw) == pin['bytes'] and sha(raw) == pin['sha256'], 'input_bytes')
    return raw


def document(path):
    return json.loads(read(path))


def binary(encoded, n):
    raw = bytes.fromhex(encoded)
    demand(len(raw) == n * 8, 'word_width')
    values = struct.unpack('<' + 'd' * n, raw)
    demand(all(math.isfinite(x) for x in values), 'finite_words')
    return tuple(Q.from_float(x) for x in values)


def probability_extreme(prob, value, high):
    # Independent dual breakpoint enumeration of a continuous knapsack.
    # For residual mass r and capacities c, min v.q = max_lambda
    # [lambda*r - sum c_i*max(0,lambda-v_i)], attained at a v_i.
    demand(len(prob) == len(value) and 1 <= len(prob) <= 16, 'finite_outcome_scope')
    demand(all(0 <= low <= upper <= 1 for low, upper in prob), 'probability_bounds')
    residual = 1 - sum(low for low, upper in prob)
    capacity = [upper-low for low, upper in prob]
    demand(0 <= residual <= sum(capacity), 'simplex_nonempty')
    values = [-x for x in value] if high else value
    base = sum(low*x for (low, upper), x in zip(prob, values))
    dual = max(t*residual-sum(c*max(Q(0),t-v) for c,v in zip(capacity,values)) for t in set(values))
    result = base+dual
    return -result if high else result


def propagate(edges, values, fee=True):
    probabilities = [edge[1] for edge in edges]
    low = [values[j][0] - (f if fee else 0) for j, p, f in edges]
    upper = [values[j][1] - (f if fee else 0) for j, p, f in edges]
    return probability_extreme(probabilities, low, False), probability_extreme(probabilities, upper, True)


def action_values(node, values):
    p, u = node['endpoint']
    result = {0: (Q(0), Q(0)), 4: (1 - 2*u, 1 - 2*p), 5: (2*p - 1, 2*u - 1)}
    result.update({a: propagate(edges, values) for a, edges in node['edges'].items()})
    return {a: result[a] for a in range(6) if node['legal'][a]}


def pair(doc):
    return Q(doc['lo']), Q(doc['hi'])


def same_band(value, stored, label):
    demand(value == pair(stored), label)


def optimal(values):
    chosen = max(values, key=lambda a: (values[a][0], -a))
    bounds = max(x[0] for x in values.values()), max(x[1] for x in values.values())
    overlaps = sorted(a for a in values if a != chosen and values[a][1] >= values[chosen][0])
    return chosen, bounds, overlaps


def graph(native):
    parsed = []
    for index, row in enumerate(native):
        demand(row['native_state_index'] == index, 'native_row_index')
        demand(row['feature_scores_bit_identical_to_native_node'], 'native_feature_assertion')
        scores = binary(row['baseline_scores_f64_le_hex'], 6)
        demand(row['baseline_scores_f64_le_hex'] == row['candidate_scores_f64_le_hex'], 'no_op_native_scores')
        out = binary(row['feature_out_f64_le_hex'], 4)
        demand(scores[1:4] == out[:3], 'unscaled_native_Q_outputs')
        hidden = binary(row['feature_hidden_f64_le_hex'], 48)
        demand(all(abs(x) <= 1 for x in hidden), 'actual_hidden_unit_bound')
        public = binary(row['feature_public_f64_le_hex'], 43)
        demand(public[3] == Q.from_float(row['state']['charges']), 'charges_feature_binding')
        binary(row['feature_mass_f64_le_hex'], 33)
        binary(row['feature_bank_f64_le_hex'], 9)
        legal = row['legal']
        demand(len(legal) == 6 and all(isinstance(x, bool) for x in legal), 'legal_mask')
        winner = max((a for a in range(6) if legal[a]), key=lambda a: (scores[a], -a))
        demand(winner == row['baseline_action'] == row['candidate_action'], 'native_legal_argmax')
        terminal = max((a for a in (0, 4, 5) if legal[a]), key=lambda a: (scores[a], -a))
        endpoint = binary(row['reference_endpoint_f64_le_hex'], 2)
        demand(0 <= endpoint[0] <= endpoint[1] <= 1, 'endpoint_bounds')
        edges = defaultdict(list)
        for edge in row['branches']:
            child = edge['next_native_state_index']; action = edge['action']
            demand(0 <= child < len(native) and action in (1, 2, 3) and legal[action], 'legal_edge')
            demand(native[child]['state']['tick'] > row['state']['tick'], 'strict_DAG_tick')
            fee, = binary(edge['fee_f64_le_hex'], 1)
            demand(fee >= 0, 'nonnegative_fee')
            demand(fee == Q.from_float(native[child]['state']['charges'] - row['state']['charges']), 'represented_fee_subtraction')
            prob = binary(edge['normalized_probability_f64_le_hex'], 2)
            edges[action].append((child, prob, fee))
        demand(set(edges) == {a for a in (1, 2, 3) if legal[a]}, 'all_legal_continuations')
        parsed.append({'state': row['state'], 'scores': scores, 'legal': legal, 'terminal': terminal,
                       'baseline': winner, 'endpoint': endpoint, 'edges': dict(edges), 'hidden': hidden})
    return parsed


def reconstruct_dp(nodes, target):
    n = len(nodes)
    free = [None]*n; restricted = [None]*n; chosen_values = [None]*n
    baseline = [None]*n; differences = [None]*n; actions = [None]*n
    ambiguous = set(); free_ambiguous = {}
    expected_ambiguous = {x['native_state_index']: sorted(x['overlapping_competitors']) for x in target['restricted_ambiguities']}
    expected_free = {x['native_state_index']: sorted(x['overlapping_competitors']) for x in target['free_ambiguities']}
    for i in sorted(range(n), key=lambda j: (nodes[j]['state']['tick'], j), reverse=True):
        node = nodes[i]
        a_free, free[i], overlaps_free = optimal(action_values(node, free))
        q = {a: v for a, v in action_values(node, restricted).items() if a in (1, 2, 3) or a == node['terminal']}
        selected, restricted[i], overlaps = optimal(q); actions[i] = selected
        if overlaps: ambiguous.add(i)
        demand(overlaps == expected_ambiguous.get(i, []), 'restricted_unique_classification')
        demand(overlaps_free == expected_free.get(i, []), 'unrestricted_unique_classification')
        baseline[i] = action_values(node, baseline)[node['baseline']]
        chosen_values[i] = action_values(node, chosen_values)[selected]
        d = chosen_values[i][0]-baseline[i][1], chosen_values[i][1]-baseline[i][0]
        if selected == node['baseline']:
            coupled = (Q(0), Q(0)) if selected in (0, 4, 5) else propagate(node['edges'][selected], differences, False)
            d = max(d[0], coupled[0]), min(d[1], coupled[1])
        demand(d[0] <= d[1], 'coupled_delta_intersection')
        differences[i] = d
        stored = target['states'][i]
        demand(stored['native_state_index'] == i and stored['selected_action'] == selected and stored['free_selected_action'] == a_free, 'selected_action_rebuild')
        demand(stored['terminal_winner'] == node['terminal'], 'terminal_winner_rebuild')
        for value, key in ((free[i], 'free_optimal_value_bounds'), (restricted[i], 'restricted_optimal_value_bounds'),
                           (chosen_values[i], 'selected_policy_value'), (d, 'selected_policy_delta')):
            same_band(value, stored[key], 'all_state_' + key)
    return free, restricted, baseline, chosen_values, differences, actions, ambiguous


def quotient(nodes, native, values, target):
    groups = {}; membership = []
    for i, node in enumerate(nodes):
        state = {key: value for key, value in node['state'].items() if key != 'charges'}
        key = json.dumps(state, sort_keys=True, separators=(',', ':'))
        groups.setdefault(key, []).append(i); membership.append(key)
    upper = {}; actual_details = {}
    for key, members in sorted(groups.items(), key=lambda item: nodes[item[1][0]]['state']['tick'], reverse=True):
        first = nodes[members[0]]; maximum = Q(0); fee_spreads = []
        for i in members:
            demand(nodes[i]['legal'] == first['legal'] and nodes[i]['endpoint'] == first['endpoint'], 'charge_same_terminal_environment')
            demand(set(nodes[i]['edges']) == set(first['edges']), 'charge_same_action_set')
        for action in first['edges']:
            variants = [sorted(((membership[j], p, fee) for j, p, fee in nodes[i]['edges'][action]), key=lambda edge: (edge[0], edge[1])) for i in members]
            shape = [(child, p) for child, p, fee in variants[0]]
            demand(all([(child, p) for child, p, fee in row] == shape for row in variants), 'charge_same_conditional_graph')
            spread = [max(row[j][2] for row in variants) - min(row[j][2] for row in variants) for j in range(len(shape))]
            candidate = probability_extreme([p for child, p in shape], [s+upper[child] for s, (child, p) in zip(spread, shape)], True)
            maximum = max(maximum, candidate); fee_spreads.extend(spread)
        upper[key] = maximum
        demand(max(values[i][0] for i in members) - min(values[i][1] for i in members) <= maximum, 'charge_value_enclosure_consistency')
        if len(members) > 1:
            actual_details[tuple(members)] = {'members': members,
                'baseline_actions': sorted({nodes[i]['baseline'] for i in members}),
                'terminal_winners': sorted({nodes[i]['terminal'] for i in members}),
                'distinct_hidden_vectors': len({native[i]['feature_hidden_f64_le_hex'] for i in members}),
                'future_fee_spread_bound': str(maximum), 'maximum_edge_fee_spread': str(max(fee_spreads, default=Q(0)))}
    expected = {tuple(item['members']): item for item in target['charge_groups']}
    demand(actual_details == expected, 'all_charge_groups_exact')
    return {'groups': len(groups), 'charge_variant_groups': len(actual_details),
            'action_inconsistent_groups': sum(len(v['baseline_actions']) > 1 for v in actual_details.values()),
            'terminal_inconsistent_groups': sum(len(v['terminal_winners']) > 1 for v in actual_details.values()),
            'maximum_fee_rounding_variation': str(max(upper.values()))}


def coefficients(description, retained):
    sid, wanted, opponent = description
    h, threshold = retained[sid]
    a = [Q(0)]*147
    if wanted in (1, 2, 3):
        a[(wanted-1)*49:wanted*49] = [-v for v in h]
        if opponent in (1, 2, 3):
            a[(opponent-1)*49:opponent*49] = h
            bound = -DELTA
        else:
            bound = -threshold-DELTA
    else:
        demand(opponent in (1, 2, 3), 'terminal_constraint_opponent')
        a[(opponent-1)*49:opponent*49] = h
        bound = threshold-DELTA
    return a, bound


def witness_check(witness, descriptions, retained, theta, ambiguous, native_certificates, mask=False):
    stationary = [Q(0)]*147; objective = Q(0); absolute_objective = Q(0); total = Q(0); allowance = Q(0)
    support = []; ambiguous_count = 0
    for item in witness['support']:
        index = item['row']; demand(index < len(descriptions), 'action_only_support')
        description = descriptions[index]
        demand(description == item['description'], 'support_description')
        y = Q.from_float(item['multiplier_f64'])
        demand(y > 0 and str(y) == item['multiplier_exact'], 'exact_nonnegative_multiplier')
        sid, target, opponent = description
        if mask and sid in ambiguous: continue
        a, absolute_bound = coefficients(description, retained)
        shift = sum(c*t for c, t in zip(a, theta))
        objective -= y*(absolute_bound-shift); absolute_objective -= y*absolute_bound
        for j, c in enumerate(a): stationary[j] += y*c
        total += y
        n = int(target in (1, 2, 3)) + int(opponent in (1, 2, 3))
        allowance += y*(DELTA+n*ERROR)
        ambiguous_count += sid in ambiguous
        support.append({'row': index, 'description': description, 'y': str(y),
                        'ambiguous': sid in ambiguous, 'native_score_error_terms': n})
    residual = sum(abs(s) for s in stationary)
    correction = -16*residual; k = objective+correction
    absolute_k = absolute_objective-1000000*residual
    absolute_shift = sum(s*t for s, t in zip(stationary, theta))
    if not mask:
        for actual, name in ((objective, 'objective'), (correction, 'box_residual_correction'), (k, 'K'), (total, 'action_multiplier_sum'), (k/total, 'minimum_slack_lower')):
            demand(actual == Q(witness[name]), 'exact_primary_' + name)
        demand(stationary+[Q(0)]*147 == list(map(Q, witness['stationarity'])), 'exact_full_stationarity')
    cert = native_certificates
    for actual, name in ((objective, 'objective'), (residual, 'stationarity_l1'), (total, 'action_multiplier_sum'),
                         (absolute_shift, 'absolute_coordinate_shift'), (absolute_k, 'K_absolute_domain'),
                         (allowance, 'weighted_native_roundoff_and_margin_allowance'), (absolute_k-allowance, 'strict_contradiction')):
        demand(actual == Q(cert[name]), 'exact_native_' + name)
    demand(list(map(Q, cert['stationarity'])) == stationary and cert['action_support'] == support, 'native_support_and_residual')
    demand(cert['certified_native_q_target_impossible'] == (total > 0 and absolute_k > allowance), 'native_contradiction_flag')
    demand(cert['all_supported_states_unique'] == (ambiguous_count == 0), 'supported_uniqueness')
    return {'support': len(support), 'ambiguous_support': ambiguous_count, 'K': str(k),
            'minimum_slack_lower': str(k/total), 'absolute_native_contradiction': str(absolute_k-allowance),
            'absolute_native_contradiction_display': float(absolute_k-allowance),
            'certified_native_target_impossible': absolute_k > allowance,
            'stationarity_l1': str(residual)}


def main():
    started = time.monotonic(); os.umask(0o077)
    os.sched_setaffinity(0, {min(os.sched_getaffinity(0))})
    resource.setrlimit(resource.RLIMIT_AS, (1024**3,)*2)
    resource.setrlimit(resource.RLIMIT_CPU, (90, 92)); resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    def timeout(signum, frame): raise TimeoutError('fixed independent-audit budget')
    signal.signal(signal.SIGALRM, timeout); signal.signal(signal.SIGXCPU, timeout); signal.setitimer(signal.ITIMER_REAL, 120)
    plan_raw = (HERE/'PLAN.json').read_bytes(); plan = json.loads(plan_raw)
    demand(sha(Path(__file__).read_bytes()) == plan['checker_sha256'], 'frozen_checker')
    PINS.update({p['path']: p for p in plan['inputs']})
    report = {'schema': 'hepta.train64.independent-exact-review.v1', 'status': 'RUNNING',
              'started_utc': datetime.now(timezone.utc).isoformat(), 'plan_sha256': sha(plan_raw),
              'producer_imported': False, 'scipy_or_numpy_imported': False, 'new_model_calls': 0,
              'new_optimizer_calls': 0, 'new_entropy_requests': 0, 'worlds': []}
    try:
        for path in PINS: read(path)
        demand(probability_extreme([(Q(1,4),Q(3,4))]*2, [Q(-2),Q(4)], False) == -Q(1,2), 'control_binary_min')
        demand(probability_extreme([(Q(1,4),Q(3,4))]*2, [Q(-2),Q(4)], True) == Q(5,2), 'control_binary_max')
        demand(probability_extreme([(Q(0),Q(1,2))]*4,[Q(-3),Q(-1),Q(2),Q(4)],False)==-2,'control_four_outcome_min')
        demand(probability_extreme([(Q(0),Q(1,2))]*4,[Q(-3),Q(-1),Q(2),Q(4)],True)==3,'control_four_outcome_max')
        model = document(FEATURE/'artifacts/TRAINED_MODEL.json')
        theta = [Q.from_float(x) for i in range(3) for x in model['network']['w2'][i]+[model['network']['b2'][i]]]
        primary = document(PRIMARY/'output/RESULT.json'); native_result = document(NATIVE/'output/RESULT.json')
        old_witness = document(PRIMARY/'output/EXACT_WITNESS.json')
        unique_witness = document(NATIVE/'output/UNIQUE_EXACT_WITNESS.json')
        support_ids = {item['description'][0] for w in (old_witness, unique_witness) for item in w['support']}
        descriptors = document(PRIMARY/'output/CONSTRAINT_DESCRIPTIONS.json')
        cache = read(PRIMARY/'output/HIDDEN.npy')
        demand(cache[:6] == b'\x93NUMPY', 'npy_magic')
        size_bytes = 2 if cache[6] == 1 else 4
        header_len = int.from_bytes(cache[8:8+size_bytes], 'little')
        data_start = 8+size_bytes+header_len
        header = ast.literal_eval(cache[8+size_bytes:data_start].decode())
        demand(header['shape'] == (29215,49) and header['fortran_order'] is False and header['descr'] == '<f8', 'npy_metadata')
        demand(len(cache)-data_start == 29215*49*8, 'npy_exact_length')
        extraction = document(FEATURE/'extraction/RESULT.json')
        targets = iter(gzip.decompress(read(PRIMARY/'output/TARGETS.jsonl.gz')).decode().splitlines())
        actual_descriptions = []; state_locations = []; ambiguous_global = set(); retained = {}; sid = 0
        for call in extraction['calls']:
            request_raw = gzip.decompress(read(call['request']['path'])); response_raw = gzip.decompress(read(call['response']['path']))
            demand(sha(request_raw) == call['request_sha256'] and sha(response_raw) == call['response_sha256'], 'native_uncompressed_bytes')
            request = json.loads(request_raw); response = json.loads(response_raw)
            demand(request['original_json'] == request['candidate_json'] and sha(request['original_json'].encode()) == '608e4f54ebf89d85f9778a26034144c6c7cc3f5f8e0b988cbcd9a5ac57dcb937', 'trained_noop_request')
            demand(len(response['worlds']) == 2, 'two_world_request')
            for world in response['worlds']:
                ordinal = len(report['worlds']); target = json.loads(next(targets))
                demand(world['world_id'] == f'train_fit53_{ordinal:04d}' == target['world']['id'], 'original_TRAIN_order')
                demand(world['public_sha256'] == primary['worlds'][ordinal]['public_sha256'], 'TRAIN_public_identity')
                rows = world['rows']; nodes = graph(rows)
                free, restricted, baseline, chosen, differences, actions, uncertain = reconstruct_dp(nodes, target)
                charge = quotient(nodes, rows, free, target)
                stored = primary['worlds'][ordinal]
                for result, name in ((free[0], 'unrestricted_root'), (restricted[0], 'fixed_b_root'), (baseline[0], 'baseline_root'), (chosen[0], 'selected_policy_root'), (differences[0], 'selected_policy_root_delta')):
                    same_band(result, stored[name], 'root_' + name)
                for name, value in charge.items(): demand(stored['charge_quotient'][name] == value, 'charge_summary_' + name)
                for i, node in enumerate(nodes):
                    demand(state_locations == [] or len(state_locations) == sid, 'global_index_count')
                    state_locations.append([ordinal,i])
                    hidden_bytes = bytes.fromhex(rows[i]['feature_hidden_f64_le_hex'])+struct.pack('<d',1.)
                    demand(cache[data_start+sid*392:data_start+(sid+1)*392] == hidden_bytes, 'all_native_hidden_cache_bytes')
                    terminal = node['terminal']; score = node['scores'][terminal]
                    demand(score == Q.from_float(descriptors['terminal_scores'][sid]), 'all_native_terminal_thresholds')
                    if sid in support_ids: retained[sid] = (list(node['hidden'])+[Q(1)], score)
                    if i in uncertain: ambiguous_global.add(sid)
                    want = actions[i]
                    others = [a for a in (1,2,3) if node['legal'][a] and a != want]
                    if want in (1,2,3): others.append(terminal)
                    actual_descriptions.extend([sid,want,a] for a in others)
                    demand(target['states'][i]['global_state_index'] == sid, 'target_global_state_binding')
                    sid += 1
                report['worlds'].append({'ordinal': ordinal, 'states': len(nodes), 'ambiguous': len(uncertain),
                    'charge': charge, 'baseline_root': list(map(str,baseline[0])), 'free_root': list(map(str,free[0])),
                    'restricted_root': list(map(str,restricted[0]))})
                if ordinal%8 == 7: print(json.dumps({'worlds_checked':ordinal+1,'states_checked':sid}),flush=True)
        demand(next(targets,None) is None, 'all_target_worlds_consumed')
        demand(len(report['worlds']) == 64 and sid == 29215 and len(ambiguous_global) == 566, 'full_TRAIN_scope')
        demand(actual_descriptions == descriptors['rows'] and state_locations == descriptors['states'], 'all_22056_constraints_rebuilt')
        unique_descriptions = [d for d in actual_descriptions if d[0] not in ambiguous_global]
        demand(len(unique_descriptions) == 20924 and len(actual_descriptions) == 22056, 'unique_constraint_scope')
        demand(set(retained) == support_ids, 'all_witness_hidden_sources')
        report['primary'] = witness_check(old_witness, actual_descriptions, retained, theta, ambiguous_global, document(NATIVE/'output/ORIGINAL_MAP_NATIVE_CERTIFICATE.json'))
        report['masked_original'] = witness_check(old_witness, actual_descriptions, retained, theta, ambiguous_global, document(NATIVE/'output/MASKED_EXISTING_WITNESS.json'), True)
        report['unique'] = witness_check(unique_witness, unique_descriptions, retained, theta, ambiguous_global, document(NATIVE/'output/UNIQUE_NATIVE_CERTIFICATE.json'))
        # Independent coarser 97-operation absolute error bound. Each operation
        # increases accumulated error by at most u*(49M+E)+eta.
        u = Q(1,2**52); eta = Q(1000001,2**1022); power = (1+u)**97
        coarse_error = (power-1)*(49*1000000+eta/u)
        demand(coarse_error <= ERROR, 'independent_native_roundoff_bound')
        demand(Q(native_result['roundoff']['operation_recurrence_bound']) <= coarse_error, 'reported_finer_bound_consistent')
        report['roundoff'] = {'independent_97_operation_bound': str(coarse_error), 'display': float(coarse_error), 'allowance_used': str(ERROR), 'actual_hidden_words_bounded': True}
        report['totals'] = {'worlds':64,'states':sid,'action_constraints':len(actual_descriptions),'unique_action_constraints':len(unique_descriptions),'ambiguous_states':len(ambiguous_global),
            'charge_variant_groups':sum(w['charge']['charge_variant_groups'] for w in report['worlds']),
            'action_inconsistent_groups':sum(w['charge']['action_inconsistent_groups'] for w in report['worlds']),
            'terminal_inconsistent_groups':sum(w['charge']['terminal_inconsistent_groups'] for w in report['worlds'])}
        for path in PINS: read(path)
        report.update(status='PASS', inputs_unchanged=True,
            fixed_encoder_and_belief_required=True, root_optimality_impossible_claimed=False,
            conditional_on_pinned_native_reference_probability_enclosures=True)
    except BaseException as error:
        report.update(status='FAIL', error=repr(error), traceback=traceback.format_exc())
    finally:
        signal.setitimer(signal.ITIMER_REAL, 0)
        report.update(finished_utc=datetime.now(timezone.utc).isoformat(), checks=dict(COUNTS), check_count=sum(COUNTS.values()),
                      wall_seconds=time.monotonic()-started,cpu_seconds=time.process_time(),peak_rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)
        raw=(json.dumps(report,sort_keys=True,indent=2)+'\n').encode()
        with (HERE/'RESULT.json').open('xb') as stream: stream.write(raw); stream.flush(); os.fsync(stream.fileno())
        print(json.dumps({'status':report['status'],'bytes':len(raw),'sha256':sha(raw),'wall_seconds':report['wall_seconds'],
                          'check_count':report['check_count'],'error':report.get('error')}),flush=True)
    if report['status'] != 'PASS': raise SystemExit(1)


if __name__ == '__main__': main()
