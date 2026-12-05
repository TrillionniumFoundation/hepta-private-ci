#!/usr/bin/env python3
"""Exact finite cost-state Bellman envelopes, no forward / fit / draw.

The unchanged parser and Fraction vertex helpers supply primitive arithmetic.
Neither imported evaluate() is called. The only optimization is this explicit
policy dynamic program, with a deterministic action tie rule.
"""
from __future__ import annotations

import argparse
from collections import Counter
from datetime import datetime, timezone
from fractions import Fraction as Q
import gzip
import hashlib
import json
import os
from pathlib import Path
import resource
import shutil
import signal
import struct
import sys
import time
import traceback

import independent_all_cost as parser
import independent_finite_primitives as f

S = 1 << 32
LINEAR_PROFILE = 'hepta.joint-renewal.fit53-fixed-reference-policy-delta-guard.v1'
NDU_PROFILE = 'hepta.joint-renewal.fit53-fixed-reference-cost-only-ndu-guard.v1'


class Limit(BaseException):
    pass


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def json_bytes(value):
    return (json.dumps(value, sort_keys=True, separators=(',', ':'), allow_nan=False) + '\n').encode()


def utc():
    return datetime.now(timezone.utc).isoformat()


def require(condition, message):
    if not condition:
        raise ValueError(message)


def fraction_pair(band):
    return [str(x) for x in band]


def band_report(band):
    return {'exact': fraction_pair(band), 'display_only': [float(x) for x in band]}


def deadline_check(deadline):
    if time.monotonic() >= deadline:
        raise Limit('scientific wall deadline')


def read_pin(pin):
    path = Path(pin['path'])
    require(path.is_file() and not path.is_symlink(), 'not a regular unsymlinked input: ' + str(path))
    raw = path.read_bytes()
    require(len(raw) == pin['bytes'] and sha(raw) == pin['sha256'], 'input identity: ' + str(path))
    return raw


class Budget:
    def __init__(self, root, cap, reserve):
        self.root, self.cap, self.reserve = root, cap, reserve
        self.used = sum(p.stat().st_size for p in root.rglob('*') if p.is_file())
        require(self.used < cap - reserve, 'initial output budget')

    def claim(self, size, final=False):
        maximum = self.cap if final else self.cap - self.reserve
        if self.used + size > maximum:
            raise Limit('owned output byte budget')
        self.used += size

    def exclusive(self, path, raw, final=False):
        self.claim(len(raw), final)
        with path.open('xb') as stream:
            stream.write(raw)
            stream.flush()
            os.fsync(stream.fileno())
        return {'path': str(path), 'bytes': len(raw), 'sha256': sha(raw)}


class BudgetFile:
    def __init__(self, path, budget):
        self.stream = path.open('xb')
        self.budget = budget

    def write(self, data):
        self.budget.claim(len(data))
        return self.stream.write(data)

    def flush(self):
        self.stream.flush()

    def tell(self):
        return self.stream.tell()


class Certificate:
    def __init__(self, path, budget):
        self.path = path
        self.raw = BudgetFile(path, budget)
        self.gz = gzip.GzipFile(filename='', mode='wb', compresslevel=6, fileobj=self.raw, mtime=0)
        self.digest = hashlib.sha256()
        self.bytes = 0
        self.lines = 0
        self.closed = False

    def append(self, value):
        raw = json_bytes(value)
        self.gz.write(raw)
        self.digest.update(raw)
        self.bytes += len(raw)
        self.lines += 1

    def close(self):
        if self.closed:
            return
        try:
            self.gz.close()
            self.raw.stream.flush()
            os.fsync(self.raw.stream.fileno())
        finally:
            self.raw.stream.close()
            self.closed = True

    def receipt(self):
        require(self.closed, 'certificate still open')
        raw = self.path.read_bytes()
        return {'path': str(self.path), 'bytes': len(raw), 'sha256': sha(raw),
                'uncompressed_bytes': self.bytes, 'uncompressed_sha256': self.digest.hexdigest(),
                'json_lines': self.lines}


