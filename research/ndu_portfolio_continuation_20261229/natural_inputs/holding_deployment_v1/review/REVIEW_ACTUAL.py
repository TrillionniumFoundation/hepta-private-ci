"""Read-only reconciliation of frozen holding outputs; never imports model/native code."""
from fractions import Fraction as F
import hashlib
import json
import math
from pathlib import Path
import time
import zipfile

BASE = Path('/home/qian-qi/ndu-portfolio-ca8ebade3ce1-rust/continuation-20261229/execution/holding_deployment_actual_rog_v1')
PUBLIC = BASE/'public_review'
OUT = BASE/'independent_review_v1'
KINDS = ('text', 'image', 'speech')
AXES = ('dense_macs', 'neural_calls', 'events', 'output_bytes')
MAXIMUM = (32, 2, 2)
COSTS = {'text.initialize': (1048576, 1, 64, 0), 'text.advance': (16384, 1, 1, 0),
    'text.readout': (0, 0, 0, 1), 'image.initialize': (254464, 1, 28, 0),
    'image.readout': (58368, 1, 0, 3136), 'speech.initialize': (655360, 1, 64, 0),
    'speech.readout': (270336, 1, 0, 16384), 'wait': (0, 0, 0, 0)}
PRICES = (100, 1000000, 100000, 100)
BINDINGS = ('objective_digest', 'model_generation', 'cost_schema_digest', 'state_map_digest')


def identity(path):
    h = hashlib.sha256(); size = 0
    with Path(path).open('rb') as stream:
        while chunk := stream.read(1048576): h.update(chunk); size += len(chunk)
    return dict(bytes=size, sha256=h.hexdigest())


def read(path):
    return json.loads(Path(path).read_text())


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(',', ':'), allow_nan=False).encode()


def next_action(index, p):
    if p == MAXIMUM[index]: return None
    return KINDS[index]+('.initialize' if p == 0 else '.readout' if index != 0 or p % 2 else '.advance')


PHASE_COSTS = [[COSTS[next_action(i, p)] for p in range(maximum)] for i, maximum in enumerate(MAXIMUM)]
WEIGHTS = [[-((-F.from_float(0.02)*sum(x*y for x, y in zip(cost, PRICES))).numerator//
    (-F.from_float(0.02)*sum(x*y for x, y in zip(cost, PRICES))).denominator)+256
    for cost in row] for row in PHASE_COSTS]


def spent(progress):
    return [sum(cost[axis] for row, n in zip(PHASE_COSTS, progress) for cost in row[:n]) for axis in range(4)]


def holding(progress):
    return sum(sum(weights[p:]) for weights, p in zip(WEIGHTS, progress))


def cleanup(progress):
    return 1+sum(p < m for p, m in zip(progress, MAXIMUM))


def fee(action, progress):
    return 1000000+sum(x*y for x, y in zip(COSTS[action], PRICES))+holding(progress)


def legal(slot, progress, budget):
    balance = [a-b for a, b in zip((budget, 20, 171, 19536), spent(progress))]
    quota = 80-1-slot-sum(progress)
    assert min(balance) >= 0 and quota >= 36-slot+cleanup(progress)
    result = {}
    if slot == 36: return result
    for i in range(3):
        action = next_action(i, progress[i])
        if action is None or any(a > b for a, b in zip(COSTS[action], balance)): continue
        following = list(progress); following[i] += 1
        if quota-2 >= 35-slot+cleanup(following): result[action] = following
    result['wait'] = list(progress)
    return result


