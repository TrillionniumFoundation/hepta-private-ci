"""Lossless role permutation of fixed saved words; no expected-value evaluator."""
import base64
import copy
from pathlib import Path

from call_domain import admit_case, admit_workload, route
from compose_io import Store, encoded, error_record
from split_inputs import admit, parse, pin, read


def map_class(ci, cache, progress):
    arc, whole = cache['archive'], cache['map']
    rec = whole['classes'][ci]
    retpin = rec['return']
    path = 'extract/' + retpin['path']
    raw = arc.raw(path)
    if pin(raw) != {k: retpin[k] for k in ('bytes', 'sha256')}:
        raise ValueError('complete saved class return pin')
    old = parse(raw)
    checked = arc.obj(path.replace('.RETURN.json', '.CHECKS.json'))
    if checked['return'] != retpin or checked['all_passed'] is not True or checked['checks'] != old['checks']:
        raise ValueError('saved complete return then original checks')
    if not all(type(v) is bool and v for v in old['checks'].values()):
        raise ValueError('saved class check stream not complete pass')
    old_cases, old_rows = old['cases'], old['mapping']
    if len(old_cases) != 6 or len(old_rows) != 6 or rec['class_index'] != ci or old['class_index'] != ci:
        raise ValueError('original complete class identity')
    cases, rows, old_workload_pins = [], [], []
    for step in range(6):
        global_case = ci * 6 + step
        old_row = whole['cases'][global_case]
        old_case = old_cases[step]
        if old_row != old_rows[step] or old_row['global_case'] != global_case:
            raise ValueError('saved full MAP / return mismatch')
        old_batch, old_local = divmod(global_case, 188)
        wp = whole['workloads'][old_batch]['workload']
        if old_batch not in cache['workloads']:
            wb = arc.raw('extract/' + wp['path'])
            if pin(wb) != {k: wp[k] for k in ('bytes', 'sha256')}:
                raise ValueError('old complete workload pin')
            cache['workloads'][old_batch] = parse(wb)
        saved_wire = cache['workloads'][old_batch]['cases'][old_local]
        if saved_wire != old_case or old_case['function'] != 'q13_compose':
            raise ValueError('old complete workload / class return mismatch')
        expected_route = route(global_case)
        case = copy.deepcopy(old_case)
        case['function'] = expected_route['function']
        admit_case(expected_route['role'], case)
        row = copy.deepcopy(old_row)
        row.update(expected_route)
        row['previous_batch'] = old_batch
        row['previous_case_in_batch'] = old_local
        row['core'] = cache['policy']['cores'][expected_route['role']]
        if ([str(x) for x in case['arguments'][:5]] != row['arguments_decimal_strings'] or
                case['arguments'][5] is not row['mode_boolean'] or
                str(case['expected']['values'][0]) != row['expected_u64_decimal_string']):
            raise ValueError('copied exact words disagree with MAP')
        cases.append(case)
        rows.append(row)
        old_workload_pins.append(wp)
        progress['cases_copied'] = len(cases)
    expected_edges = [[], [], [], [],
                      [{'from_global_case': 6 * ci + j, 'argument_index': j} for j in range(4)],
                      [{'from_global_case': 6 * ci + 4, 'argument_index': 0}]]
    same_args = all(c['arguments'] == o['arguments'] for c, o in zip(cases, old_cases))
    same_expected = all(c['expected'] == o['expected'] for c, o in zip(cases, old_cases))
    checks = {
        'old_complete_return_byte_pin': pin(raw) == {k: retpin[k] for k in ('bytes', 'sha256')},
        'original_checks_bound': checked['checks'] == old['checks'],
        'six_complete_cases_copied': len(cases) == 6,
        'all_arguments_unchanged': same_args,
        'all_expected_unchanged': same_expected,
        'all_global_case_ids_unchanged': [x['global_case'] for x in rows] == list(range(6 * ci, 6 * ci + 6)),
        'all_original_source_pins_unchanged': all(a['original_class_return'] == b['original_class_return'] for a, b in zip(rows, old_rows)),
        'all_expected_from_unchanged': all(a['expected_from'] == b['expected_from'] for a, b in zip(rows, old_rows)),
        'exact_five_composition_edges': [x['incoming_edges'] for x in rows] == expected_edges,
        'copied_group_to_sum_words': all(cases[4]['arguments'][j] == cases[j]['expected']['values'][0] for j in range(4)),
        'copied_sum_to_affine_word': cases[5]['arguments'][0] == cases[4]['expected']['values'][0],
        'mode_and_role_domain': all(x['arguments'][5] is False for x in cases[:5]) and cases[5]['arguments'][5] is True,
        'alpha_is_original_supported_word': cases[5]['arguments'][1] == old['decoded_alpha_q13'] and cases[5]['arguments'][1] in (21203, 32768),
        'sum_f1_not_subject_to_alpha_gate': all(x['role'] == 'sum' for x in rows[:5]),
    }
    return {'class_index': ci, 'row': old['row'], 'slot': old['slot'], 'ascii': old['ascii'],
            'original_complete_class_return_pin': retpin, 'original_complete_class_return': old,
            'original_workloads': old_workload_pins, 'cases': cases, 'mapping': rows,
            'alpha_original_u64_decimal': str(cases[5]['arguments'][1]),
            'Core_or_native_or_quantization_calls': 0, 'checks': checks}


