"""One sealed construction on an existing TRAIN graph, without native forwards."""
from __future__ import annotations

import argparse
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
import stat
import time
import traceback

import cpwl
import independent_all_cost as parser

S = 1 << 32
LINEAR_PROFILE = 'hepta.joint-renewal.fit53-fixed-reference-policy-delta-guard.v1'


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def raw_json(value):
    return (json.dumps(value, sort_keys=True, separators=(',', ':'), allow_nan=False) + '\n').encode()


def utc():
    return datetime.now(timezone.utc).isoformat()


def require(condition, message):
    cpwl.require(condition, message)


def read_pin(pin):
    path = Path(pin['path'])
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW)
    try:
        before = os.fstat(fd)
        require(stat.S_ISREG(before.st_mode) and before.st_nlink == 1, 'regular single-link input required')
        require(before.st_size == pin['bytes'], 'input length differs: ' + str(path))
        with os.fdopen(fd, 'rb', closefd=False) as stream:
            data = stream.read(pin['bytes'] + 1)
        after = os.fstat(fd)
        require((before.st_dev, before.st_ino, before.st_size, before.st_mtime_ns, before.st_ctime_ns) ==
                (after.st_dev, after.st_ino, after.st_size, after.st_mtime_ns, after.st_ctime_ns),
                'input changed during descriptor read: ' + str(path))
        require(len(data) == pin['bytes'] and sha(data) == pin['sha256'], 'input digest differs: ' + str(path))
        return data
    finally:
        os.close(fd)


def owned_size(root):
    total = 0
    for path in root.rglob('*'):
        if path.is_file():
            require(not path.is_symlink(), 'owned scope contains symlink')
            total += path.stat().st_size
    return total


def write_new(path, raw, root, cap, reserve=0):
    require(owned_size(root) + len(raw) <= cap - reserve, 'owned byte budget')
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
    try:
        with os.fdopen(fd, 'wb', closefd=False) as stream:
            stream.write(raw)
            stream.flush()
            os.fsync(stream.fileno())
    finally:
        os.close(fd)
    fd = os.open(path.parent, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)
    return {'path': str(path), 'bytes': len(raw), 'sha256': sha(raw)}


def fresh_admission(root, limits):
    fields = {}
    for line in Path('/proc/meminfo').read_text().splitlines():
        name, value = line.split(':', 1)
        if name == 'MemAvailable':
            fields['mem_available_bytes'] = int(value.split()[0]) * 1024
    fields['disk_free_bytes'] = shutil.disk_usage(root).free
    require(fields['mem_available_bytes'] >= limits['minimum_mem_available_bytes'], 'available memory admission')
    require(fields['disk_free_bytes'] >= limits['minimum_disk_free_bytes'], 'available output filesystem admission')
    rows = Path('/proc/self/cgroup').read_text().splitlines()
    unified = [line.split(':', 2)[2] for line in rows if line.startswith('0::')]
    require(len(unified) == 1, 'expected cgroup v2 process admission')
    group = Path('/sys/fs/cgroup') / unified[0].lstrip('/')
    fields['cgroup_path'] = str(group)
    fields['memory_max'] = (group / 'memory.max').read_text().strip()
    fields['cpu_max'] = (group / 'cpu.max').read_text().strip()
    require(fields['memory_max'] == str(limits['memory_bytes']), 'memory cap not applied')
    quota, period = fields['cpu_max'].split()
    require(quota != 'max' and int(quota) <= int(period), 'one-CPU quota not applied')
    return fields


def stop_signal(signum, frame):
    raise cpwl.Inconclusive('process resource signal ' + str(signum))


def closure(rows, edges, start):
    visited, order = {start}, [start]
    for index in order:
        for action in (1, 2, 3):
            require(bool(edges[index][action]) == rows[index]['legal'][action], 'complete legal branch domain')
            for target, fee, mass in edges[index][action]:
                require(rows[target]['state']['tick'] > rows[index]['state']['tick'], 'strict tick closure')
                if target not in visited:
                    visited.add(target)
                    order.append(target)
    return sorted(visited)


