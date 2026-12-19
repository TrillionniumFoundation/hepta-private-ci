#!/usr/bin/env python3
"""Independent Bellman-certificate verification using exact greedy mass allocation.

Imports no producer or earlier checker. Reads actual IEEE-754 bit fields,
source-bound graph words and every retained Fraction certificate. It verifies
local Bellman identities and the strict DAG; it performs no model forward,
gradient update, new sample, parameter edit or policy deployment.
"""
from collections import Counter
from datetime import datetime, timezone
from fractions import Fraction as F
import argparse
import gzip
import hashlib
import io
import json
import os
from pathlib import Path
import resource
import shutil
import signal
import struct
import time
import traceback

S = 1 << 32
CHECKS = Counter()


def check(ok, name):
    if not ok:
        raise AssertionError(name)
    CHECKS[name] += 1


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def encoded(value):
    return (json.dumps(value, sort_keys=True, separators=(',', ':'), allow_nan=False) + '\n').encode()


def utc():
    return datetime.now(timezone.utc).isoformat()


def read(pin):
    path = Path(pin['path'])
    check(path.is_file() and not path.is_symlink(), 'regular_pinned_file')
    raw = path.read_bytes()
    check(len(raw) == pin['bytes'] and sha(raw) == pin['sha256'], 'pinned_file_identity')
    return raw


def ieee64(encoded_words, count):
    raw = bytes.fromhex(encoded_words)
    check(len(raw) == 8 * count, 'native_f64_word_count')
    output = []
    for offset in range(0, len(raw), 8):
        bits = int.from_bytes(raw[offset:offset + 8], 'little')
        sign, exponent, fraction = bits >> 63, (bits >> 52) & 2047, bits & ((1 << 52) - 1)
        check(exponent != 2047, 'native_f64_finite')
        coefficient = fraction if exponent == 0 else fraction + (1 << 52)
        power = -1074 if exponent == 0 else exponent - 1075
        coefficient = -coefficient if sign else coefficient
        output.append(F(coefficient << power) if power >= 0 else F(coefficient, 1 << -power))
    return tuple(output)


def probability(encoded_words):
    lower, upper = ieee64(encoded_words, 2)
    lower, upper = max(F(0), lower), min(F(1), upper)
    check(lower <= upper, 'probability_intersection')
    return lower, upper


def q32_fee(value):
    check(0 <= value <= 1, 'fee_codec_domain')
    scaled = value * S
    floor, remainder = divmod(scaled.numerator, scaled.denominator)
    return floor + int(2 * remainder > scaled.denominator or
                       (2 * remainder == scaled.denominator and floor & 1))


def simplex_extreme(masses, values, maximize):
    """Start at lower masses, allocate remaining mass by exact value order.

    This is an exchange-argument algorithm, distinct from producer vertices.
    """
    check(0 < len(masses) == len(values) <= 3, 'simplex_row_dimension')
    check(all(F(0) <= lo <= hi <= F(1) for lo, hi in masses), 'simplex_mass_box')
    allocated = [lo for lo, _ in masses]
    remaining = F(1) - sum(allocated)
    check(remaining >= 0 and remaining <= sum(hi - lo for lo, hi in masses), 'simplex_nonempty')
    order = sorted(range(len(values)), key=lambda j: (values[j], -j), reverse=maximize)
    for j in order:
        amount = min(remaining, masses[j][1] - allocated[j])
        allocated[j] += amount
        remaining -= amount
    check(remaining == 0 and sum(allocated) == 1, 'simplex_full_mass')
    return sum(p * value for p, value in zip(allocated, values))


def expectation(masses, bands):
    return (simplex_extreme(masses, [b[0] for b in bands], False),
            simplex_extreme(masses, [b[1] for b in bands], True))


