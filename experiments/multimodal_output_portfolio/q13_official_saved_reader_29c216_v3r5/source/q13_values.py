"""Read genuine candidate and baseline returned words; never evaluate a Core."""
from q13_io import require, same, pin
from official_measurements import decode_measurements, uint64_word, elapsed_word, EMPTY_SHA256
from role_join import ROLES, mapping_index, join_verified_native_records, args


def batch_values(audit, batch, raw, obj, chain, workload):
    candidate = decode_measurements(raw, batch, chain)['records']
    role = chain['core_role']; observations = obj['observations']; baseline = []
    require(same(obj['baseline_artifact'], chain['native_artifact']) and
            same(obj['objective'], chain['objective']) and obj['outcome'] == 'unchanged' and
            obj['metric'] == 'artifact_bytes' and obj['candidate_value'] == obj['baseline_value'],
            'actual same-native self-baseline artifact objective')
    require(obj['universal_equivalence_or_native_refinement_proved'] is False,
            'finite observations alone are not universal native proof')
    normal = obj['native_runs']['baseline']['normal']; report = normal['report']
    require(normal['started'] is True and normal['termination_confirmed'] is True and
            normal['status'] == 'returned' and type(normal['returncode']) is int and
            normal['returncode'] == 0 and normal['stderr_sha256'] == EMPTY_SHA256,
            'complete actual baseline child')
    require(report['schema'] == 'hepta.hia.agent.native-observation.v1' and
            report['artifact_sha256'] == chain['native_artifact']['sha256'] and report['complete'] is True,
            'same baseline ELF and full original report')
    for field in ('planned_cases', 'completed_cases', 'measured_calls'):
        require(type(report[field]) is int and report[field] == 188, '188 baseline calls')
    require(type(report['repetitions']) is int and report['repetitions'] == 1 and
            type(report['warmup']) is int and report['warmup'] == 0, 'same one repetition zero warmup')
    require(len(report['observations']) == 188 and len(workload['cases']) == 188, 'full original workloads')
    totals = {'baseline': 0, 'candidate': 0}
    for local, (observation, planned) in enumerate(zip(observations, workload['cases'])):
        require(same(observation['arguments'], planned['arguments']) and
                observation['function'] == planned['function'] == ROLES[role][0],
                'all six actual invocation arguments equal frozen exact workload')
        require(type(observation['index']) is int and observation['index'] == local, 'actual native position')
        returned = observation['baseline_native']
        require(same(returned, report['observations'][local]) and returned['status'] == 'returned' and
                returned['mismatch'] is False and type(returned['values']) is list and len(returned['values']) == 1,
                'actual baseline return equals full original child report')
        value = uint64_word(returned['values'][0]); elapsed = elapsed_word(returned['elapsed_ns'])
        actual_args = [uint64_word(x) for x in observation['arguments'][:5]] + [observation['arguments'][5]]
        require(type(actual_args[5]) is bool and actual_args[5] is (role == 'affine'), 'actual boolean mode')
        require(planned['expected']['status'] == 'returned' and len(planned['expected']['values']) == 1,
                'original copied expectation shape')
        expected = uint64_word(planned['expected']['values'][0])
        audit.check('batch_%02d:baseline-expected:%03d' % (batch, local), value == expected)
        audit.check('batch_%02d:two-real-native-values:%03d' % (batch, local), value == candidate[local]['values'][0])
        baseline.append({'batch': batch, 'case_in_batch': local, 'core_role': role,
            'role': 'baseline_native', 'function': observation['function'], 'status': 'returned',
            'arguments': actual_args, 'values': [value], 'elapsed_ns': elapsed,
            'official_artifact_sha256': pin(raw)['sha256'],
            'official_json_pointer': '/observations/%d/baseline_native' % local,
            'official_child_pointer': '/native_runs/baseline/normal/report/observations/%d' % local})
        totals['baseline'] += int(elapsed)
        totals['candidate'] += int(candidate[local]['elapsed_ns'])
    for name in totals:
        native = obj['native_runs'][name]
        require(str(totals[name]) == native['total_native_ns'] == native['normal']['report']['total_native_ns'],
                'sum of preserved elapsed integers matches original accounting')
    audit.save('batch_%02d/NATIVE_WORDS.json' % batch,
               {'candidate': candidate, 'baseline': baseline, 'expected_used_as_actual': False,
                'actual_native_calls': 376, 'new_native_calls': 0, 'performance_claim': False})
    return candidate, baseline


def join_all(audit, mapping, candidates, baselines, chains):
    for m in mapping:
        for key in ('global_case', 'class_index', 'step', 'batch', 'case_in_batch'):
            require(type(m[key]) is int, 'exact MAP integer index')
    primary = join_verified_native_records(audit, mapping, candidates, chains)
    require(primary['edge_equalities'] == 3760 and primary['cross_batch_edges'] == 792,
            'all actual composed edges, including 792 across role batches')
    positions, by_global = mapping_index(mapping)
    require(len(baselines) == 4512, 'all actual baseline returned words')
    actual = {}
    for row in baselines:
        key = (row['batch'], row['case_in_batch']); require(key in positions, 'baseline explicit MAP position')
        g = positions[key]; require(g not in actual, 'unique baseline invocation')
        m = by_global[g]
        require(row['role'] == 'baseline_native' and row['arguments'] == args(m['arguments_decimal_strings'], m['mode_boolean']),
                'baseline actual args mapped without batch*188 shortcut')
        actual[g] = row
    require(set(actual) == set(range(4512)), 'complete baseline globals')
    edges = cross = 0
    for g, m in by_global.items():
        for edge in m['incoming_edges']:
            source, index = edge['from_global_case'], edge['argument_index']
            audit.check('baseline:composition:%d:%d' % (source, g),
                        actual[source]['values'][0] == actual[g]['arguments'][index])
            edges += 1; cross += int(by_global[source]['batch'] != m['batch'])
    require(edges == 3760 and cross == 792, 'complete baseline edges')
    audit.save('BASELINE_GLOBAL_WORDS.json', {'records': [actual[g] for g in range(4512)],
               'edges': edges, 'cross_batch_edges': cross, 'performance_claim': False})
    return {'candidate_words': 4512, 'baseline_words': 4512, 'candidate_edges': 3760,
            'baseline_edges': 3760, 'cross_batch_edges_each': 792,
            'new_native_calls': 0, 'performance_claim': False}