def finite_parity(raw, compressed_pin, expected, values, qcurves, reachable, budget):
    require(len(raw) == compressed_pin['bytes'] and sha(raw) == compressed_pin['sha256'], 'compressed finite certificate')
    expanded = gzip.decompress(raw)
    require(len(expanded) == expected['bytes'] and sha(expanded) == expected['sha256'], 'expanded finite certificate')
    lines = expanded.splitlines()
    header = json.loads(lines[0])
    require(header['ordinal'] == 3 and header['schema'] == 'hepta.train64.finite-ndu-bellman-rows.v1',
            'finite certificate scope')
    require(header['columns'] == ['native_index', 'cost_raw', 'lower_action', 'G_L', 'G_U', 'baseline_L', 'baseline_U'],
            'finite certificate schema')
    total, seen, selected = 0, set(), set(reachable)
    for line in lines[1:]:
        budget.check()
        row = json.loads(line)
        require(len(row) == 7, 'finite row arity')
        index, cost_raw, action = row[:3]
        key = index, cost_raw
        require(key not in seen, 'duplicate finite context')
        seen.add(key)
        if index not in selected:
            continue
        cost = Q(cost_raw, S)
        low, high = values[index]
        require((low.value(cost), high.value(cost)) == (Q(row[3]), Q(row[4])), 'old finite Bellman exact parity')
        legal = sorted(qcurves[index])
        chosen = max(legal, key=lambda a: (qcurves[index][a][0].value(cost), -a))
        require(chosen == action, 'old finite lower-policy exact parity')
        total += 1
    require(len(lines) == 2172 and len(seen) == 2171 and total > len(reachable), 'complete old finite rows')
    return total


def compile_network(reachable, rows, values, qcurves, budget):
    named = []
    for index in reachable:
        for action in sorted(qcurves[index]):
            low, high = qcurves[index][action]
            named.extend([(index, action, low), (index, 6 + action, high)])
        named.extend([(index, 12, values[index][0]), (index, 13, values[index][1])])
    sparse = []
    hidden_keys = set()
    identity_intervals = 0
    negative_weights = 0
    for index, channel, curve in named:
        terms = cpwl.hinges(curve, budget)
        identity_intervals += len(curve.rows)
        for knot, weight in terms:
            hidden_keys.add((index, knot))
            sparse.append((index, knot, channel, weight))
            negative_weights += weight < 0
    ordered = sorted(hidden_keys)
    ids = {key: i for i, key in enumerate(ordered)}
    state_inputs = {index: i for i, index in enumerate(reachable)}
    hidden = []
    for index, knot in ordered:
        budget.check()
        require(Q(0) < knot <= Q(2), 'state-gating threshold')
        # Inactive preactivation is k-2-C <=0; active is k-C.
        bias = budget.rational(knot - 2)
        require(bias <= 0 and bias + 2 == knot, 'exact one-hot gating identity')
        hidden.append({'state_index': index, 'state_input_column': state_inputs[index],
                       'knot': str(knot), 'state_weight': '2', 'cost_weight': '-1', 'bias': str(bias)})
    outputs = [{'channel': i, 'bias': '-1', 'weights': []} for i in range(14)]
    for index, knot, channel, weight in sparse:
        outputs[channel]['weights'].append([ids[index, knot], str(weight)])
    for output in outputs:
        output['weights'].sort(key=lambda item: item[0])
    counts = {'state_inputs': len(reachable), 'scalar_cost_inputs': 1,
              'hidden_units': len(hidden), 'output_channels': 14,
              'hidden_nonzero_input_weights': 2 * len(hidden),
              'hidden_bias_words': len(hidden), 'output_nonzero_weights': len(sparse),
              'output_bias_words': 14, 'signed_negative_output_weights': negative_weights,
              'whole_interval_relu_identity_checks': identity_intervals,
              'dense_parameter_count_if_materialized': len(hidden) * (len(reachable) + 2) + 14 * (len(hidden) + 1)}
    return {'schema': 'hepta.cost-aware-rational-relu-network.v1',
            'input_contract': 'exact authenticated one-hot State identity plus nonnegative real additional cost',
            'arithmetic': 'exact rational parameters; real ReLU; no F32/F64 runtime qualification',
            'channel_contract': '0..5 lower Q, 6..11 upper Q, 12 lower V, 13 upper V',
            'action_rule': 'largest legal exact lower Q, then smallest native action index',
            'cost_input_column': len(reachable),
            'states': [{'native_state_index': i, 'state_sha256': rows[i]['state_sha256'],
                        'legal': rows[i]['legal']} for i in reachable],
            'hidden_units': hidden, 'outputs': outputs, 'counts': counts,
            'unknown_states_rejected': True, 'illegal_channels_not_admitted_for_argmax': True,
            'floating_point_model_qualified': False, 'native_owner_qualified': False}, counts