def terminal(endpoint, action, cost):
    check(action in (0, 4, 5) and type(cost) is int and 0 <= cost <= 6 * S, 'terminal_domain')
    if action == 0:
        value = F(max(-S, -cost), S)
        return value, value
    if action == 4:
        atoms = F(max(-S, S - cost), S), F(-1)
    else:
        atoms = F(-1), F(max(-S, S - cost), S)
    v0 = (1 - endpoint[0]) * atoms[0] + endpoint[0] * atoms[1]
    v1 = (1 - endpoint[1]) * atoms[0] + endpoint[1] * atoms[1]
    return min(v0, v1), max(v0, v1)


def native_exact(value):
    check(set(value) == {'numerator_hex', 'binary_exponent', 'denominator_u64'}, 'native_exact_schema')
    numerator, power, denominator = int(value['numerator_hex'], 16), value['binary_exponent'], value['denominator_u64']
    check(type(power) is int and -8192 <= power <= 8192 and type(denominator) is int and 0 < denominator <= 128,
          'native_exact_domain')
    check(format(numerator, 'x') == value['numerator_hex'] and
          (numerator % 2 != 0 or numerator == 0 and power == 0), 'native_exact_canonical')
    return F(numerator, denominator) * (F(2) ** power)


def native_band(value):
    lower, upper = native_exact(value['lo']), native_exact(value['hi'])
    check(lower <= upper, 'native_band_order')
    return lower, upper


def report_band(value):
    check(set(value) == {'exact', 'display_only'}, 'reported_band_schema')
    lower, upper = [F(s) for s in value['exact']]
    check(lower <= upper and value['exact'] == [str(lower), str(upper)], 'reported_exact_canonical')
    # Display floats carry no proof authority and are intentionally not compared.
    return lower, upper


def parse_graph(audit, native):
    rows = audit['rows']
    check(0 < len(rows) <= 20000 and len(rows) == native['native_states'], 'graph_state_count')
    graph = hashlib.sha256(b'hepta.fit53.reference-law-full-state-graph.v1\0')
    fee_hash = hashlib.sha256(b'hepta.ndu-cost-only.actual-fee-words.v1\0')
    score_hash = hashlib.sha256(b'hepta.ndu-cost-only.policy-score-action-words.v1\0')
    endpoints, edges, old_actions = [], [], []
    maximum_error = F(0)
    for index, row in enumerate(rows):
        check(row['native_state_index'] == index and 0 <= row['state']['tick'] <= 6, 'graph_state_order')
        key = bytes.fromhex(row['state_key_hex'])
        check(sha(key) == row['state_sha256'], 'state_key_sha')
        graph.update(struct.pack('<QQ', index, len(key)))
        graph.update(key)
        graph.update(bytes.fromhex(row['reference_endpoint_f64_le_hex']))
        legal = row['legal']
        check(len(legal) == 6 and all(type(v) is bool for v in legal), 'legal_action_mask')
        score_hash.update(struct.pack('<Q', index))
        for action_name, words_name in [('baseline_action', 'baseline_scores_f64_le_hex'),
                                         ('candidate_action', 'candidate_scores_f64_le_hex')]:
            action = row[action_name]
            values = ieee64(row[words_name], 6)
            check(type(action) is int and 0 <= action < 6 and legal[action], 'selected_action_legality')
            check(all(values[action] > values[a] or values[action] == values[a] and action <= a
                      for a in range(6) if legal[a]), 'native_score_argmax_and_tie')
            score_hash.update(bytes.fromhex(row[words_name]))
        score_hash.update(struct.pack('<QQ', row['baseline_action'], row['candidate_action']))
        old_actions.append(row['baseline_action'])
        endpoints.append(probability(row['reference_endpoint_f64_le_hex']))
        check(all(e['action'] in (1, 2, 3) for e in row['branches']), 'branch_action_grammar')
        groups = {}
        for action in (1, 2, 3):
            group = [edge for edge in row['branches'] if edge['action'] == action]
            check(bool(group) == legal[action] and len(group) <= 3, 'legal_continuation_complete')
            graph.update(struct.pack('<QQ', action, len(group)))
            converted = []
            for edge in group:
                target = edge['next_native_state_index']
                check(type(target) is int and 0 <= target < len(rows) and
                      row['state']['tick'] < rows[target]['state']['tick'] <= 6, 'strict_tick_dag')
                mass = probability(edge['normalized_probability_f64_le_hex'])
                word, = ieee64(edge['fee_f64_le_hex'], 1)
                fee = q32_fee(word)
                maximum_error = max(maximum_error, abs(word - F(fee, S)))
                graph.update(struct.pack('<Q', target))
                graph.update(bytes.fromhex(edge['normalized_probability_f64_le_hex']))
                graph.update(bytes.fromhex(edge['fee_f64_le_hex']))
                fee_hash.update(struct.pack('<QQQ', index, action, target))
                fee_hash.update(bytes.fromhex(edge['fee_f64_le_hex']))
                fee_hash.update(struct.pack('<Q', fee))
                converted.append((target, fee, mass))
            if converted:
                simplex_extreme([e[2] for e in converted], [F(0)] * len(converted), False)
            groups[action] = converted
        edges.append(groups)
    check(graph.hexdigest() == audit['environment_graph_sha256'] == native['environment_graph_sha256'], 'full_graph_digest')
    check(score_hash.hexdigest() == native['policy_score_action_words_sha256'], 'full_score_action_digest')
    check(fee_hash.hexdigest() == native['fee_conversion_sha256'], 'full_fee_digest')
    check(maximum_error == native_exact(native['maximum_individual_fee_conversion_error'])
          and maximum_error <= F(1, 2 * S), 'exact_fee_error_bound')
    return rows, endpoints, edges, old_actions