def serialize_batch(batch, cases, rows, package, progress):
    workload = {'schema': 'hepta.hia.agent.workload.v1', 'warmup_iterations': 0,
                'repetitions': 1, 'cases': cases}
    admission = admit_workload(batch, workload, rows)
    raw = encoded(workload)
    b64 = base64.b64encode(raw)
    progress['serialized_workload'] = pin(raw)
    first_equal = True
    if batch in (0, 20):
        old_first = read(package / ('first_workloads/WORKLOAD_%02d.v2.json' % batch), 1 << 20)
        first_equal = old_first == raw
    checks = {
        'exact_188_cases_and_maps': len(cases) == len(rows) == 188,
        'closed_role_domain_admitted': admission['cases'] == 188 and admission['native_execution_asserted'] is False,
        'fixed_one_repetition_zero_warmup': workload['repetitions'] == 1 and workload['warmup_iterations'] == 0,
        'global_case_ids_unique_within_batch': len({x['global_case'] for x in rows}) == 188,
        'global_roles_have_exact_route': all(route(x['global_case'])['batch'] == batch and route(x['global_case'])['case_in_batch'] == j for j, x in enumerate(rows)),
        'u64_decimal_map_roundtrip': all([str(x) for x in c['arguments'][:5]] == m['arguments_decimal_strings'] for c, m in zip(cases, rows)),
        'saved_expected_word_exact': all(str(c['expected']['values'][0]) == m['expected_u64_decimal_string'] for c, m in zip(cases, rows)),
        'JSON_full_roundtrip': parse(raw) == workload,
        'base64_full_roundtrip': base64.b64decode(b64, validate=True) == raw,
        'individual_case_256byte_bound': all(len(encoded(c)) <= 256 for c in cases),
        'raw_workload_48444byte_bound': len(raw) <= 48444,
        'base64_64592byte_bound': len(b64) <= 64592,
        'first_role_cores_workloads_already_frozen_exact': first_equal,
        'expected_sources_are_saved_returns': all(x['expected_from']['kind'].startswith('saved_') for x in rows),
    }
    return {'batch': batch, 'role': 'sum' if batch < 20 else 'affine',
            'workload': workload, 'workload_bytes': pin(raw), 'workload_base64': b64.decode('ascii'),
            'mapping': rows, 'closed_domain_admission': admission,
            'native_actuals_not_yet_present': True, 'checks': checks}