def closure(rows, edges, limit, deadline):
    n = len(rows)
    domain = {(i, 0) for i in range(n)}
    require(len(domain) <= limit, 'initial native closure cap')
    queue = list(sorted(domain))
    for i, cost in queue:
        deadline_check(deadline)
        for action in (1, 2, 3):
            group = edges[i][action]
            require(bool(group) == rows[i]['legal'][action], 'legal continuation iff nonempty group')
            for target, fee, _ in group:
                require(0 <= fee <= S, 'fee range')
                child = target, cost + fee
                require(child[1] <= 6 * S, 'six-tick cumulative cost bound')
                if child not in domain:
                    require(len(domain) < limit, 'world or cohort closure cap')
                    domain.add(child)
                    queue.append(child)
    return domain


def action_band(i, cost, action, endpoints, edges, table):
    if action in f.TERMINAL:
        return f.terminal_value(endpoints[i], action, cost)
    group = edges[i][action]
    require(bool(group), 'empty legal continuation')
    return f.expectation([edge[2] for edge in group],
                         [table[edge[0], cost + edge[1]] for edge in group])


def solve_world(rows, endpoints, edges, actions, domain, deadline):
    optimum, baseline, choices = {}, {}, {}
    action_values = {}
    for i, cost in sorted(domain, key=lambda p: (rows[p[0]]['state']['tick'], p), reverse=True):
        deadline_check(deadline)
        legal = [a for a in range(6) if rows[i]['legal'][a]]
        require(bool(legal), 'empty legal action set')
        bounds = {a: action_band(i, cost, a, endpoints, edges, optimum) for a in legal}
        choice = max(legal, key=lambda a: (bounds[a][0], -a))
        lower, upper = bounds[choice][0], max(b[1] for b in bounds.values())
        require(-1 <= lower <= upper <= 1, 'Bellman unit interval')
        optimum[i, cost] = lower, upper
        baseline[i, cost] = action_band(i, cost, actions[i][0], endpoints, edges, baseline)
        require(-1 <= baseline[i, cost][0] <= baseline[i, cost][1] <= upper, 'baseline value interval')
        choices[i, cost] = choice
        action_values[i, cost] = bounds
    return optimum, baseline, choices, action_values


def optimum_gap(optimum, fixed):
    return max(Q(0), optimum[0] - fixed[1]), max(Q(0), optimum[1] - fixed[0])


def diagnostics(i, costs, choices, action_values):
    chosen = Counter(choices[i, c] for c in costs)
    strict = Counter()
    first_by_action = {}
    first_strict = None
    first_pair = None
    for cost in costs:
        action = choices[i, cost]
        bounds = action_values[i, cost]
        others = [band[1] for a, band in bounds.items() if a != action]
        if not others or bounds[action][0] > max(others):
            witness = {'cost_raw': cost, 'action': action,
                       'action_bounds_exact': [[a, *fraction_pair(b)] for a, b in sorted(bounds.items())]}
            strict[action] += 1
            first_by_action.setdefault(action, witness)
            if first_strict is None:
                first_strict = witness
            elif first_pair is None and first_strict['action'] != action:
                first_pair = [first_strict, witness]
    pair_count = sum(strict[a] * strict[b] for a in strict for b in strict if a < b)
    require((pair_count > 0) == (first_pair is not None), 'strict conflict witness coverage')
    return {'native_state_index': i, 'cost_contexts': len(costs),
            'lower_action_counts': [[a, chosen[a]] for a in sorted(chosen)],
            'lower_action_varies_with_cost': len(chosen) > 1,
            'strict_optimal_action_counts': [[a, strict[a]] for a in sorted(strict)],
            'strict_incompatible_cost_pairs': pair_count,
            'first_lexicographic_strict_incompatible_pair': first_pair}