def read_jsonlines(pin):
    raw = read(pin)
    digest = hashlib.sha256()
    expanded, lines = 0, []
    with gzip.GzipFile(fileobj=io.BytesIO(raw), mode='rb') as stream:
        while True:
            line = stream.readline(1024 * 1024 + 1)
            if not line:
                break
            check(len(line) <= 1024 * 1024 and line.endswith(b'\n'), 'certificate_line_bound')
            expanded += len(line)
            check(expanded <= pin['uncompressed_bytes'] <= 64 * 1024**2, 'certificate_expansion_bound')
            digest.update(line)
            lines.append(json.loads(line))
    check(expanded == pin['uncompressed_bytes'] and digest.hexdigest() == pin['uncompressed_sha256']
          and len(lines) == pin['json_lines'], 'complete_certificate_bytes')
    return lines


def finite_closure(rows, edges):
    domain = {(i, 0) for i in range(len(rows))}
    todo = list(sorted(domain))
    for index, cost in todo:
        for action in (1, 2, 3):
            for target, fee, _ in edges[index][action]:
                child = target, cost + fee
                check(child[1] <= 6 * S, 'closure_cost_bound')
                if child not in domain:
                    domain.add(child)
                    todo.append(child)
                    check(len(domain) <= 65536, 'closure_size_bound')
    return domain