def main(plan_path, expected_plan_sha):
    whole_start, cpu_start = time.monotonic(), time.process_time()
    root = plan_path.parent
    plan_raw = plan_path.read_bytes()
    require(sha(plan_raw) == expected_plan_sha, 'explicit plan SHA')
    plan = json.loads(plan_raw)
    limits = plan['resources']
    own_pins = [{'path': str(root / p['path']), 'bytes': p['bytes'], 'sha256': p['sha256']} for p in plan['sources']]
    own_pins.append({'path': str(plan_path), 'bytes': len(plan_raw), 'sha256': expected_plan_sha})
    input_pins = list(plan['inputs'].values())
    cap, reserve = limits['owned_scope_bytes'], limits['final_reserve_bytes']
    output = root / 'output'
    output.mkdir(mode=0o700)
    write_new(root / 'SCIENCE_STARTED.json', raw_json({'started_utc': utc(), 'plan_sha256': expected_plan_sha}),
              root, cap, reserve)
    report = {'schema': 'hepta.train-cost-cpwl-construction.v1', 'status': 'STARTED',
              'started_utc': utc(), 'plan_sha256': expected_plan_sha,
              'new_model_forwards': 0, 'new_native_owner_calls': 0, 'gradient_steps': 0,
              'new_samples': 0, 'LP_calls': 0, 'original_neural_words_edited': 0,
              'bellman_states_completed': 0, 'floating_point_model_qualified': False,
              'native_owner_qualified': False, 'production_adoption': False,
              'completed_exact_CPWL_compilation': False,
              'rational_relu_representation_verified': False, 'inputs_unchanged': False,
              'scope': 'fixed exposed TRAIN ordinal3/state6 legal-successor closure; enriched State-plus-cost policy'}
    budget = None
    try:
        signal.signal(signal.SIGXCPU, stop_signal)
        signal.signal(signal.SIGALRM, stop_signal)
        resource.setrlimit(resource.RLIMIT_CPU, (limits['scientific_cpu_seconds'], limits['cpu_hard_seconds']))
        signal.alarm(limits['scientific_wall_seconds'] + limits['cleanup_wall_seconds'])
        report['admission'] = fresh_admission(root, limits)
        for pin in own_pins:
            read_pin(pin)
        blobs = {name: read_pin(pin) for name, pin in plan['inputs'].items()}
        budget = cpwl.Budget(limits)
        request, response = json.loads(blobs['request']), json.loads(blobs['response'])
        prior, old_bellman = json.loads(blobs['prior_native_result']), json.loads(blobs['finite_bellman_result'])
        corollary = json.loads(blobs['cost_conflict'])
        require(request['profile'] == response['profile'] == LINEAR_PROFILE, 'actual graph profile')
        require(response['request_sha256'] == sha(blobs['request']), 'request/response identity')
        require(response['source_identity']['implementation_sha256'] == request['expected_implementation_sha256'] ==
                plan['reader_implementation_sha256'], 'reader source identity')
        for name, json_name in [('original_sha256', 'original_json'), ('candidate_sha256', 'candidate_json'),
                               ('environment_reference_sha256', 'environment_reference_json')]:
            require(response[name] == plan[name] == sha(request[json_name].encode()), 'retained model/reference identity')
        require(len(request['worlds']) == len(response['worlds']) == 2 and
                response['quality']['complete_requested_cohort_evaluated'] is True, 'complete old source pair')
        audit = response['worlds'][1]
        native = prior['worlds'][3]['ndu_native_quality']
        require(prior['joint_finite_TRAIN_reference_qualified'] is True and prior['inputs_unchanged'] is True,
                'prior exact native qualification')
        public = request['worlds'][1]
        public_hash = sha(public['public_json'].encode())
        require(public_hash == public['expected_public_sha256'] == audit['public_sha256'] == plan['public_sha256'],
                'actual TRAIN public identity')
        require(audit['world_id'] == plan['world_id'] and audit['environment_graph_sha256'] == plan['environment_graph_sha256'],
                'fixed world graph identity')
        rows, endpoints, edges, actions = parser.parse_graph(audit, native, time.monotonic() + limits['scientific_wall_seconds'])
        require(len(rows) == plan['input_native_states'] == 312, 'complete original world size')
        require(all(e['action'] in (1, 2, 3) for row in rows for e in row['branches']), 'branch grammar')
        for row in rows:
            require(json.loads(bytes.fromhex(row['state_key_hex'])) == row['state'], 'full key/State binding')
        require(rows[6]['state_sha256'] == plan['target_state_sha256'], 'fixed target full State')
        reachable = closure(rows, edges, 6)
        require(reachable == plan['reachable_native_indices'] and len(reachable) == 62, 'complete fixed successor closure')
        report['reachable_native_indices'] = reachable
        report['input_native_states'] = len(rows)
        report['graph_identity'] = {k: audit[k] for k in ('world_id', 'public_sha256', 'environment_graph_sha256')}
        graph_pin = write_new(output / 'GRAPH_SLICE.json', raw_json({'source_response': plan['inputs']['response'],
            'member_index': 1, 'native_ndu_digest_record': native,
            'world_id': audit['world_id'], 'public_sha256': public_hash,
            'environment_graph_sha256': audit['environment_graph_sha256'],
            'rows': [rows[i] for i in reachable]}), root, cap, reserve)
        report['graph_slice'] = graph_pin
        values, qcurves = {}, {}
        state_receipts = []
        total_final_segments = 0
        global_width = (Q(0), None, Q(0))
        for index in sorted(reachable, key=lambda i: (rows[i]['state']['tick'], i), reverse=True):
            budget.check()
            legal = [a for a in range(6) if rows[index]['legal'][a]]
            require(bool(legal), 'no legal action at admitted state')
            qs = {}
            for action in legal:
                if action in (0, 4, 5):
                    qs[action] = tuple(cpwl.terminal(endpoints[index], action, side, budget)
                                       for side in ('lower', 'upper'))
                else:
                    group = edges[index][action]
                    require(bool(group), 'missing complete legal continuation')
                    bounds = [edge[2] for edge in group]
                    lo = [cpwl.shifted(values[target][0], Q(fee, S), budget) for target, fee, _ in group]
                    hi = [cpwl.shifted(values[target][1], Q(fee, S), budget) for target, fee, _ in group]
                    qs[action] = (cpwl.expectation(lo, bounds, False, budget), cpwl.expectation(hi, bounds, True, budget))
                cpwl.width(qs[action][0], qs[action][1], budget)
            low = cpwl.maximum([qs[a][0] for a in legal], budget)
            high = cpwl.maximum([qs[a][1] for a in legal], budget)
            width, attaining = cpwl.width(low, high, budget)
            if width > global_width[0]:
                global_width = width, index, attaining
            values[index], qcurves[index] = (low, high), qs
            record = {'native_state_index': index, 'state_sha256': rows[index]['state_sha256'],
                      'legal': rows[index]['legal'], 'lower_V': low.report(), 'upper_V': high.report(),
                      'actions': {str(a): {'lower_Q': qs[a][0].report(), 'upper_Q': qs[a][1].report()} for a in legal},
                      'uniform_regret_enclosure_width': str(width), 'attaining_cost': str(attaining)}
            pin = write_new(output / ('state_%04d.json' % index), raw_json(record), root, cap, reserve)
            state_receipts.append(pin)
            total_final_segments += len(low.rows) + len(high.rows) + sum(len(c.rows) for pair in qs.values() for c in pair)
            report['bellman_states_completed'] += 1
        report['finite_certificate_parity_rows'] = finite_parity(blobs['finite_certificate'],
            plan['inputs']['finite_certificate'], plan['finite_certificate_expanded'],
            values, qcurves, reachable, budget)
        require(old_bellman['status'] == 'COMPLETE_FINITE_ENVELOPE' and old_bellman['model_forwards'] == 0 and
                old_bellman['inputs_unchanged'] is True,
                'old Bellman source result status')
        witness = corollary['witness']
        require(witness['ordinal'] == 3 and witness['native_state_index'] == 6 and
                witness['state_sha256'] == rows[6]['state_sha256'], 'old cost conflict target')
        witness_checks = []
        for item in witness['pair']:
            cost = Q(item['cost_raw'], S)
            actual = [[a, str(qcurves[6][a][0].value(cost)), str(qcurves[6][a][1].value(cost))] for a in sorted(qcurves[6])]
            require(actual == item['action_bounds_exact'], 'old conflict full action bounds parity')
            chosen = max(qcurves[6], key=lambda a: (qcurves[6][a][0].value(cost), -a))
            require(chosen == item['action'], 'old conflict exact chosen action')
            require(qcurves[6][chosen][0].value(cost) > max(qcurves[6][a][1].value(cost) for a in qcurves[6] if a != chosen),
                    'old strict conflict lower/upper action gap')
            witness_checks.append({'cost': str(cost), 'action': chosen, 'action_bounds_exact': actual})
        network, network_counts = compile_network(reachable, rows, values, qcurves, budget)
        network_pin = write_new(output / 'RATIONAL_RELU_NETWORK.json', raw_json(network), root, cap, reserve)
        curve_manifest = write_new(output / 'CURVE_MANIFEST.json', raw_json({'states': sorted(state_receipts, key=lambda p: p['path'])}),
                                   root, cap, reserve)
        target_low, target_high = values[6]
        target_width, target_cost = cpwl.width(target_low, target_high, budget)
        target_policy = cpwl.policy_partition({a: pair[0] for a, pair in qcurves[6].items()}, budget)
        target_pin = write_new(output / 'TARGET_COST_POLICY.json', raw_json({
            'state_sha256': rows[6]['state_sha256'], 'policy': target_policy,
            'lower_V': target_low.report(), 'upper_V': target_high.report(),
            'old_strict_cost_conflict_exactly_preserved': witness_checks}), root, cap, reserve)
        report.update({'state_curves_manifest': curve_manifest, 'rational_network': network_pin,
                       'network_counts': network_counts, 'retained_final_segments': total_final_segments,
                       'target_cost_policy': target_pin,
                       'target_policy_open_cells': len(target_policy['open_cells']),
                       'target_policy_boundary_points': len(target_policy['boundary_actions']),
                       'target_uniform_regret_upper': str(target_width), 'target_widest_cost': str(target_cost),
                       'closure_uniform_regret_upper': str(global_width[0]),
                       'closure_widest_state': global_width[1], 'closure_widest_cost': str(global_width[2]),
                       'old_strict_cost_conflict_exactly_preserved': witness_checks,
                       'completed_exact_CPWL_compilation': True,
                       'rational_relu_representation_verified': True, 'status': 'EXACT_CONSTRUCTION_COMPLETED'})
    except BaseException as error:
        report.update({'status': 'INCONCLUSIVE' if isinstance(error, cpwl.Inconclusive) else 'FAILED',
                       'failure': type(error).__name__ + ': ' + str(error),
                       'traceback': traceback.format_exc(limit=12),
                       'completed_exact_CPWL_compilation': False, 'rational_relu_representation_verified': False})
    finally:
        if budget is not None:
            report['arithmetic_counters'] = budget.report()
        try:
            for pin in own_pins + input_pins:
                read_pin(pin)
            report['inputs_unchanged'] = True
        except BaseException as error:
            report.update({'status': 'FAILED_FINAL_IDENTITY', 'final_identity_error': str(error),
                           'completed_exact_CPWL_compilation': False, 'rational_relu_representation_verified': False})
        report['finished_utc'] = utc()
        report['wall_seconds'] = time.monotonic() - whole_start
        report['cpu_seconds'] = time.process_time() - cpu_start
        report['peak_rss_bytes'] = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss * 1024
        encoded = raw_json(report)
        if len(encoded) > reserve or owned_size(root) + len(encoded) > cap:
            report = {'schema': 'hepta.train-cost-cpwl-construction.v1',
                      'status': 'FAILED_FINAL_OUTPUT_BUDGET', 'plan_sha256': expected_plan_sha,
                      'oversized_report_sha256': sha(encoded), 'oversized_report_bytes': len(encoded),
                      'completed_exact_CPWL_compilation': False, 'rational_relu_representation_verified': False,
                      'floating_point_model_qualified': False, 'native_owner_qualified': False,
                      'bellman_states_completed': report['bellman_states_completed'],
                      'wall_seconds': report['wall_seconds'], 'cpu_seconds': report['cpu_seconds'],
                      'failure_evidence': 'retained completed state files; final report resource refusal'}
            encoded = raw_json(report)
        write_new(output / 'RESULT.json', encoded, root, cap)
        signal.alarm(0)
        print(json.dumps({'status': report['status'], 'result_sha256': sha(encoded),
                          'result_bytes': len(encoded), 'bellman_states_completed': report['bellman_states_completed'],
                          'wall_seconds': report['wall_seconds'], 'cpu_seconds': report['cpu_seconds']}))
    return 0 if report['status'] == 'EXACT_CONSTRUCTION_COMPLETED' else 1


if __name__ == '__main__':
    argument_parser = argparse.ArgumentParser()
    argument_parser.add_argument('--plan', required=True)
    argument_parser.add_argument('--plan-sha256', required=True)
    args = argument_parser.parse_args()
    raise SystemExit(main(Path(args.plan), args.plan_sha256))
