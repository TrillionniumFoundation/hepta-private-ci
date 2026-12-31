"""After ECHILD, inspect original pins and gates; never import or rerun science."""
import hashlib
import json

from actions_io import bounded_read, inventory, raw_json, put
from transport_binding import CAPS, require

CONTROL_CAP = 524288


def control_put(root, name, record):
    raw = raw_json(record)
    require(len(raw) <= CONTROL_CAP, 'CONTROL_FILE_CAP')
    rows, total = inventory(root)
    require(len(rows) + 1 <= CAPS['actual_files']
            and total + len(raw) <= CAPS['actual_bytes'], 'CONTROL_INCLUSIVE_CAP')
    return put(root, name, record)


def validate_completed(root, run, scientific_exit_code):
    rows, total = inventory(root)
    actual = {r['path']: {k: r[k] for k in ('bytes', 'sha256')} for r in rows}
    normal = set(run['normal_science_paths'])
    require(set(actual) == normal and len(rows) == 104, 'EXACT_104_SCIENCE_FILES')
    require(total <= CAPS['science_bytes'] and all(
        r['bytes'] <= run['science_file_caps'][r['path']] <= CAPS['science_file_bytes']
        for r in rows), 'SCIENCE_BYTE_CAPS')

    def read(name):
        return json.loads(bounded_read(root / name))

    def saved_pin(name):
        return {'path': name, **actual[name]}

    def exact_pin(value, name, path_field=True):
        require(all(value[k] == actual[name][k] for k in ('bytes', 'sha256')), 'ORIGINAL_PIN')
        require(not path_field or value['path'] == name, 'ORIGINAL_PIN_PATH')

    def sealed(items, names):
        require(type(items) is list and len(items) == len(names), 'SEALED_COUNT')
        found = set()
        for item in items:
            name = item['path']
            require(name in names and name not in found, 'SEALED_NAME')
            found.add(name)
            exact_pin(item, name)
        require(found == names, 'SEALED_EXACT_SET')

    positives, rejected = run['positive_ids'], run['negative_specs']
    cases = positives + [r[0] for r in rejected]
    require(len(positives) == 8 and len(rejected) == 16 and len(set(cases)) == 24, 'FIXED_CASES')
    q = read('QUALIFICATION.json')
    require(q['schema'] == 'hepta.dyadic-qualification.actual.v2'
            and q['status'] == 'PASSED_FIXED_24_PLUS_8'
            and q['scientific_passed'] is True and scientific_exit_code == 0,
            'QUALIFICATION_AND_EXIT')
    counts = {'candidate_calls': 24, 'positive_returns': 8, 'expected_refusals': 16,
              'backend_validate_calls': 8, 'work_finish_calls': 8, 'directional_moments_calls': 0}
    require(all(type(q[k]) is int and q[k] == v for k, v in counts.items()), 'Q_EXACT_COUNTS')
    require(q['upstream_validation_status'] == 'DENY_ALL'
            and q['q_floor_verified'] is False and q['rust_joint_count_law_qualified'] is False
            and all(q[k] is None for k in ('physical_cost', 'calibration_error', 'host_total_cost'))
            and q['final_acceptance_requires_exit_zero'] is True, 'Q_SCOPE_AND_NULLS')
    require(q['candidate_seal'] == saved_pin('CANDIDATE_SEAL.json')
            and q['postseal_seal'] == saved_pin('POSTSEAL_SEAL.json'), 'Q_SEAL_LINKS')
    candidate_seal, postseal = read('CANDIDATE_SEAL.json'), read('POSTSEAL_SEAL.json')
    pre_names = {n for n in normal if n.startswith(('inputs/', 'candidate/'))}
    post_names = {n for n in normal if n.startswith('postseal/')}
    require(len(pre_names) == 74 and len(post_names) == 17, 'SEAL_LITERAL_COUNTS')
    sealed(candidate_seal['members'], pre_names)
    sealed(postseal['members'], post_names)
    require(candidate_seal['schema'] == 'hepta.dyadic-qualification.candidate-seal.v2'
            and candidate_seal['candidate_calls'] == 24 and candidate_seal['positive_returns'] == 8
            and candidate_seal['expected_refusals'] == 16
            and candidate_seal['backend_validate_calls'] == candidate_seal['directional_moments_calls'] == 0
            and candidate_seal['backend_definitions_loaded_before_seal'] is True
            and candidate_seal['own_checker_absent'] is True, 'CANDIDATE_SEAL_BOUNDARY')
    require(postseal['schema'] == 'hepta.dyadic-qualification.postseal-seal.v2'
            and postseal['candidate_seal'] == saved_pin('CANDIDATE_SEAL.json')
            and postseal['backend_validate_calls'] == postseal['work_finish_calls'] == 8
            and postseal['directional_moments_calls'] == 0, 'POSTSEAL_BOUNDARY')

    inputs, after_inputs = read('inputs/INPUT_MANIFEST.json'), read('inputs/INPUT_AFTER.json')
    require(inputs['schema'] == 'hepta.dyadic-qualification.fixed-inputs.v2'
            and inputs['positive_factory_calls'] == inputs['rejection_factory_calls'] == 1
            and inputs['candidate_calls_so_far'] == 0
            and after_inputs['unchanged'] is True, 'FIXTURE_ONCE_AND_INPUT_GATES')
    require([r['case_id'] for r in inputs['cases']] == cases
            and [r['case_id'] for r in after_inputs['cases']] == cases
            and [r['case_id'] for r in q['cases']] == cases, 'INPUT_AND_Q_CASE_ORDER')
    refusal = read('postseal/REFUSAL_CHECKS.json')
    require(refusal['checked_candidate_records'] == 24 and refusal['checked_expected_refusals'] == 16
            and [r['case_id'] for r in refusal['records']] == cases, 'SAVED_REFUSAL_CHECKS')
    candidate_attempts, original_rows = 0, []
    for index, case in enumerate(cases):
        expected_error = None if index < 8 else rejected[index - 8][1]
        expected_overrides = ({'deadline_ns': 0} if case == 'R15_preexpired_deadline' else
                              {'operation_limit': 1} if case == 'R16_budget_before_second_check' else {})
        input_row, input_after = inputs['cases'][index], after_inputs['cases'][index]
        exact_pin(input_row['input'], 'inputs/' + case + '.bin')
        exact_pin(input_after, 'inputs/' + case + '.bin', False)
        require(input_after['unchanged'] is True and input_row['expected_error'] == expected_error
                and input_row['keywords'] == expected_overrides, 'INPUT_METADATA')
        name = 'candidate/' + case + '.json'
        row, link, refusal_link = read(name), q['cases'][index], refusal['records'][index]
        status = 'RETURNED' if index < 8 else 'EXPECTED_REFUSAL'
        require(row['case_id'] == case and row['status'] == link['status'] == refusal_link['status'] == status
                and link['error_code'] == refusal_link['actual_code'] == expected_error,
                'CANDIDATE_STATUS_LINKS')
        exact_pin(link['record'], name)
        exact_pin(refusal_link['pin'], name, False)
        keywords, work = row['call_keywords'], row['work']
        require(set(keywords) == {'deadline_ns', 'operation_limit'}
                and all(type(v) is int for v in keywords.values()), 'CALL_KEYWORDS')
        kinds = work['by_kind']
        require(type(kinds) is list and all(type(k) is list and len(k) == 3
                and type(k[0]) is str and type(k[1]) is int and type(k[2]) is int for k in kinds)
                and kinds == sorted(kinds) and len({k[0] for k in kinds}) == len(kinds),
                'CANDIDATE_WORK_KIND_SHAPE')
        require(all(type(work[k]) is int for k in ('attempts', 'completed', 'operation_limit',
                'elapsed_ns', 'deadline_ns', 'maximum_integer_bits_observed'))
                and type(work['expired']) is bool, 'CANDIDATE_WORK_TYPES')
        require(sum(k[1] for k in kinds) == work['attempts']
                and sum(k[2] for k in kinds) == work['completed']
                and all(0 <= k[2] <= k[1] for k in kinds)
                and 1 <= work['attempts'] <= 65536 and work['elapsed_ns'] >= 0
                and 0 <= work['maximum_integer_bits_observed'] <= 8389696
                and work['deadline_ns'] <= keywords['deadline_ns']
                and work['operation_limit'] == keywords['operation_limit']
                == expected_overrides.get('operation_limit', 65536), 'CANDIDATE_WORK_LINKS')
        candidate_attempts += work['attempts']
        if index < 8:
            require(work['expired'] is False and work['attempts'] == work['completed']
                    and row['execution_authority'] == 'DENY_ALL'
                    and all(row[k] is None for k in ('physical_calibration', 'full_host_cost',
                                                      'upstream_error_evidence_verified')),
                    'POSITIVE_WORK_AND_SCOPE')
            for field, suffix in (('result', '.result.bin'), ('source', '.source.wire'),
                                  ('evidence', '.evidence.wire')):
                pin = row['originals'][field]
                exact_pin(pin, 'candidate/' + case + suffix)
                if field != 'result':
                    require(type(pin['chunk_lengths']) is list
                            and all(type(n) is int and n >= 0 for n in pin['chunk_lengths'])
                            and sum(pin['chunk_lengths']) == pin['bytes'] < 524288,
                            'WIRE_CHUNKS_AND_FULL_BYTES')
        else:
            require(row['error']['code'] == expected_error
                    and work['expired'] is (expected_error == 'DEADLINE'), 'EXACT_REFUSAL')
            if case == 'R15_preexpired_deadline':
                require((work['attempts'], work['completed'], work['deadline_ns'],
                         keywords['deadline_ns']) == (1, 0, 0, 0), 'PREEXPIRED_ONLY')
            if case == 'R16_budget_before_second_check':
                require((work['attempts'], work['completed'], work['operation_limit']) == (2, 1, 1),
                        'FIRST_OVERLIMIT_ATTEMPT')
        original_rows.append(row)

    independent = q['independent_checks']
    require(independent['status'] == 'PASSED'
            and independent['backend_validate_calls'] == independent['work_finish_calls'] == 8
            and independent['directional_moments_calls'] == 0
            and independent['quantizer_sort_or_wire_helpers_used_as_reference'] is False
            and independent['backend_definition_import_is_not_a_scientific_reference_call'] is True
            and independent['q_floor_verified'] is False
            and independent['calibration_error'] is None and independent['physical_cost'] is None,
            'POSTSEAL_SAVED_SCOPE')
    require(type(independent['independent_assertions']) is int
            and 0 < independent['independent_assertions'] <= 200000
            and sum(independent['categories'].values()) == independent['independent_assertions']
            and len(independent['case_checks']) == 8, 'INDEPENDENT_ASSERTION_BOUNDS')
    backend_attempts = 0
    for index, case in enumerate(positives):
        name = 'postseal/' + case + '.backend.json'
        backend, checks = read(name), read('postseal/' + case + '.checks.json')
        require(backend['case_id'] == checks['case_id'] == case
                and backend['status'] == checks['status'] == 'PASSED'
                and backend['validate_calls'] == backend['finish_calls'] == 1
                and backend['directional_moments_calls'] == 0
                and backend['dimensions'] == checks['expected_dimensions'], 'BACKEND_CALL_AND_SHAPE')
        exact_pin(checks['backend_record'], name, False)
        exact_pin(independent['case_checks'][index], 'postseal/' + case + '.checks.json')
        require(all(checks[k] is True for k in ('input_unchanged', 'candidate_typed_result_unchanged',
                                               'wire_source_and_evidence_exact'))
                and checks['hand_anchor'] == case[:3] and checks['posterior_floor_verified'] is False
                and checks['rust_count_law_qualified'] is False
                and checks['assertions'] == sum(checks['categories'].values()), 'SAVED_CASE_CHECKS')
        work, kinds = backend['work'], backend['work']['by_kind']
        require(type(kinds) is list and all(type(k) is list and len(k) == 2
                and type(k[0]) is str and type(k[1]) is int and k[1] > 0 for k in kinds)
                and kinds == sorted(kinds) and len({k[0] for k in kinds}) == len(kinds),
                'BACKEND_WORK_KIND_SHAPE')
        require(sum(k[1] for k in kinds) == work['attempts']
                and 1 <= work['attempts'] <= 4096 and work['operation_limit'] == 4096
                and work['expired'] is False and work['completed_branches'] == 0
                and dict(kinds).get('finish') == 1 and work['elapsed_ns'] >= 0
                and work['deadline_ns'] > 0, 'BACKEND_VALIDATION_ONLY_WORK')
        backend_attempts += work['attempts']
    require(candidate_attempts == refusal['candidate_attempts'] == independent['candidate_attempts']
            and backend_attempts == independent['backend_attempts']
            and candidate_attempts + backend_attempts == independent['total_attempts']
            <= independent['declared_attempt_cap_including_first_overlimit'] == 1605664, 'ALL_WORK_LINKS')

    raw_events = bounded_read(root / 'CALL_EVENTS.jsonl')
    lines = raw_events.splitlines(keepends=True)
    events = [json.loads(line) for line in lines]
    require(len(events) == 66 and all(line.endswith(b'\n') for line in lines)
            and [e['sequence'] for e in events] == list(range(66))
            and all(type(e['monotonic_ns']) is int for e in events)
            and [e['monotonic_ns'] for e in events] == sorted(e['monotonic_ns'] for e in events),
            'EXACT_EVENTS_AND_CLOCKS')
    prefix = b''.join(lines[:48])
    require(candidate_seal['event_prefix'] == {'bytes': len(prefix),
            'sha256': hashlib.sha256(prefix).hexdigest()}, 'CANDIDATE_EVENT_PREFIX')
    for i, case in enumerate(cases):
        a, b = events[i * 2:i * 2 + 2]
        require(a['phase'] == 'candidate.begin' and b['phase'] == 'candidate.complete'
                and a['case'] == b['case'] == case and a['ordinal'] == b['ordinal'] == i + 1,
                'CANDIDATE_EVENT_PAIR')
    for i, phase in enumerate(('checker.import.begin', 'checker.import.complete')):
        require(events[48 + i]['phase'] == phase
                and events[48 + i]['candidate_seal'] == saved_pin('CANDIDATE_SEAL.json'),
                'CHECKER_IMPORT_AFTER_COMPLETE_SEAL')
    for i, case in enumerate(positives):
        a, b = events[50 + i * 2:52 + i * 2]
        require(a['phase'] == 'backend.validate.begin' and b['phase'] == 'backend.validate.complete'
                and a['case'] == b['case'] == case, 'BACKEND_EVENT_PAIR')
    before, after = read('SOURCE_BEFORE.json'), read('SOURCE_AFTER.json')
    wanted = [{'path': n, **p} for n, p in sorted(run['source_originals'].items())]
    require(before['source_freeze_sha256'] == run['science_freeze']['sha256']
            and before['files'] == after['files'] == wanted and after['unchanged'] is True,
            'EXACT_67_SOURCE_BEFORE_AFTER')
    mb, ma = read('MODULE_BEFORE.json'), read('MODULE_AFTER.json')
    require(mb['own_checker_absent'] is True and mb['backend_validate_calls'] == 0
            and mb['backend_module_definition_load_is_not_validate_call'] is True
            and ma['earlier_modules_unchanged'] is True and ma['backend_validate_calls'] == 8
            and mb['directional_moments_calls'] == ma['directional_moments_calls'] == 0, 'MODULE_BOUNDARY')
    earlier = {r['module']: r for r in mb['files']}
    later = {r['module']: r for r in ma['files']}
    require(len(earlier) == len(mb['files']) and len(later) == len(ma['files'])
            and all(later[n] == row for n, row in earlier.items()), 'MODULE_IMMUTABILITY')
    for row in ma['files']:
        require(row['path'] in run['source_originals']
                and row['sha256'] == run['source_originals'][row['path']]['sha256'], 'MODULE_SOURCE_PIN')
    for name in ('RESOURCE_BEFORE.json', 'RESOURCE_AFTER.json'):
        r = read(name)
        require(r['affinity'] == [run['selected_cpu']] and r['rlimit_as'] == [536870912] * 2
                and r['rlimit_fsize'] == [2097152] * 2 and r['aggregate_memory_verified'] is False
                and r['host_work'] is None and r['physical_calibration'] is None, 'SCIENCE_RESOURCES')
    terminal, entry = read('TERMINAL_GATE.json'), read('ENTRY_RECEIPT.json')
    require(terminal['status_before_final_flush'] == entry['status_before_final_flush'] == q['status']
            and terminal['candidate_calls'] == 24 and terminal['backend_validate_calls'] == 8
            and terminal['directional_moments_calls'] == 0 and terminal['persistent_expired'] is False
            and entry['primary_error'] is None and entry['scientific_passed_before_final_flush'] is True
            and entry['phase_ns_cap'] == 180000000000
            and terminal['phase_deadline_ns'] - terminal['phase_started_ns'] == 180000000000
            and all(0 <= r['observed_elapsed_ns'] < 180000000000 for r in (terminal, entry))
            and terminal['requires_complete_manifest_and_no_failure_file'] is True
            and terminal['final_acceptance_requires_exit_zero'] is entry['final_acceptance_requires_exit_zero'] is True,
            'FINAL_PHASE_CLOCK_AND_GATES')
    manifest = read('SCIENCE_MANIFEST.json')
    require(manifest['schema'] == 'hepta.dyadic-qualification.manifest.v2'
            and manifest['status_before_final_flush'] == q['status']
            and manifest['inclusive_files'] == 104 and manifest['inclusive_bytes'] == total
            and manifest['self_bytes'] == actual['SCIENCE_MANIFEST.json']['bytes']
            and manifest['self_sha256'] is None, 'INCLUSIVE_SCIENCE_MANIFEST')
    sealed(manifest['members'], normal - {'SCIENCE_MANIFEST.json'})
    return {'retention_validated': True, 'scientific_passed': True, 'status': q['status'],
            'files': 104, 'bytes': total, 'candidate_calls': 24, 'backend_validate_calls': 8,
            'work_finish_calls': 8, 'directional_moments_calls': 0, 'call_events': 66,
            'candidate_attempts': candidate_attempts, 'backend_attempts': backend_attempts,
            'qualification': saved_pin('QUALIFICATION.json'), 'candidate_seal': saved_pin('CANDIDATE_SEAL.json'),
            'postseal_seal': saved_pin('POSTSEAL_SEAL.json'), 'binary_originals_deserialized': False,
            'scientific_function_calls': 0, 'candidate_or_backend_imports': 0}