def check_world(world, audit, native):
    rows, endpoints, edges, old = parse_graph(audit, native)
    for field in ('environment_graph_sha256', 'fee_conversion_sha256', 'policy_score_action_words_sha256'):
        check(world[field] == native[field], 'world_redundant_native_digest')
    domain = finite_closure(rows, edges)
    check(len(domain) == world['augmented_states'] == native['augmented_states'], 'finite_closure_count')
    check(max(c for _, c in domain) == world['maximum_cumulative_cost_raw'] == native['maximum_cumulative_cost_raw'],
          'finite_closure_maximum')
    lines = read_jsonlines(world['certificate'])
    header, entries = lines[0], lines[1:]
    check(header == {'schema': 'hepta.train64.finite-ndu-bellman-rows.v1', 'ordinal': world['ordinal'],
                     'public_sha256': world['public_sha256'], 'environment_graph_sha256': native['environment_graph_sha256'],
                     'columns': ['native_index', 'cost_raw', 'lower_action', 'G_L', 'G_U', 'baseline_L', 'baseline_U']},
          'certificate_header_identity')
    table = {}
    keys = []
    for entry in entries:
        check(type(entry) is list and len(entry) == 7, 'certificate_row_schema')
        index, cost, choice = entry[:3]
        check(all(type(x) is int for x in (index, cost, choice)) and 0 <= index < len(rows) and
              0 <= cost <= 6 * S and 0 <= choice < 6 and rows[index]['legal'][choice], 'certificate_row_domain')
        values = tuple(F(s) for s in entry[3:])
        check(list(map(str, values)) == entry[3:], 'certificate_fraction_canonical')
        check(-1 <= values[0] <= values[1] <= 1 and -1 <= values[2] <= values[3] <= 1,
              'certificate_value_bounds')
        key = index, cost
        check(key not in table, 'unique_certificate_row')
        table[key] = choice, values
        keys.append(key)
    check(keys == sorted(domain), 'exact_domain_no_missing_or_extra')
    diagnostics = read_jsonlines(world['diagnostics'])
    check(diagnostics[0] == {'schema': 'hepta.train64.finite-cost-action-diagnostic.v1', 'ordinal': world['ordinal']},
          'diagnostic_header_identity')
    check(len(diagnostics) == len(rows) + 1, 'all_native_diagnostics_present')
    by_state = [[] for _ in rows]
    action_bands = {}

    def action_value(index, cost, action, baseline=False):
        if action in (0, 4, 5):
            return terminal(endpoints[index], action, cost)
        group = edges[index][action]
        check(bool(group), 'legal_action_has_branches')
        bands = []
        for target, fee, _ in group:
            _, child = table[target, cost + fee]
            bands.append(child[2:4] if baseline else child[0:2])
        return expectation([e[2] for e in group], bands)

    for index, cost in keys:
        choice, values = table[index, cost]
        bounds = {a: action_value(index, cost, a) for a in range(6) if rows[index]['legal'][a]}
        chosen_lower = bounds[choice][0]
        check(values[0] == chosen_lower, 'chosen_action_lower_equality')
        check(all(chosen_lower > band[0] or chosen_lower == band[0] and choice <= action
                  for action, band in bounds.items()), 'lower_policy_maximum_and_tie')
        check(all(values[1] >= band[1] for band in bounds.values()) and any(values[1] == b[1] for b in bounds.values()),
              'all_legal_upper_supersolution_and_tightness')
        check(values[2:4] == action_value(index, cost, old[index], True), 'baseline_Bellman_identity')
        check(values[1] >= values[3], 'baseline_in_enriched_upper_class')
        action_bands[index, cost] = bounds
        by_state[index].append(cost)
    varying, conflicting, pair_total, first_conflict = 0, 0, 0, None
    for index, costs in enumerate(by_state):
        chosen = Counter(table[index, cost][0] for cost in costs)
        strict = []
        strict_counts = Counter()
        for cost in costs:
            choice, _ = table[index, cost]
            bands = action_bands[index, cost]
            if all(bands[choice][0] > band[1] for action, band in bands.items() if action != choice):
                strict.append({'cost_raw': cost, 'action': choice,
                               'action_bounds_exact': [[a, str(b[0]), str(b[1])] for a, b in sorted(bands.items())]})
                strict_counts[choice] += 1
        pair_count = 0
        earlier = Counter()
        first_pair = None
        earliest = strict[0] if strict else None
        for item in strict:
            pair_count += sum(count for action, count in earlier.items() if action != item['action'])
            if first_pair is None and earliest['action'] != item['action']:
                first_pair = [earliest, item]
            earlier[item['action']] += 1
        expected = {'native_state_index': index, 'cost_contexts': len(costs),
                    'lower_action_counts': [[a, n] for a, n in sorted(chosen.items())],
                    'lower_action_varies_with_cost': len(chosen) > 1,
                    'strict_optimal_action_counts': [[a, n] for a, n in sorted(strict_counts.items())],
                    'strict_incompatible_cost_pairs': pair_count,
                    'first_lexicographic_strict_incompatible_pair': first_pair}
        check(diagnostics[index + 1] == expected, 'complete_cost_diagnostic_identity')
        varying += len(chosen) > 1
        conflicting += pair_count > 0
        pair_total += pair_count
        if first_pair is not None and first_conflict is None:
            first_conflict = {'native_state_index': index, 'state_sha256': rows[index]['state_sha256'], 'pair': first_pair}
    for field, actual in [('states_with_lower_action_cost_dependence', varying),
                           ('states_with_strict_incompatible_cost_optima', conflicting),
                           ('strict_incompatible_cost_pairs', pair_total), ('first_strict_cost_conflict', first_conflict)]:
        check(world[field] == actual, 'world_diagnostic_summary')
    root_choice, root = table[0, 0]
    check(world['root_lower_action'] == root_choice and report_band(world['optimal_value_envelope']) == root[:2], 'root_envelope')
    check(report_band(world['baseline_value']) == root[2:4] == native_band(native['root_baseline_value']), 'prior_baseline_exact_parity')
    joint = native_band(native['root_candidate_value'])
    check(report_band(world['joint91_value']) == joint, 'prior_joint91_identity')
    for name, fixed in [('baseline', root[2:4]), ('joint91', joint)]:
        gap = max(F(0), root[0] - fixed[1]), max(F(0), root[1] - fixed[0])
        check(report_band(world['optimal_minus_' + name + '_gap']) == gap, 'optimal_class_gap')
        check(F(world['lower_policy_minus_' + name + '_guaranteed_lower']['exact']) == root[0] - fixed[1],
              'untruncated_selected_policy_guarantee')
    return {'ordinal': world['ordinal'], 'native_states': len(rows), 'augmented_states': len(domain),
            'root_envelope_exact': [str(v) for v in root[:2]], 'baseline_exact': [str(v) for v in root[2:4]],
            'joint91_exact': [str(v) for v in joint], 'states_with_cost_dependence': varying,
            'states_with_strict_cost_conflict': conflicting, 'strict_cost_pairs': pair_total,
            'certificate_sha256': world['certificate']['sha256'], 'diagnostics_sha256': world['diagnostics']['sha256']}


