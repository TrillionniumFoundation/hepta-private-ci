"""Read saved identities and structural gates after ECHILD, without recomputation."""
import hashlib
import json

from actions_io import bounded_read, inventory, raw_json, put

CONTROL_CAP = 524288
HOST_RESERVE = 131072
STATIC_RESERVE = 2097152
ARTIFACT_CAP = 41943040


def require(value, code):
    if not value:
        raise ValueError(code)


def control_put(root, name, record):
    require(len(raw_json(record)) <= CONTROL_CAP, 'CONTROL_FILE_CAP')
    rows, total = inventory(root)
    require(len(rows) + 1 <= 160 and total + len(raw_json(record)) <= ARTIFACT_CAP,
            'CONTROL_INCLUSIVE_CAP')
    return put(root, name, record)


def validate_completed(root, run, scientific_exit_code):
    rows, total = inventory(root)
    actual = {row['path']: {k: row[k] for k in ('bytes', 'sha256')} for row in rows}
    expected = set(run['normal_science_paths'])
    require(set(actual) == expected and len(rows) == 66, 'EXACT_66_SCIENCE_FILES')
    require(total <= 33554432 and all(row['bytes'] <= 2097152 for row in rows), 'SCIENCE_BYTE_CAPS')

    def read(name):
        return json.loads(bounded_read(root / name))

    def saved_pin(name):
        return {'path': name, **actual[name]}

    def sealed(items, names):
        require(type(items) is list and len(items) == len(names), 'SEALED_COUNT')
        mapping = {}
        for row in items:
            require(row['path'] not in mapping, 'SEALED_DUPLICATE')
            mapping[row['path']] = {k: row[k] for k in ('bytes', 'sha256')}
        require(set(mapping) == names and all(actual[n] == p for n, p in mapping.items()),
                'SEALED_EXACT_NAMES_AND_BYTES')

    q = read('QUALIFICATION.json')
    status = q['status']
    scientific = status == 'PASS'
    require(q['schema'] == 'hepta.uniformization-qualification.result.v1'
            and status in ('PASS', 'INCONCLUSIVE') and q['scientific_passed'] is scientific
            and scientific_exit_code == (0 if scientific else 2), 'Q_STATUS_EXIT_CONSISTENCY')
    require(q['scope'] == 'FIXED_FINITE_AFFINE_CTMC_9P23R'
            and q['execution_permission'] == 'DENY_ALL', 'FIXED_SCOPE')
    counts = {'candidate_calls': 32, 'positive_returns': 9, 'expected_rejections': 23,
              'reference_calls': 9, 'reference_calls_on_rejections': 0,
              'candidate_positive_terms': 153, 'reference_operations': 171212,
              'reference_series_terms': 576, 'reference_tail_terms': 585}
    require(all(type(q[k]) is int and q[k] == value for k, value in counts.items()), 'EXACT_WORK_COUNTS')
    require(q['upper_error_required'] is True and q['changed_reference_degree'] is False,
            'UPPER_COVERAGE_WITHOUT_REFERENCE_RETRY')
    require(all(type(q[k]) is int and q[k] == 0 for k in
                ('native_calls', 'model_calls', 'nonlinear_root_calls', 'fd_calls',
                 'ad_calls', 'extra_exponential_calls')), 'ZERO_CALL_SCOPES')
    require(q['candidate_work_is_host_cpu_cost'] is False and q['physical_cost'] is None
            and q['natural_calibration'] is None and q['encoder_or_critic_qualified'] is False
            and q['full_failure_branch_coverage'] is False and q['preexpired_deadline_only'] is True
            and q['aggregate_memory_limit_verified'] is False, 'SCOPE_AND_NULL_FIELDS')
    positives = run['positive_ids']
    negative = run['negative_specs']
    cases = positives + [row[0] for row in negative]
    candidate_names = {'candidate/' + case + '.json' for case in cases}
    reference_names = {'reference/' + case + '.json' for case in positives}
    comparison_names = {'comparison/' + case + '.json' for case in positives}
    candidate_seal, reference_seal = read('CANDIDATE_SEAL.json'), read('REFERENCE_SEAL.json')
    sealed(candidate_seal['candidate_results'], candidate_names)
    sealed(reference_seal['reference_originals'], reference_names)
    sealed(reference_seal['comparisons'], comparison_names)
    require(candidate_seal['schema'] == 'hepta.uniformization-qualification.candidate-seal.v1'
            and candidate_seal['candidate_calls'] == 32 and candidate_seal['positive_returns'] == 9
            and candidate_seal['expected_rejections'] == 23 and candidate_seal['reference_calls'] == 0
            and candidate_seal['reference_implementation_imported'] is False
            and candidate_seal['source_unchanged'] is True
            and candidate_seal['module_identity_unchanged'] is True, 'CANDIDATE_SEAL_GATES')
    checks = candidate_seal['candidate_checks']
    require([r['case_id'] for r in checks] == cases and all(r['passed'] is True for r in checks),
            'THIRTY_TWO_SAVED_CANDIDATE_CHECKS')
    require(q['candidate_attempts'] == sum(r['attempts'] for r in checks), 'WORK_SUM_LINK')
    require(sum(r['completed_terms'] for r in checks[:9]) == 153, 'POSITIVE_TERMS_LINK')
    for index, case in enumerate(cases):
        original = read('candidate/' + case + '.json')
        require(original['schema'] == 'hepta.uniformization-qualification.candidate-original.v1'
                and original['case_id'] == case
                and original['input_sha256'] == actual['INPUT_CASES.json']['sha256'], 'CANDIDATE_ORIGINAL_LINK')
        if index < 9:
            require(original['outcome'] == 'RETURN' and original['expected_code'] is None,
                    'NINE_ORIGINAL_RETURNS')
            work = original['result']['work']
            require(original['operation_limit'] == 65536 and work['operation_limit'] == 65536
                    and 0 < work['attempts'] < 17000 and work['expired'] is False
                    and 0 <= work['elapsed_ns'] < 5000000000, 'POSITIVE_ORIGINAL_WORK')
        else:
            require(original['outcome'] == 'RAISE'
                    and original['expected_code'] == negative[index - 9][1]
                    and original['code'] == negative[index - 9][1]
                    and checks[index]['code'] == original['code'], 'TWENTY_THREE_EXACT_REJECTIONS')
            work = original['work']
            require(work['completed_terms'] == 0 and checks[index]['reference_calls'] == 0,
                    'REJECTIONS_HAVE_NO_TERMS_OR_REFERENCE')
            if case == 'R22_operation_budget':
                require(work['attempts'] == 2 and original['operation_limit'] == 1
                        and work['expired'] is False, 'R22_EXACT_LIMIT')
            elif case == 'R23_preexpired_deadline':
                require(work['attempts'] == 1 and original['deadline_ns'] == 0
                        and work['expired'] is True, 'R23_PREEXPIRED_ONLY')
            else:
                require(work['expired'] is False and work['attempts'] <= work['operation_limit'],
                        'ORDINARY_REJECTION_NOT_TIMEOUT')
        require(work['attempts'] == checks[index]['attempts']
                and work['completed_terms'] == checks[index]['completed_terms']
                and work['deadline_ns'] == original['deadline_ns']
                and work['operation_limit'] == original['operation_limit'], 'CANDIDATE_WORK_CROSSLINK')
    require(q['candidate_seal'] == saved_pin('CANDIDATE_SEAL.json')
            and q['reference_seal'] == saved_pin('REFERENCE_SEAL.json')
            and q['anchors'] == saved_pin('HAND_ANCHORS.json')
            and candidate_seal['inputs'] == saved_pin('INPUT_CASES.json')
            and reference_seal['candidate_seal'] == saved_pin('CANDIDATE_SEAL.json'), 'SEAL_AND_INPUT_LINKS')
    boundary = read('REFERENCE_IMPORT_BOUNDARY.json')
    require(boundary['candidate_seal'] == saved_pin('CANDIDATE_SEAL.json')
            and boundary['input_seal'] == saved_pin('INPUT_CASES.json')
            and boundary['candidate_calls_completed'] == 32 and boundary['reference_calls_so_far'] == 0
            and boundary['reference_implementation_absent'] is True
            and boundary['reference_receives_candidate_values'] is False
            and boundary['readback_monotonic_ns'] >= candidate_seal['sealed_monotonic_ns'],
            'REFERENCE_ONLY_AFTER_SEAL_READBACK')
    require(reference_seal['reference_calls'] == 9 and reference_seal['candidate_calls_total'] == 32
            and reference_seal['reference_operations'] == 171212
            and reference_seal['reference_series_terms'] == 576
            and reference_seal['reference_tail_terms'] == 585
            and reference_seal['source_and_inputs_unchanged'] is True, 'REFERENCE_SEAL_COUNTS')
    reference_checks = reference_seal['reference_checks']
    require([r['case_id'] for r in reference_checks] == positives
            and all(r['passed'] is True for r in reference_checks), 'NINE_REFERENCE_CHECKS')
    coverage = []
    for index, case in enumerate(positives):
        original = read('reference/' + case + '.json')
        comparison = read('comparison/' + case + '.json')
        require(original['schema'] == 'hepta.uniformization-qualification.reference-original.v1'
                and original['case_id'] == case and original['outcome'] == 'RETURN'
                and original['inputs'] == 'original fixture Q,D,h only'
                and original['candidate_seal_sha256'] == actual['CANDIDATE_SEAL.json']['sha256']
                and original['operation_limit'] == 76000, 'REFERENCE_ORIGINAL_LINK')
        work = original['result']['work']
        require(work['attempts'] == work['completed_operations']
                == run['reference_operations_per_positive'][index]
                == reference_checks[index]['attempts']
                and work['series_terms_completed'] == 64 and work['tail_terms_completed'] == 65
                and work['operation_limit'] == 76000 and work['expired'] is False
                and work['deadline_ns'] == original['deadline_ns']
                and 0 <= work['elapsed_ns'] < 5000000000, 'REFERENCE_ORIGINAL_WORK')
        require(comparison['schema'] == 'hepta.uniformization-qualification.comparison.v1'
                and comparison['case_id'] == case
                and comparison['candidate'] == saved_pin('candidate/' + case + '.json')
                and comparison['reference'] == saved_pin('reference/' + case + '.json'), 'COMPARISON_PIN_LINK')
        result = comparison['comparison']
        require(type(result['transition_upper_covered']) is bool
                and type(result['direction_upper_covered']) is bool, 'COVERAGE_BOOLEAN_FIELDS')
        expected_status = ('PASS' if result['transition_upper_covered']
                           and result['direction_upper_covered'] else 'INCONCLUSIVE')
        require(result['status'] == expected_status == reference_checks[index]['coverage_status']
                and result['used_intersection_as_coverage'] is False
                and result['reference_norm_tail_multiplied_by_states'] is False
                and result['additional_candidate_or_reference_calls'] == 0, 'ORIGINAL_UPPER_COVERAGE_GATE')
        coverage.append({'case_id': case, 'status': expected_status})
    require(q['case_coverage'] == coverage
            and scientific is all(r['status'] == 'PASS' for r in coverage), 'GLOBAL_STATUS_FROM_ORIGINAL_GATES')
    anchors = read('HAND_ANCHORS.json')
    require(anchors['passed'] is True and anchors['candidate_seal'] == saved_pin('CANDIDATE_SEAL.json')
            and anchors['reference_seal'] == saved_pin('REFERENCE_SEAL.json'), 'SAVED_ANCHOR_LINKS')

    raw_events = bounded_read(root / 'CALL_EVENTS.jsonl')
    event_lines = raw_events.splitlines(keepends=True)
    events = [json.loads(line) for line in event_lines]
    require(len(events) == 82 and all(line.endswith(b'\n') for line in event_lines), 'EIGHTY_TWO_COMPLETE_EVENTS')
    require([r['sequence'] for r in events] == list(range(82))
            and all(type(r['monotonic_ns']) is int for r in events)
            and [r['monotonic_ns'] for r in events] == sorted(r['monotonic_ns'] for r in events),
            'EVENT_SEQUENCE_AND_CLOCK')
    prefix = b''.join(event_lines[:64])
    require(candidate_seal['call_event_prefix'] == {'bytes': len(prefix), 'sha256': hashlib.sha256(prefix).hexdigest()},
            'EXACT_PRESEAL_EVENT_PREFIX')
    for index, case in enumerate(cases + positives):
        enter, leave = events[index * 2:index * 2 + 2]
        phase = 'candidate' if index < 32 else 'reference'
        outcome = 'RAISE' if 9 <= index < 32 else 'RETURN'
        require(enter['stage'] == leave['stage'] == phase and enter['case_id'] == leave['case_id'] == case
                and enter['event'] == 'ENTER' and leave['event'] == outcome
                and leave['result'] == saved_pin(phase + '/' + case + '.json'), 'EXACT_CALL_EVENT_PAIR')
    require(events[63]['monotonic_ns'] <= candidate_seal['sealed_monotonic_ns']
            <= boundary['readback_monotonic_ns'] <= events[64]['monotonic_ns'], 'SEAL_EVENT_ORDER')
    before, after = read('SOURCE_BEFORE.json'), read('SOURCE_AFTER.json')
    wanted = [{'path': name, **p} for name, p in sorted(run['source_originals'].items())]
    require(before['source_freeze_sha256'] == run['science_freeze']['sha256']
            and before['files'] == after['files'] == wanted and after['unchanged'] is True,
            'FIFTY_SOURCE_BEFORE_AFTER')
    for name in ('RESOURCE_BEFORE.json', 'RESOURCE_AFTER.json'):
        observed = read(name)
        require(observed['affinity'] == [run['selected_cpu']]
                and observed['rlimit_as'] == [536870912, 536870912]
                and observed['rlimit_fsize'] == [2097152, 2097152]
                and observed['aggregate_memory_limit_verified'] is False, 'ACTUAL_SCIENCE_RESOURCES')
    for name in ('MODULE_BINDINGS_CANDIDATE.json', 'MODULE_BINDINGS_REFERENCE.json'):
        modules = read(name)
        require(len({r['module'] for r in modules['modules']}) == len(modules['modules']), 'UNIQUE_MODULES')
        for row in modules['modules']:
            require(row['path'] in run['source_originals']
                    and row['sha256'] == run['source_originals'][row['path']]['sha256'], 'MODULE_SOURCE_LINK')
        if name == 'MODULE_BINDINGS_REFERENCE.json':
            require(modules['candidate_seal'] == saved_pin('CANDIDATE_SEAL.json'), 'REFERENCE_MODULE_SEAL')
    terminal, entry = read('TERMINAL_GATE.json'), read('ENTRY_RECEIPT.json')
    require(terminal['status_before_final_flush'] == entry['status_before_final_flush'] == status
            and terminal['candidate_calls'] == 32 and terminal['reference_calls'] == 9
            and terminal['persistent_expired'] is False and entry['primary_error'] is None
            and entry['scientific_passed_before_final_flush'] is scientific
            and entry['phase_ns_cap'] == 240000000000
            and terminal['phase_deadline_ns'] - terminal['phase_started_ns'] == 240000000000
            and all(0 <= row['observed_elapsed_ns'] < 240000000000 for row in (terminal, entry))
            and terminal['final_acceptance_requires_exit_zero'] is True
            and entry['final_acceptance_requires_exit_zero'] is True
            and terminal['requires_complete_manifest_and_no_failure_file'] is True, 'TERMINAL_CLOCK_AND_SCOPE')
    manifest = read('SCIENCE_MANIFEST.json')
    require(manifest['schema'] == 'hepta.uniformization-qualification.manifest.v1'
            and manifest['status_before_final_flush'] == status and manifest['inclusive_files'] == 66
            and manifest['inclusive_bytes'] == total
            and manifest['self_bytes'] == actual['SCIENCE_MANIFEST.json']['bytes']
            and manifest['self_sha256'] is None, 'INCLUSIVE_SCIENCE_MANIFEST')
    sealed(manifest['members'], expected - {'SCIENCE_MANIFEST.json'})
    return {'retention_validated': True, 'scientific_passed': scientific, 'status': status,
            'files': 66, 'bytes': total, 'candidate_calls': 32, 'reference_calls': 9,
            'candidate_attempts': q['candidate_attempts'], 'reference_operations': 171212,
            'qualification': saved_pin('QUALIFICATION.json'), 'case_coverage': coverage,
            'candidate_seal': saved_pin('CANDIDATE_SEAL.json'),
            'reference_seal': saved_pin('REFERENCE_SEAL.json'), 'call_events': 82,
            'numeric_recomputation': False, 'candidate_or_reference_imports': 0}


def retain_manifest(root, failure, scientific, quiescent, started, elapsed):
    rows, total = inventory(root)
    record = {'schema': 'hepta.uniformization41.artifact-manifest.v1',
              'files_excluding_self': rows, 'files_including_self': len(rows) + 1,
              'bytes_excluding_self': total, 'bytes_including_self': 0,
              'host_text_reserved_bytes': HOST_RESERVE, 'actual_host_text_requires_external_readback': True,
              'static_source_reserved_bytes': STATIC_RESERVE,
              'maximum_actual_bytes': 41943040, 'maximum_file_bytes': 2097152,
              'maximum_actual_files': 160, 'complete_tree_quiescent': quiescent,
              'maximum_retained_files_excluding_platform_logs': 160,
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