def validate_prior(protocol, prior):
    require(prior['joint_finite_TRAIN_reference_qualified'] is True and prior['inputs_unchanged'] is True,
            'prior qualification status')
    for key in ('original_sha256', 'candidate_sha256', 'environment_reference_sha256'):
        require(prior[key] == protocol[key], 'prior model/reference identity')
    require(len(prior['worlds']) == len(protocol['worlds']) == 64, 'prior worlds')
    for ordinal, (world, expected) in enumerate(zip(prior['worlds'], protocol['worlds'])):
        require(world['ordinal'] == expected['ordinal'] == ordinal, 'prior ordinal order')
        native = world['ndu_native_quality']
        require(native['profile'] == NDU_PROFILE and native['complete_native_state_cost_closure'] is True,
                'prior NDU domain profile')
        require(native['all_legal_states_seeded_at_cost_zero'] is True and native['different_costs_merged'] is False,
                'prior closure scope')
        require(world['public_sha256'] == native['public_sha256'] == expected['public_sha256'], 'public identity')
        require(native['native_states'] == expected['native_states'] == world['states'], 'native count')
        require(native['objective']['discount_raw'] == S and native['objective']['utility_scale_raw'] == S,
                'unit-discount research objective')
        require(native['objective']['terminal_realized_raw'] == [-S, 0, S], 'terminal atom contract')
        require(native['objective']['lower_raw'] == -S and native['objective']['upper_raw'] == S,
                'clip contract')
    require(sum(w['ndu_native_quality']['augmented_states'] for w in prior['worlds']) == 199931,
            'prior finite closure total')


def summarize(worlds):
    def mean(key):
        pairs = [[Q(x) for x in world[key]['exact']] for world in worlds]
        return tuple(sum(p[j] for p in pairs) / len(pairs) for j in (0, 1))
    result = {'worlds': len(worlds), 'weighting': 'uniform over all 64 original TRAIN roots',
              'native_states': sum(w['native_states'] for w in worlds),
              'augmented_states': sum(w['augmented_states'] for w in worlds)}
    for name in ('optimal_value_envelope', 'baseline_value', 'joint91_value',
                 'optimal_minus_baseline_gap', 'optimal_minus_joint91_gap'):
        result['mean_' + name] = band_report(mean(name))
    for name in ('lower_policy_minus_baseline_guaranteed_lower', 'lower_policy_minus_joint91_guaranteed_lower'):
        value = sum(Q(w[name]['exact']) for w in worlds) / len(worlds)
        result['mean_' + name] = {'exact': str(value), 'display_only': float(value)}
    for name in ('states_with_lower_action_cost_dependence', 'states_with_strict_incompatible_cost_optima',
                 'strict_incompatible_cost_pairs'):
        result[name] = sum(w[name] for w in worlds)
    result['first_lexicographic_strict_cost_conflict'] = next(
        ({'ordinal': w['ordinal'], **w['first_strict_cost_conflict']} for w in worlds
         if w['first_strict_cost_conflict'] is not None), None)
    return result