def retain_manifest(root, failure, scientific, quiescent, started, elapsed):
    rows, total = inventory(root)
    record = {'schema': 'hepta.dyadic32.artifact-manifest.v1',
              'files_excluding_self': rows, 'files_including_self': len(rows) + 1,
              'bytes_excluding_self': total, 'bytes_including_self': 0,
              'host_text_reserved_bytes': CAPS['host_text_bytes'],
              'actual_host_text_requires_external_readback': True,
              'static_source_reserved_bytes': CAPS['static_bytes'],
              'maximum_actual_bytes': CAPS['actual_bytes'], 'maximum_file_bytes': CAPS['science_file_bytes'],
              'maximum_actual_files': CAPS['actual_files'], 'complete_tree_quiescent': quiescent,
              'scientific_passed': scientific, 'passed_before_final_exit': failure.primary is None
              and scientific is True and quiescent, 'final_exit_and_exact_readback_required': True,
              'outer_started_monotonic': started, 'elapsed_before_manifest': elapsed, **failure.record()}
    for _ in range(10):
        size = total + len(raw_json(record))
        if record['bytes_including_self'] == size:
            break
        record['bytes_including_self'] = size
    else:
        raise ValueError('MANIFEST_SIZE_FIXPOINT')
    result = control_put(root, 'ARTIFACT_MANIFEST.json', record)
    final_rows, final_bytes = inventory(root)
    require(len(final_rows) == len(rows) + 1 and final_bytes == size, 'MANIFEST_INCLUSIVE_READBACK')
    return result

