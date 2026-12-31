"""After ECHILD, check saved JSON identities and gates without numerical recomputation."""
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


def validate_success(root, run):
    rows, total = inventory(root)
    actual = {row['path']: {'bytes': row['bytes'], 'sha256': row['sha256']} for row in rows}
    expected = set(run['normal_science_paths'])
    require(set(actual) == expected and len(rows) == 134, 'EXACT_134_SCIENCE_FILES')
    require(total <= 33554432, 'SCIENCE_32_MIB')

    def read(name):
        return json.loads(bounded_read(root / name))

    def expected_pin(name):
        return {'path': name, **actual[name]}

    def sealed(rows, names):
        require(type(rows) is list and len(rows) == len(names), 'SEALED_COUNT')
        mapping = {}
        for row in rows:
            require(row['path'] not in mapping, 'SEALED_DUPLICATE')
            mapping[row['path']] = {'bytes': row['bytes'], 'sha256': row['sha256']}
        require(set(mapping) == names, 'SEALED_EXACT_NAMES')
        require(all(actual[name] == value for name, value in mapping.items()), 'SEALED_EXACT_BYTES')

    q, terminal = read('QUALIFICATION.json'), read('TERMINAL_GATE.json')
    require(q['schema'] == 'hepta.trainable-critic-qualification.v1'
            and q['passed'] is True and q['status'] == 'PASSED_FIXED_32_CASES', 'Q_PASS')
    require(terminal['schema'] == 'hepta.trainable-critic-qualification.terminal-gate.v1'
            and terminal['passed'] is True and terminal['qualification_passed'] is True
            and terminal['expected_final_file_count'] == 134, 'TERMINAL_PASS')
    sealed(terminal['files_before_this_record'], expected - {'TERMINAL_GATE.json'})
    positives = run['positive_ids']
    cases = positives + [row[0] for row in run['negative_specs']]
    require(q['candidate_calls_attempted'] == 32 and q['reference_calls_attempted'] == 10,
            'EXACT_CALL_COUNTS')
    require([row['id'] for row in q['candidate_cases']] == cases
            and [row['id'] for row in q['reference_cases']] == positives, 'EXACT_CASE_ORDER')
    require(all(row['passed'] is True for row in q['candidate_cases'] + q['reference_cases']),
            'ALL_ORIGINAL_CASE_GATES')
    require([row['outcome'] for row in q['candidate_cases']] == ['RETURNED'] * 10 + ['RAISED'] * 22,
            'TEN_RETURNS_TWENTY_TWO_REJECTIONS')
    gates = {'candidate_32', 'positive_10', 'rejected_22', 'reference_10',
             'all_candidate_checks', 'all_reference_checks', 'source_unchanged',
             'modules_unchanged', 'candidate_before_reference', 'scope_deny_all'}
    require(set(q['gates']) == gates and all(v is True for v in q['gates'].values()), 'ALL_TEN_GATES')
    require(q['source_before_after_same'] is True and q['module_before_after_same'] is True
            and q['candidate_before_reference'] is True, 'SOURCE_MODULE_ORDER_GATES')
    require(q['execution_authority'] == 'DENY_ALL' and terminal['execution_authority'] == 'DENY_ALL'
            and q['full_host_cost'] is None and q['physical_calibration'] is None, 'SCOPE_NULLS')
    zeros = {'ndu_roots', 'sqrt', 'decimal', 'finite_differences', 'autograd', 'models', 'media', 'sampling'}
    require(set(q['zero_call_scope']) == zeros and all(type(v) is int and v == 0
            for v in q['zero_call_scope'].values()), 'ZERO_SCOPE')
    for field, cap in [('candidate_work_attempts', 131072), ('reference_arithmetic_steps', 10970)]:
        require(type(q[field]) is int and 0 <= q[field] <= cap, 'LOGICAL_WORK_BOUNDS')
    require(q['reference_arithmetic_steps'] == 10970, 'EXACT_REFERENCE_WORK')
    for resource in (q['resources_before'], q['resources_after']):
        require(resource['affinity'] == [run['selected_cpu']]
                and resource['address_space'] == [536870912, 536870912]
                and resource['file_size'] == [2097152, 2097152]
                and resource['aggregate_cgroup_limit'] is None, 'OBSERVED_SCIENCE_RESOURCES')
    case_seal, reference_seal = read('CASE_SEAL.json'), read('REFERENCE_SEAL.json')
    candidate_names = {'SOURCE_BEFORE.json'} | {name for name in expected if name.startswith('cases/')
                                                              or name.startswith('partial/candidate_')}
    reference_names = {name for name in expected if name.startswith('reference/')
                            or name.startswith('partial/reference_')} | {'REFERENCE_MODULE.json'}
    require(len(candidate_names) == 97 and len(reference_names) == 31, 'PHASE_SEAL_COUNTS')
    sealed(case_seal['files'], candidate_names)
    sealed(reference_seal['files'], reference_names)
    require(q['candidate_seal'] == expected_pin('CASE_SEAL.json')
            and q['reference_seal'] == expected_pin('REFERENCE_SEAL.json')
            and reference_seal['candidate_seal'] == expected_pin('CASE_SEAL.json'), 'SEAL_LINKS')
    module = read('REFERENCE_MODULE.json')
    require(module['candidate_seal'] == expected_pin('CASE_SEAL.json'), 'REFERENCE_SEAL_LINK')
    order = [module[k] for k in ('candidate_seal_completed_ns', 'reference_import_started_ns',
                                 'reference_import_completed_ns')]
    require(all(type(v) is int for v in order) and order == sorted(order), 'REFERENCE_IMPORT_ORDER')
    for phase in (q['phase_before_final_output'], terminal['phase']):
        require(phase['expired'] is False and 0 <= phase['elapsed_ns'] < 240000000000, 'SCIENCE_PHASE_CLOCK')
    return {'passed': True, 'files': len(rows), 'bytes': total,
            'qualification': expected_pin('QUALIFICATION.json'),
            'terminal': expected_pin('TERMINAL_GATE.json'), 'candidate_calls': 32,
            'reference_calls': 10, 'candidate_work_attempts': q['candidate_work_attempts'],
            'reference_arithmetic_steps': q['reference_arithmetic_steps'],
            'candidate_seal': expected_pin('CASE_SEAL.json'), 'reference_seal': expected_pin('REFERENCE_SEAL.json'),
            'numeric_recomputation': False, 'candidate_or_reference_imports': 0}


def retain_manifest(root, failure, scientific, quiescent, started, elapsed):
    rows, total = inventory(root)
    record = {'schema': 'hepta.trainable42.artifact-manifest.v1',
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