def native(directory, graph):
    invocation = read(directory/'NATIVE_RECEIPT.json')
    for key, file in (('stdin', 'input.tsv'), ('stdout', 'stdout.tsv'), ('stderr', 'stderr.log')):
        assert identity(directory/file) == dict(bytes=invocation[key+'_bytes'], sha256=invocation[key+'_sha256'])
    assert invocation['returncode'] == 0 and not invocation['external_timeout'] and invocation['numerical_gate_passed']
    assert invocation['executable_sha256'] == 'ca7ae31b490aa7e9cde54610768b0a061e97208f978778df01f3949c871e5321'
    by_state = [[] for _ in graph['nodes']]
    for action in graph['actions']: by_state[action['state_id']].append(action)
    lines = [['HEPTA_FINITE_NDU_DAG_V1'], ['BIND']+[graph['bindings'][k] for k in BINDINGS],
        ['PROFILE']+graph['profile_words'], ['GRAPH', graph['layer_count'], len(by_state), len(graph['actions']), 0, 10000000000]]
    for state, (node, actions) in enumerate(zip(graph['nodes'], by_state)):
        assert node['id'] == state
        lines.append(['NODE', state, node['layer'], len(actions)])
        if not actions: lines.append(['TERMINAL', state, node['terminal_value_ticks']])
        for order, action in enumerate(actions):
            assert action['count'] == 1 and action['local_index'] == order
            lines.append(['ACTION', state, order, action['fee_ticks'], action['next_state_id']])
    assert ('\n'.join('\t'.join(map(str, row)) for row in lines)+'\n').encode() == (directory/'input.tsv').read_bytes()
    rows = iter(line.split('\t') for line in (directory/'stdout.tsv').read_text().splitlines())
    def take(tag, size):
        row = next(rows); assert row[0] == tag and len(row) == size
        return row[1:]
    take('HEPTA_FINITE_NDU_DAG_RESULT_V1', 1)
    assert take('BIND', 5) == [graph['bindings'][k] for k in BINDINGS]
    assert take('INPUT', 2) == [identity(directory/'input.tsv')['sha256']]
    assert take('PROFILE', 7) == graph['profile_words']
    assert list(map(int, take('COUNTS', 4))) == [graph['layer_count'], len(by_state), len(graph['actions'])]
    root = take('ROOT', 8); assert int(root[0]) == 0
    assert int(root[6]) == invocation['completed_operations'] <= 10000000
    assert 0 <= float(root[5]) <= 1e-8 and take('AUTHORITY', 2) == ['DENY_ALL']
    states, action_values = [], []
    for state, actions in enumerate(by_state):
        row = take('STATE', 8); assert [int(row[0]), int(row[1])] == [state, graph['nodes'][state]['layer']]
        values = list(map(float, row[3:])); assert all(math.isfinite(x) for x in values)
        assert all(-4 <= values[k] <= values[k+1] <= 0 for k in (0, 2)) and values[1] >= values[2]
        current = []
        for order in range(len(actions)):
            item = take('ACTION', 5); assert list(map(int, item[:2])) == [state, order]
            bounds = list(map(float, item[2:])); assert -4 <= bounds[0] <= bounds[1] <= 0
            current.append(bounds)
        if current:
            best = max(range(len(current)), key=lambda i: current[i][0])
            assert int(row[2]) == best and values[:2] == [current[best][0], max(x[1] for x in current)]
        else: assert row[2] == '-' and values[:2] == values[2:]
        states.append(values); action_values.append(current)
    assert next(rows, None) is None and states[0] == list(map(float, root[1:5]))
    assert float(root[5]) >= states[0][1]-states[0][2]
    return dict(states=states, actions=action_values, root=root, receipt=invocation)