def execute(plan_path, expected_sha):
    started_wall, started_cpu = time.monotonic(), time.process_time()
    raw_plan = plan_path.read_bytes()
    require(sha(raw_plan) == expected_sha, 'PLAN command-line SHA')
    plan = json.loads(raw_plan)
    root = Path(plan['owned_root'])
    require(root == plan_path.parent and Path(__file__).resolve().parent == root, 'owned source location')
    require(not (root / 'output').exists(), 'create-only output already exists')
    output = root / 'output'
    output.mkdir()
    limits = plan['resources']
    resource.setrlimit(resource.RLIMIT_AS, (limits['memory_bytes'], limits['memory_bytes']))
    resource.setrlimit(resource.RLIMIT_CPU, (limits['scientific_cpu_seconds'], limits['cpu_hard_seconds']))
    resource.setrlimit(resource.RLIMIT_FSIZE, (limits['total_scope_bytes'], limits['total_scope_bytes']))
    def alarm(_signum, _frame):
        raise Limit('process resource deadline signal')
    signal.signal(signal.SIGALRM, alarm)
    signal.signal(signal.SIGXCPU, alarm)
    signal.setitimer(signal.ITIMER_REAL, limits['scientific_wall_seconds'])
    deadline = started_wall + limits['scientific_wall_seconds']
    result = {'schema': 'hepta.train64.finite-ndu-bellman-envelope.v1', 'status': 'STARTED',
              'started_utc': utc(), 'plan_sha256': expected_sha, 'worlds': [],
              'policy_dynamic_programs_started': 0, 'policy_dynamic_programs_completed': 0,
              'model_forwards': 0, 'gradient_steps': 0, 'LP_calls': 0, 'new_draws': 0,
              'complete_envelope': False, 'inputs_unchanged': False,
              'policy_observation': 'enriched observable (world, complete native State, additional Q32 cost)',
              'weight_space_optimum_claimed': False, 'network_realizability_claimed': False,
              'all_continuous_costs_claimed': False, 'production_eligible': False,
              'independent_certificate_check_completed': False}
    budget = Budget(root, limits['total_scope_bytes'], limits['final_report_reserve_bytes'])
    input_pins = []
    opened = []
    try:
        require(shutil.disk_usage(root).free >= limits['minimum_disk_free_bytes'], 'fresh disk admission')
        mem = dict(line.split(':', 1) for line in Path('/proc/meminfo').read_text().splitlines())
        available = int(mem['MemAvailable'].strip().split()[0]) * 1024
        require(available >= limits['minimum_mem_available_bytes'], 'fresh memory admission')
        result['admission'] = {'disk_free_bytes': shutil.disk_usage(root).free, 'mem_available_bytes': available}
        for rel, pin in plan['sources'].items():
            actual = dict(pin, path=str(root / rel))
            read_pin(actual)
            input_pins.append(actual)
        protocol_pin = dict(plan['science_protocol'], path=str(root / 'SCIENCE_PROTOCOL.json'))
        protocol = json.loads(read_pin(protocol_pin))
        input_pins.append(protocol_pin)
        prior_pin = protocol['prior_result']
        prior = json.loads(read_pin(prior_pin))
        input_pins.append(prior_pin)
        validate_prior(protocol, prior)
        source_calls = [c for c in prior['calls'] if c['kind'] == 'linear']
        require(len(source_calls) == len(protocol['old_graph_calls']) == 32, 'all fixed old calls')
        require([o for c in protocol['old_graph_calls'] for o in c['ordinals']] == list(range(64)), 'whole ordinal menu')
        # Preflight every frozen graph input before the first policy DP; reread
        # it again when consumed and once more in finally, including on failure.
        for call in protocol['old_graph_calls']:
            for key in ('request', 'response'):
                deadline_check(deadline)
                read_pin(call[key])
                input_pins.append(call[key])
        public_seen = set()
        pair_metadata = []
        for call, prior_call in zip(protocol['old_graph_calls'], source_calls):
            deadline_check(deadline)
            require(all(call[key] == prior_call[key] for key in ('ordinals', 'request', 'response')),
                    'prior source call binding')
            req_raw, res_raw = read_pin(call['request']), read_pin(call['response'])
            request, response = json.loads(req_raw), json.loads(res_raw)
            require(request['profile'] == response['profile'] == LINEAR_PROFILE, 'old graph linear profile')
            require(response['request_sha256'] == sha(req_raw), 'old request response binding')
            require(response['source_identity']['implementation_sha256'] == request['expected_implementation_sha256'],
                    'old compiled graph source binding')
            for name, json_name in (('original_sha256', 'original_json'), ('candidate_sha256', 'candidate_json'),
                                    ('environment_reference_sha256', 'environment_reference_json')):
                require(response[name] == protocol[name] == sha(request[json_name].encode()), 'checkpoint bytes identity')
            require(response['quality']['complete_requested_cohort_evaluated'] is True, 'old complete graph pair')
            require(len(request['worlds']) == len(response['worlds']) == len(call['ordinals']) == 2, 'pair cardinality')
            pair_metadata.append({'ordinals': call['ordinals'], 'request': call['request'], 'response': call['response'],
                                  'implementation_sha256': response['source_identity']['implementation_sha256']})
            for pos, ordinal in enumerate(call['ordinals']):
                deadline_check(deadline)
                expected, prior_world = protocol['worlds'][ordinal], prior['worlds'][ordinal]
                public = request['worlds'][pos]
                audit, native = response['worlds'][pos], prior_world['ndu_native_quality']
                public_sha = sha(public['public_json'].encode())
                require(public_sha == public['expected_public_sha256'] == expected['public_sha256'] == audit['public_sha256'],
                        'public source binding')
                require(public_sha not in public_seen and ordinal == len(result['worlds']), 'unique complete world order')
                public_seen.add(public_sha)
                rows, endpoints, edges, actions = parser.parse_graph(audit, native, deadline)
                require(len(rows) == expected['native_states'], 'world native count')
                require(all(e['action'] in (1, 2, 3) for row in rows for e in row['branches']), 'branch action grammar')
                remaining = limits['maximum_augmented_states'] - sum(w['augmented_states'] for w in result['worlds'])
                domain = closure(rows, edges, min(limits['maximum_world_states'], remaining), deadline)
                require(len(domain) == native['augmented_states'], 'old finite closure size')
                require(max(c for _, c in domain) == native['maximum_cumulative_cost_raw'], 'old finite maximum fee')
                result['policy_dynamic_programs_started'] += 1
                budget.exclusive(output / f'{ordinal:02d}.STARTED.json', json_bytes(
                    {'ordinal': ordinal, 'utc': utc(), 'native_states': len(rows), 'augmented_states': len(domain)}))
                optimum, baseline, choices, action_values = solve_world(rows, endpoints, edges, actions, domain, deadline)
                require(baseline[0, 0] == f.exact_band(native['root_baseline_value']), 'exact original root parity')
                candidate = f.exact_band(native['root_candidate_value'])
                root_band = optimum[0, 0]
                certificate = Certificate(output / f'{ordinal:02d}.certificate.jsonl.gz', budget)
                diagnostic_file = Certificate(output / f'{ordinal:02d}.cost_diagnostics.jsonl.gz', budget)
                opened.extend([certificate, diagnostic_file])
                certificate.append({'schema': 'hepta.train64.finite-ndu-bellman-rows.v1', 'ordinal': ordinal,
                    'public_sha256': public_sha, 'environment_graph_sha256': native['environment_graph_sha256'],
                    'columns': ['native_index', 'cost_raw', 'lower_action', 'G_L', 'G_U', 'baseline_L', 'baseline_U']})
                diagnostic_file.append({'schema': 'hepta.train64.finite-cost-action-diagnostic.v1', 'ordinal': ordinal})
                costs_by_state = [[] for _ in rows]
                for i, cost in sorted(domain):
                    deadline_check(deadline)
                    costs_by_state[i].append(cost)
                    certificate.append([i, cost, choices[i, cost], *fraction_pair(optimum[i, cost]),
                                        *fraction_pair(baseline[i, cost])])
                varying = strict_states = strict_pairs = 0
                first_conflict = None
                for i, costs in enumerate(costs_by_state):
                    deadline_check(deadline)
                    item = diagnostics(i, costs, choices, action_values)
                    diagnostic_file.append(item)
                    varying += int(item['lower_action_varies_with_cost'])
                    strict_states += int(item['strict_incompatible_cost_pairs'] > 0)
                    strict_pairs += item['strict_incompatible_cost_pairs']
                    if first_conflict is None and item['strict_incompatible_cost_pairs']:
                        first_conflict = {'native_state_index': i, 'state_sha256': rows[i]['state_sha256'],
                                          'pair': item['first_lexicographic_strict_incompatible_pair']}
                certificate.close()
                diagnostic_file.close()
                world_result = {'ordinal': ordinal, 'public_sha256': public_sha, 'native_states': len(rows),
                    'augmented_states': len(domain), 'maximum_cumulative_cost_raw': max(c for _, c in domain),
                    'environment_graph_sha256': native['environment_graph_sha256'],
                    'fee_conversion_sha256': native['fee_conversion_sha256'],
                    'policy_score_action_words_sha256': native['policy_score_action_words_sha256'],
                    'root_lower_action': choices[0, 0], 'optimal_value_envelope': band_report(root_band),
                    'baseline_value': band_report(baseline[0, 0]), 'joint91_value': band_report(candidate),
                    'original_root_exactly_equals_prior': True,
                    'optimal_minus_baseline_gap': band_report(optimum_gap(root_band, baseline[0, 0])),
                    'optimal_minus_joint91_gap': band_report(optimum_gap(root_band, candidate)),
                    'states_with_lower_action_cost_dependence': varying,
                    'states_with_strict_incompatible_cost_optima': strict_states,
                    'strict_incompatible_cost_pairs': strict_pairs, 'first_strict_cost_conflict': first_conflict,
                    'certificate': certificate.receipt(), 'diagnostics': diagnostic_file.receipt()}
                for label, band in [('baseline', baseline[0, 0]), ('joint91', candidate)]:
                    value = root_band[0] - band[1]
                    world_result[f'lower_policy_minus_{label}_guaranteed_lower'] = {'exact': str(value), 'display_only': float(value)}
                budget.exclusive(output / f'{ordinal:02d}.RESULT.json', json_bytes(world_result))
                result['worlds'].append(world_result)
                result['policy_dynamic_programs_completed'] += 1
                print(json.dumps({'event': 'world_completed', 'ordinal': ordinal, 'native': len(rows),
                                  'augmented': len(domain), 'elapsed': time.monotonic()-started_wall}), flush=True)
                del optimum, baseline, choices, action_values, domain, rows, endpoints, edges, actions
            del request, response, req_raw, res_raw
        require(len(result['worlds']) == result['policy_dynamic_programs_started'] == result['policy_dynamic_programs_completed'] == 64,
                'all 64 dynamic programs completed')
        result['aggregate'] = summarize(result['worlds'])
        require(result['aggregate']['native_states'] == 29215 and result['aggregate']['augmented_states'] == 199931,
                'complete finite domain totals')
        result['source_calls'] = pair_metadata
        result['status'] = 'ENVELOPE_COMPUTED_PENDING_FINAL_IDENTITY'
    except BaseException as error:
        result['status'] = 'FAILED'
        result['error_type'] = type(error).__name__
        result['error'] = str(error)
        result['traceback'] = traceback.format_exc()
    finally:
        signal.setitimer(signal.ITIMER_REAL, limits['cleanup_wall_seconds'])
        resource.setrlimit(resource.RLIMIT_CPU, (limits['cpu_hard_seconds'], limits['cpu_hard_seconds']))
        try:
            for writer in opened:
                writer.close()
            require(plan_path.read_bytes() == raw_plan, 'final PLAN bytes')
            for rel, pin in plan['sources'].items():
                read_pin(dict(pin, path=str(root / rel)))
            for pin in input_pins:
                read_pin(pin)
            result['inputs_unchanged'] = True
        except BaseException as error:
            result['status'] = 'FAILED_FINAL_IDENTITY_OR_CLEANUP'
            result['inputs_unchanged'] = False
            result['final_error_type'], result['final_error'] = type(error).__name__, str(error)
        result['complete_envelope'] = (result['status'] == 'ENVELOPE_COMPUTED_PENDING_FINAL_IDENTITY'
                                       and result['inputs_unchanged'] is True)
        if result['complete_envelope']:
            result['status'] = 'COMPLETE_FINITE_ENVELOPE'
        result['finished_utc'] = utc()
        result['wall_seconds'] = time.monotonic() - started_wall
        result['cpu_seconds'] = time.process_time() - started_cpu
        result['peak_rss_kib'] = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
        result['scope_bytes_before_final_report'] = budget.used
        final_raw = json_bytes(result)
        require(len(final_raw) <= limits['final_report_reserve_bytes'], 'final report reserved size')
        budget.exclusive(output / 'RESULT.json', final_raw, final=True)
        signal.setitimer(signal.ITIMER_REAL, 0)
    print(json.dumps({'status': result['status'], 'complete_envelope': result['complete_envelope'],
                      'worlds': len(result['worlds']), 'result_sha256': sha(final_raw),
                      'wall_seconds': result['wall_seconds']}), flush=True)
    return 0 if result['complete_envelope'] else 1


if __name__ == '__main__':
    ap = argparse.ArgumentParser()
    ap.add_argument('--plan', type=Path, required=True)
    ap.add_argument('--plan-sha256', required=True)
    args = ap.parse_args()
    sys.exit(execute(args.plan, args.plan_sha256))