def run(plan_path, expected):
    started, cpu = time.monotonic(), time.process_time()
    plan_raw = plan_path.read_bytes()
    check(sha(plan_raw) == expected, 'explicit_checker_plan')
    plan = json.loads(plan_raw)
    root = plan_path.parent
    check(Path(__file__).resolve().parent == root and sha(Path(__file__).read_bytes()) == plan['checker_sha256'], 'checker_source_identity')
    limits = plan['resources']
    resource.setrlimit(resource.RLIMIT_AS, (limits['memory_bytes'],) * 2)
    resource.setrlimit(resource.RLIMIT_CPU, (limits['cpu_seconds'], limits['cpu_hard_seconds']))
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    def expired(signum, frame):
        raise TimeoutError('independent certificate check resource cap')
    signal.signal(signal.SIGALRM, expired)
    signal.signal(signal.SIGXCPU, expired)
    signal.setitimer(signal.ITIMER_REAL, limits['wall_seconds'])
    output = root / 'output'
    output.mkdir(mode=0o700, exist_ok=False)
    result = {'schema': 'hepta.train64.finite-ndu-bellman-independent-audit.v1', 'status': 'RUNNING',
              'started_utc': utc(), 'plan_sha256': expected, 'worlds': [], 'all_certificates_verified': False,
              'model_forwards': 0, 'gradient_steps': 0, 'new_draws': 0, 'parameter_edits': 0,
              'algorithm': 'independent IEEE bit decoding, exact greedy simplex allocation, local Bellman certificate verification',
              'claim_scope': 'finite enriched observable world/state/cost policy class; no network realizability or market claim'}
    pins = list(plan['inputs'])
    try:
        available = next(int(line.split()[1]) * 1024 for line in Path('/proc/meminfo').read_text().splitlines()
                         if line.startswith('MemAvailable:'))
        free = shutil.disk_usage(root).free
        check(available >= limits['minimum_mem_available_bytes'] and free >= limits['minimum_disk_free_bytes'],
              'fresh_host_resource_admission')
        result['admission'] = {'mem_available_bytes': available, 'disk_free_bytes': free}
        docs = {p['role']: json.loads(read(p)) for p in pins}
        producer, protocol, prior = docs['producer_result'], docs['science_protocol'], docs['prior_result']
        check(producer['complete_envelope'] and producer['inputs_unchanged'] and producer['status'] == 'COMPLETE_FINITE_ENVELOPE',
              'producer_complete_identity')
        check(producer['plan_sha256'] == plan['producer_plan_sha256'], 'producer_plan_binding')
        check(next(p['sha256'] for p in pins if p['role'] == 'producer_plan') == plan['producer_plan_sha256'],
              'actual_producer_plan_file_binding')
        check(prior['joint_finite_TRAIN_reference_qualified'] and prior['inputs_unchanged'], 'prior_qualification_status')
        check(len(producer['worlds']) == 64 and len(protocol['old_graph_calls']) == 32, 'complete_cohort_menu')
        check(all(producer[k] == 0 for k in ('model_forwards', 'gradient_steps', 'LP_calls', 'new_draws')), 'producer_zero_forward_counters')
        check(producer['policy_dynamic_programs_started'] == producer['policy_dynamic_programs_completed'] == 64, 'producer_actual_dp_count')
        for ordinal, world in enumerate(producer['worlds']):
            check(world['ordinal'] == ordinal, 'fixed_world_order')
            pins.extend([world['certificate'], world['diagnostics']])
        for call in protocol['old_graph_calls']:
            pins.extend([call['request'], call['response']])
        for pin in pins:
            read(pin)
        for pair, call in enumerate(protocol['old_graph_calls']):
            check(call['ordinals'] == [2 * pair, 2 * pair + 1], 'fixed_graph_pair_order')
            req_raw, resp_raw = read(call['request']), read(call['response'])
            request, response = json.loads(req_raw), json.loads(resp_raw)
            check(response['request_sha256'] == sha(req_raw), 'native_request_response_binding')
            check(request['profile'] == response['profile'] == 'hepta.joint-renewal.fit53-fixed-reference-policy-delta-guard.v1',
                  'graph_source_linear_profile')
            check(request['expected_implementation_sha256'] == response['source_identity']['implementation_sha256'], 'native_source_binding')
            for field, model_field in [('original_sha256', 'original_json'), ('candidate_sha256', 'candidate_json'),
                                       ('environment_reference_sha256', 'environment_reference_json')]:
                check(sha(request[model_field].encode()) == response[field] == protocol[field] == prior[field], 'actual_model_reference_binding')
            check(response['quality']['complete_requested_cohort_evaluated'] and len(response['worlds']) == len(request['worlds']) == 2,
                  'complete_native_graph_pair')
            for offset, ordinal in enumerate(call['ordinals']):
                world, native = producer['worlds'][ordinal], prior['worlds'][ordinal]['ndu_native_quality']
                check(native['profile'] == 'hepta.joint-renewal.fit53-fixed-reference-cost-only-ndu-guard.v1'
                      and native['complete_native_state_cost_closure'] and native['all_legal_states_seeded_at_cost_zero']
                      and native['different_costs_merged'] is False, 'prior_finite_cost_contract')
                objective = native['objective']
                check(objective['discount_raw'] == objective['utility_scale_raw'] == S
                      and objective['terminal_realized_raw'] == [-S, 0, S]
                      and objective['lower_raw'] == -S and objective['upper_raw'] == S, 'prior_objective_contract')
                audit, public = response['worlds'][offset], request['worlds'][offset]
                check(sha(public['public_json'].encode()) == public['expected_public_sha256'] == world['public_sha256'] == audit['public_sha256']
                      == native['public_sha256'] == protocol['worlds'][ordinal]['public_sha256'], 'world_public_identity')
                check(world['native_states'] == protocol['worlds'][ordinal]['native_states'], 'world_size_binding')
                result['worlds'].append(check_world(world, audit, native))
                print(json.dumps({'event': 'verified_world', 'ordinal': ordinal, 'elapsed_seconds': time.monotonic() - started}), flush=True)
        aggregate = producer['aggregate']
        check(sum(w['native_states'] for w in result['worlds']) == aggregate['native_states'] == 29215, 'complete_native_total')
        check(sum(w['augmented_states'] for w in result['worlds']) == aggregate['augmented_states'] == 199931, 'complete_augmented_total')
        for field in ('optimal_value_envelope', 'baseline_value', 'joint91_value', 'optimal_minus_baseline_gap', 'optimal_minus_joint91_gap'):
            mean = tuple(sum(report_band(w[field])[i] for w in producer['worlds']) / 64 for i in (0, 1))
            check(report_band(aggregate['mean_' + field]) == mean, 'all64_exact_mean_band')
        for field in ('lower_policy_minus_baseline_guaranteed_lower', 'lower_policy_minus_joint91_guaranteed_lower'):
            mean = sum(F(w[field]['exact']) for w in producer['worlds']) / 64
            check(F(aggregate['mean_' + field]['exact']) == mean, 'all64_untruncated_mean_guarantee')
        for field in ('states_with_lower_action_cost_dependence', 'states_with_strict_incompatible_cost_optima', 'strict_incompatible_cost_pairs'):
            check(sum(w[field] for w in producer['worlds']) == aggregate[field], 'all64_cost_diagnostics')
        first = next(({'ordinal': w['ordinal'], **w['first_strict_cost_conflict']} for w in producer['worlds']
                      if w['first_strict_cost_conflict'] is not None), None)
        check(first == aggregate['first_lexicographic_strict_cost_conflict'], 'cohort_first_strict_conflict')
        result['verified_aggregate'] = aggregate
        result['status'] = 'VERIFIED_PENDING_FINAL_IDENTITY'
    except BaseException as error:
        result.update(status='FAILED', error=repr(error), traceback=traceback.format_exc())
    finally:
        signal.setitimer(signal.ITIMER_REAL, limits['cleanup_seconds'])
        resource.setrlimit(resource.RLIMIT_CPU, (limits['cpu_hard_seconds'],) * 2)
        try:
            check(plan_path.read_bytes() == plan_raw, 'final_plan_identity')
            check(sha(Path(__file__).read_bytes()) == plan['checker_sha256'], 'final_checker_identity')
            for pin in pins:
                read(pin)
            result['inputs_unchanged'] = True
        except BaseException as error:
            result.update(status='FAILED_FINAL_IDENTITY', inputs_unchanged=False, final_error=repr(error))
        result['all_certificates_verified'] = result['status'] == 'VERIFIED_PENDING_FINAL_IDENTITY' and result.get('inputs_unchanged', False)
        if result['all_certificates_verified']:
            result['status'] = 'PASS'
        result.update(finished_utc=utc(), wall_seconds=time.monotonic() - started, cpu_seconds=time.process_time() - cpu,
                      peak_rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
                      checks=dict(sorted(CHECKS.items())), check_count=sum(CHECKS.values()))
        raw = encoded(result)
        check(len(raw) <= 8 * 1024**2, 'final_report_byte_cap')
        with (output / 'RESULT.json').open('xb') as stream:
            stream.write(raw)
            stream.flush()
            os.fsync(stream.fileno())
        signal.setitimer(signal.ITIMER_REAL, 0)
    print(json.dumps({'status': result['status'], 'checks': result['check_count'], 'worlds': len(result['worlds']),
                      'result_bytes': len(raw), 'result_sha256': sha(raw), 'wall_seconds': result['wall_seconds']}), flush=True)
    return 0 if result['all_certificates_verified'] else 1


if __name__ == '__main__':
    cli = argparse.ArgumentParser()
    cli.add_argument('--plan', type=Path, required=True)
    cli.add_argument('--plan-sha256', required=True)
    args = cli.parse_args()
    raise SystemExit(run(args.plan, args.plan_sha256))