def main():
    began = time.perf_counter(); OUT.mkdir(exist_ok=False)
    q = read(PUBLIC/'results/QUALIFICATION.json'); r = read(PUBLIC/'RUN_RECEIPT.json'); artifacts = read(BASE/'ARTIFACT_REVIEW.json')
    assert identity(PUBLIC/'results/QUALIFICATION.json')['sha256'] == '88c880a350bff7656de2445d50bd05c3b63dbfc3c904e96be75d661d3c382897'
    assert identity(PUBLIC/'RUN_RECEIPT.json')['sha256'] == 'dfa5365104a0bab28f4fb214d0757f75e58bd1dd64d4beaa9b49443b3ac8437f'
    assert q['passed'] and not q['failures'] and q['native_invocations'] == 6
    assert q['global_torch_rng_preserved'] and q['source_and_input_unchanged'] and q['training_steps'] == 0
    assert r['scientific_exit_code'] == 0 and r['scientific_launch_count'] == 1 and not r['scientific_timeout']
    assert r['scientific_passed'] and r['sources_unchanged'] and r['inputs_unchanged']
    assert r['process_tree_quiescent_before_artifact_io'] and r['supervision']['complete_tree_quiescent']
    assert r['supervision']['subreaper_readback'] and not r['supervision']['leader_left_descendants']
    assert r['whole_tree_memory_enforcement']['memory_max_bytes'] == 2147483648
    assert len(r['affinity']) == 2 and r['inherited_per_process_rlimit_as'] == [2147483648]*2
    assert len(artifacts['public_members']) == 114 and len(r['source_before']) == 43 and len(r['input_before']) == 11
    for name, expected in artifacts['public_members'].items(): assert identity(PUBLIC/name) == expected
    for name, expected in r['source_before'].items(): assert identity(PUBLIC/'sources'/name) == expected
    for record in artifacts['archives'].values():
        assert identity(record['path']) == {k: record[k] for k in ('bytes', 'sha256')}
        with zipfile.ZipFile(record['path']) as archive: assert archive.testzip() is None
    source_prefix = PUBLIC/'sources/research/ndu_portfolio_continuation_20261229/natural_inputs/holding_deployment_v1'
    frozen = read(source_prefix/'transport/RUN_FREEZE_V1.json')
    assert frozen['private_input_identities'] == r['input_before'] and len(read(source_prefix/'SOURCE_FREEZE_V1.json')['files']) == 36
    for row in read(source_prefix/'transport/PRIVATE_INPUTS_V1.json')['files']:
        assert identity(row['path']) == {k: row[k] for k in ('bytes', 'sha256')}
    assert len(q['all_policy_runs']) == 27 and len({x['run_id'] for x in q['all_policy_runs']}) == 27
    totals = {kind:{axis:0 for axis in AXES[:3]} for kind in KINDS}; rows = []; executions = {}
    for row in q['all_policy_runs']:
        report = read(PUBLIC/'results'/row['run_id']/'EXECUTION.json'); executions[row['run_id']] = report
        assert report['passed'] and len(report['slots']) == 36 and report['run_id'] == row['run_id']
        assert report['mac_budget'] == row['mac_budget'] and report['policy'] == row['policy']
        progress = [0, 0, 0]; inversions = 0
        for slot, item in enumerate(report['slots']):
            allowed = legal(slot, progress, row['mac_budget'])
            assert item['slot'] == slot and item['progress_before'] == progress and item['action'] in allowed
            assert item['fee_ticks'] == fee(item['action'], progress)
            assert row['validation']['holding']['slot_fee_ticks'][slot] == item['fee_ticks']
            assert row['validation']['holding']['start_state_holding_ticks'][slot] == holding(progress)
            progress = allowed[item['action']]; assert item['progress_after'] == progress
            inversions += item['action'] == 'wait' and slot < 35 and report['slots'][slot+1]['action'] != 'wait'
        expected = dict(zip(AXES, spent(progress))); owner = report['owner']['run']
        assert progress == row['final_progress'] == report['final_progress']
        assert row['action_sequence'] == [item['action'] for item in report['slots']]
        assert {a:owner['initial'][a]-owner['remaining'][a] for a in AXES} == expected
        assert row['validation']['observed_cost'] == row['validation']['reserved_cost'] == expected
        assert owner['used_operations'] == 1+36+sum(progress)+cleanup(progress) <= 80
        assert all(p['status'] == 'stopped' and p['pending_operation'] is None for p in report['owner']['processes'])
        assert report['completed'] == dict(zip(KINDS, [p == m for p, m in zip(progress, MAXIMUM)]))
        assert report['setup_fee_ticks'] == 10000000+report['deployment_completed_operations']
        for i, kind in enumerate(KINDS):
            expected_kind = {axis:sum(c[a] for c in PHASE_COSTS[i][:progress[i]]) for a, axis in enumerate(AXES[:3])}
            assert report['observed_model_counters'][kind] == expected_kind
            for axis in AXES[:3]: totals[kind][axis] += expected_kind[axis]
            emitted = progress[i]//2 if i == 0 else int(progress[i] == 2)
            assert len(report['output_tensor_digests'][kind]) == q['reference_checks'][row['run_id']][kind]['emissions_checked'] == emitted
        assert inversions == len(row['validation']['holding']['adjacent_wait_action_pairs'])
        if row['policy'] == 'native_ndu': assert inversions == 0 and row['native_gap_upper'] <= 1e-8
        else: assert report['deployment_completed_operations'] == 0
        rows.append(dict(run_id=row['run_id'],budget=row['mac_budget'],policy=row['policy'],final_progress=progress,
            adjacent_wait_action_pairs=inversions,observed_cost=expected,owner_operations=owner['used_operations'],
            setup_fee_ticks=report['setup_fee_ticks'],completed_operations=report['deployment_completed_operations']))
    summaries = []; edge_count = 0; native_calls = []
    for comparison in q['comparisons']:
        budget = comparison['mac_budget']; native_report = executions[f'b{budget}-native_ndu']
        directory = PUBLIC/'results'/f'b{budget}-native_ndu'
        graph = read(directory/'GRAPH.json'); result = native(directory/'native_plan', graph); native_calls.append(result['receipt'])
        assert result['states'][0][2:] == native_report['native_policy_interval']
        for action in graph['actions']:
            node = graph['nodes'][action['state_id']]; progress = node['progress']
            assert action['fee_ticks'] == fee(action['action'], progress)
            assert graph['nodes'][action['next_state_id']]['progress'] == legal(node['layer'], progress, budget)[action['action']]
            edge_count += 1
        audit_directory = PUBLIC/'results'/f'audit_{budget}'; audit_graph = read(audit_directory/'GRAPH.json')
        audit = native(audit_directory, audit_graph); native_calls.append(audit['receipt'])
        names = audit_graph['policy_names']; values = dict(zip(names, audit['actions'][0]))
        generation = {name:audit['states'][1+i][2:] for i, name in enumerate(names)}
        assert values == comparison['full_values_in_declared_cu'] and generation == comparison['generation_values_in_declared_cu']
        assert read(audit_directory/'COMPARISON.json') == comparison
        for i, name in enumerate(names):
            report = executions[f'b{budget}-{name}']; assert audit_graph['actions'][i]['fee_ticks'] == report['setup_fee_ticks']
            for slot in range(36):
                edge = audit_graph['actions'][9+slot*9+i]
                assert edge['action'] == report['slots'][slot]['action'] and edge['fee_ticks'] == report['slots'][slot]['fee_ticks']
        for c in comparison['comparisons']:
            n, b = values['native_ndu'], values[c['baseline']]
            interval = [math.nextafter(n[0]-b[1], -math.inf), math.nextafter(n[1]-b[0], math.inf)]
            assert interval == c['native_minus_baseline_interval']
            assert c['native_strictly_better'] == (interval[0] > 0) and c['baseline_strictly_better'] == (interval[1] < 0)
        best = max((name for name in names if name != 'native_ndu'), key=lambda name: sum(values[name]))
        best_comparison = next(c for c in comparison['comparisons'] if c['baseline'] == best)
        summaries.append(dict(mac_budget=budget,native_final_progress=native_report['final_progress'],
            native_gap_upper=native_report['native_gap_upper'],native_work=native_report['deployment_completed_operations'],
            audit_work=comparison['audit_completed_operations'],full_values=values,generation_values=generation,
            best_baseline=best,best_baseline_comparison=best_comparison,
            baseline_wins=sum(c['baseline_strictly_better'] for c in comparison['comparisons']),
            native_wins=sum(c['native_strictly_better'] for c in comparison['comparisons'])))
    fault_report = read(PUBLIC/'results/admitted_fault/EXECUTION.json'); fault = q['fault']
    assert not fault_report['passed'] and fault['retry_rejected'] and fault['operations_spent'] == 3
    assert fault['retry_neural_counters_before'] == fault['retry_neural_counters_after']
    assert fault['actual_debit'] == fault['quoted_reservation'] == dict(zip(AXES,COSTS['image.initialize']))
    assert fault['statuses']['controller'] == fault['statuses']['image'] == 'failed' and fault['actual_neural_calls'] == 1
    for kind in KINDS:
        for axis in AXES[:3]:
            totals[kind][axis] += q['offline_reference_neural_cost'][kind][axis]+fault_report['observed_model_counters'][kind][axis]
    assert totals == q['entire_experiment_neural_counters']
    assert len(q['malformed_native_outputs_rejected']) == 16 and all(x['rejected'] for x in q['malformed_native_outputs_rejected'])
    assert len(q['actual_run_preservation']) == 28 and len(q['reference_checks']) == 27
    with zipfile.ZipFile(artifacts['archives']['holding_private_tensors']['path']) as archive:
        for evidence in q['actual_run_preservation']:
            snapshot = evidence['private_snapshot']; data = archive.read(evidence['run_id']+'/'+snapshot['file'])
            assert len(data) == snapshot['bytes'] and hashlib.sha256(data).hexdigest() == snapshot['sha256']
    result = dict(schema='hepta.holding-deployment-independent-review.v1',passed=True,scope='read-only byte, phase, fee, quota, returned native interval and report reconciliation; no tensor numeric re-execution',
        originals={str(p.relative_to(BASE)):identity(p) for p in (PUBLIC/'results/QUALIFICATION.json',PUBLIC/'RUN_RECEIPT.json',BASE/'ARTIFACT_REVIEW.json')},
        public_member_count=114,source_count=43,private_input_count=11,archive_crc_count=3,private_archives_extracted=False,
        policy_runs=rows,slots_checked=972,graph_edges_checked=edge_count,native_calls=native_calls,comparison_summaries=summaries,
        malformed_rejections=16,private_snapshots_hashed_without_deserializing=28,
        charged_failure=dict(reservation=fault['actual_debit'],actual_physical_hooks=fault_report['observed_model_counters'],retry_rejected=True),
        entire_experiment_neural_counters=totals,environment=q['environment'],scientific_seconds=r['scientific_seconds'],
        actual_tree_cap_bytes=2147483648,source_model_input_unchanged=True,native_or_model_calls_in_this_review=0,
        natural_quality_claim=False,stochastic_risk_claim=False,elapsed_seconds=time.perf_counter()-began)
    with (OUT/'RESULT_SUMMARY.json').open('x') as stream: json.dump(result,stream,sort_keys=True,indent=2);stream.write('\n')
    print(json.dumps(dict(passed=True,path=str(OUT/'RESULT_SUMMARY.json'),identity=identity(OUT/'RESULT_SUMMARY.json'),
        budgets=[{k:row[k] for k in ('mac_budget','best_baseline','best_baseline_comparison','native_work','audit_work')} for row in summaries])))


if __name__ == '__main__':
    main()