def run(package, binding, output, deadline):
    package = Path(package)
    store = Store(output, deadline)
    cache = {}
    class_pins, workload_pins = [], []
    cases_by_global, rows_by_global = {}, {}
    error = None
    late_errors = []
    passed = False
    try:
        store.stage = 'admit_complete_saved_inputs'
        admission, admission_pin = store.invoke('admit_original', {'fixed_input': binding['fixed_input']},
            lambda progress: admit(package, binding, store, cache, progress))
        store.stage = 'copy_all_original_class_cases'
        for ci in range(752):
            request = {'class_index': ci, 'source_return': cache['map']['classes'][ci]['return']}
            value, returned = store.invoke('class_%04d' % ci, request,
                lambda progress, index=ci: map_class(index, cache, progress))
            class_pins.append({'class_index': ci, 'return': returned})
            for c, m in zip(value['cases'], value['mapping']):
                g = m['global_case']
                if g in cases_by_global:
                    raise ValueError('duplicate original global_case')
                cases_by_global[g], rows_by_global[g] = c, m
        store.stage = 'serialize_role_workloads'
        for batch in range(24):
            selected = sorted((row for row in rows_by_global.values() if row['batch'] == batch),
                              key=lambda row: row['case_in_batch'])
            cases = [cases_by_global[x['global_case']] for x in selected]
            request = {'batch': batch, 'role': 'sum' if batch < 20 else 'affine',
                       'global_cases': [x['global_case'] for x in selected], 'cases': 188}
            value, ret = store.invoke('batch_%02d' % batch, request,
                lambda progress, b=batch, c=cases, m=selected: serialize_batch(b, c, m, package, progress))
            wp = store.save('WORKLOAD_%02d.v2.json' % batch, value['workload'])
            bp = store.save('WORKLOAD_%02d.v2.base64.txt' % batch, value['workload_base64'].encode('ascii'), raw=True)
            mp = store.save('WORKLOAD_%02d.MAP.json' % batch, value['mapping'])
            workload_pins.append({'batch': batch, 'role': value['role'], 'cases': 188,
                                  'workload': wp, 'base64': bp, 'mapping': mp, 'complete_return': ret})
        all_rows = [rows_by_global[g] for g in range(4512)]
        close = {'schema': 'ndu.q13-split.closed-map.v2', 'cases': all_rows, 'classes': class_pins,
                 'workloads': workload_pins, 'edges_per_class': 5, 'source_admission': admission_pin,
                 'cores': cache['policy']['cores'], 'native_actuals_not_yet_present': True,
                 'join_key': 'MAP(batch,case_in_batch)->global_case; never batch*188+local',
                 'acceptance_obligation': 'All4512 official actual returned words plus all3760 actual-producer/consumer-input edges must be independently joined; saved expected-only metadata is not execution.'}
        store.save('COMPOSITION_MAP.v2.json', close)
        store.check('full_4512_global_case_coverage', sorted(cases_by_global) == list(range(4512)))
        store.check('24_complete_role_batches', len(workload_pins) == 24)
        store.check('752_original_classes', len(class_pins) == 752)
        store.check('3760_preserved_edges', sum(len(x['incoming_edges']) for x in all_rows) == 3760)
        store.check('exact_777_metadata_requests_returns', store.requests == store.returns == 777 and store.failed_calls == 0)
        store.check('752_original_alpha_two_words', sum(cases_by_global[6 * ci + 5]['arguments'][1] == 32768 for ci in range(752)) == 748 and sum(cases_by_global[6 * ci + 5]['arguments'][1] == 21203 for ci in range(752)) == 4)
        passed = True
    except BaseException as exc:
        error = error_record(exc)
        store.save('FAILED_PREFIX.json', {'error': error, 'last_call': store.last,
                   'classes_completed': len(class_pins), 'cases_copied': len(cases_by_global),
                   'batches_completed': len(workload_pins)}, critical=True)
    finally:
        if 'archive' in cache:
            try:
                cache['archive'].close()
            except BaseException as exc:
                late_errors.append(error_record(exc))
                store.save('ARCHIVE_CLOSE_FAILURE.json', late_errors[-1], critical=True)
        result = {'schema': 'ndu.q13-split.metadata-result.v2', 'passed': passed and error is None and not late_errors,
                  'error': error, 'cleanup_errors': late_errors, 'counts': store.counts(),
                  'classes_completed': len(class_pins), 'planned_hia_cases': len(cases_by_global),
                  'workloads': workload_pins, 'new_HIA_calls': 0, 'new_quantizations': 0,
                  'new_Core_reference_calls': 0, 'new_model_codec_target_calls': 0,
                  'old_mixed_UNKNOWN_preserved': True, 'automatic_retry': False,
                  'scope': 'Saved word role permutation only; official proofs and4512 native actual returns still required.'}
        store.save('RESULT.json', result, critical=True)
        store.close()
        store.save('FILE_MANIFEST.json', {'schema': 'ndu.q13-split.metadata-members.v2',
                                        'members': list(store.members)}, critical=True)
    return result
