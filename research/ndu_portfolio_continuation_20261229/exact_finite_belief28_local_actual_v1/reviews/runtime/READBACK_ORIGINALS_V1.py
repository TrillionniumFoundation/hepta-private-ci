"""Read original bytes and recorded gates only; never import candidate code."""
import hashlib
import json
from pathlib import Path
import stat

BASE = Path('/workspace/scratch/ca8ebade3ce1/runtime_compute')
T = BASE / 'belief28_local_transport_source_v1'
A = BASE / 'execution/belief28_actual_local_v1'
L = BASE / 'belief28_local_launch_record_v1'
OUT = Path(__file__).resolve().parent
CHECKS = []
READS = {}


def check(label, value):
    CHECKS.append({'check': label, 'passed': value is True})
    if value is not True:
        raise ValueError(label)


def read(path):
    path = Path(path)
    check('regular:' + str(path), stat.S_ISREG(path.lstat().st_mode))
    raw = path.read_bytes()
    pin = {'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()}
    if str(path) in READS:
        check('unchanged-repeated-read:' + str(path), READS[str(path)] == pin)
    READS[str(path)] = pin
    return raw


def value(path):
    return json.loads(read(path))


def match(path, pin):
    raw = read(path)
    check('exact:' + str(path), READS[str(path)] ==
          {key: pin[key] for key in ('bytes', 'sha256')})
    return raw


def listing(root):
    rows = {}
    for path in sorted(root.rglob('*')):
        mode = path.lstat().st_mode
        check('ordinary-entry:' + str(path), stat.S_ISDIR(mode) or stat.S_ISREG(mode))
        if stat.S_ISREG(mode):
            read(path)
            rows[path.relative_to(root).as_posix()] = READS[str(path)]
    return rows


def compare_manifest(root, name, rows, name_key):
    body = value(root / name)
    expected = {}
    for row in body['files_excluding_self']:
        relative = row[name_key]
        check('manifest-unique:' + str(root) + ':' + relative, relative not in expected)
        expected[relative] = {key: row[key] for key in ('bytes', 'sha256')}
    check('manifest-full-set:' + str(root),
          expected == {key: pin for key, pin in rows.items() if key != name})
    check('manifest-count:' + str(root), body['files_including_self'] == len(rows))
    check('manifest-bytes:' + str(root),
          body['bytes_including_self'] == sum(pin['bytes'] for pin in rows.values()))
    return body


def execute_readback():
    run = json.loads(match(T / 'LOCAL_RUN_V1.json', {
        'bytes': 28471, 'sha256': '01090563e6f5258db00aac4ca2ddbf8bb280a0439cc4f143cfde8e85d0719e6b'}))
    auth = json.loads(match(T / 'LOCAL_EXECUTION_AUTHORIZATION_V1.json', {
        'bytes': 1475, 'sha256': 'c683eb85b6e0479e462700da641c950eefc4f5cfbac5e098c8a94a0f4e385428'}))
    tool = value(L / 'EXEC_TOOL_STATUS_V1.json')
    check('authoritative-local-session', tool['session_id'] == 33543)
    check('authoritative-original-exit-zero', tool['terminal']['exit_code'] == 0)
    check('one-submission-no-retries', tool['scientific_submission_count'] == 1
          and tool['automatic_retries'] == 0)
    check('authorization-bound', auth['authorized'] is True and
          auth['run'] == READS[str(T / 'LOCAL_RUN_V1.json')])
    outer = value(A / 'LOCAL_OUTER_RECEIPT.json')
    check('outer-echild-before-inventory', outer['complete_tree_quiescent'] is True
          and outer['supervision']['complete_tree_quiescent'] is True
          and outer['supervision']['scientific_exit_code'] == 0
          and outer['supervision']['passed'] is True)
    rows = listing(A)
    check('all-128-files', len(rows) == 128)
    check('each-file-cap', all(pin['bytes'] <= 2097152 for pin in rows.values()))
    outer = compare_manifest(A, 'LOCAL_OUTER_RECEIPT.json', rows, 'path')
    inner_rows = {name.removeprefix('results/'): pin for name, pin in rows.items()
                  if name.startswith('results/')}
    delivery = compare_manifest(A / 'results', 'DELIVERY_MANIFEST.json', inner_rows, 'path')
    science_rows = {name.removeprefix('results/science/'): pin for name, pin in rows.items()
                    if name.startswith('results/science/')}
    science_manifest = compare_manifest(A / 'results/science', 'ARTIFACT_MANIFEST.json',
                                        science_rows, 'relative_path')
    check('normal-literal-science-set', set(science_rows) == set(run['science_success_paths']))
    check('normal-111-science-and-125-inner', len(science_rows) == 111 and len(inner_rows) == 125)
    stdout = read(L / 'HOST_STDOUT.log')
    stderr = read(L / 'HOST_STDERR.log')
    host = json.loads(stdout)
    total = sum(pin['bytes'] for pin in rows.values())
    check('host-stream-cap', len(stdout) + len(stderr) <= 131072)
    check('artifact-reserved-cap', total <= run['outer_artifact_bytes_limit'])
    check('inclusive-cap', total + len(stdout) + len(stderr) <= 33554432)
    check('host-summary-final-before-exit', host['passed_before_final_exit'] is True
          and host['complete_tree_quiescent'] is True and host['elapsed_seconds'] < 120)
    match(A / 'LOCAL_OUTER_RECEIPT.json', host['outer_receipt'])
    receipt = value(A / 'results/RUN_RECEIPT.json')
    supervision = value(A / 'results/SUPERVISOR_RECEIPT.json')
    q = value(A / 'results/science/QUALIFICATION.json')
    terminal = value(A / 'results/science/TERMINAL_GATE.json')
    check('science-echild-exit-zero', supervision['complete_tree_quiescent'] is True
          and supervision['scientific_exit_code'] == 0 and supervision['passed'] is True)
    check('metadata-echild-exit-zero', receipt['metadata_freezer']['complete_tree_quiescent'] is True
          and receipt['metadata_freezer']['supervision']['scientific_exit_code'] == 0
          and receipt['metadata_freezer']['scientific_calls'] == 0)
    check('local-run-scientific-launch', receipt['scientific_launch_attempted'] is True
          and receipt['scientific_process_created'] is True and receipt['scientific_passed'] is True)
    check('reported-gates-and-no-primary', q['passed'] is True and q['primary'] is None
          and terminal['passed'] is True and terminal['primary'] is None
          and receipt['primary'] is None and outer['primary'] is None
          and delivery['primary'] is None)
    match(A / 'results/science/QUALIFICATION.json', terminal['qualification'])
    check('persistent-deadlines', q['deadline_expired'] is False
          and terminal['deadline_expired'] is False
          and receipt['combined_metadata_science_tree_seconds'] < 90)
    result = q['result']
    expected = {'case_count': 28, 'update_calls': 28, 'functional_or_contract_results': 8,
                'expected_rejections': 20, 'independent_integer_cases': 8,
                'model_calls': 0, 'native_calls': 0, 'numerical_root_calls': 0, 'weight_updates': 0}
    for key, number in expected.items():
        check('fixed-reported-count:' + key, result[key] == number)
    ids = [f'P{i:02}' for i in range(1, 9)] + [f'R{i:02}' for i in range(1, 21)]
    check('28-case-records', [row['case_id'] for row in result['case_checks']] == ids)
    check('all-case-statuses', all(row['passed'] is True for row in result['case_checks']))
    check('work-record-crosslink', q['work_at_end'] == result['qualification_work'])
    check('no-natural-claims', result['calibration_coverage'] is None
          and result['natural_kernel_error'] is None and result['physical_cost'] is None
          and result['actual_encoder_connected'] is False)
    check('resource-as-and-affinity', q['environment']['as_actual'] == [268435456, 268435456]
          and q['environment']['affinity_actual'] == [0]
          and outer['environment']['rlimit_fsize'] == [2097152, 2097152])
    check('aggregate-unknown', q['environment']['aggregate_cgroup_memory_verified'] is False
          and q['environment']['aggregate_cgroup_memory_bytes'] is None
          and outer['aggregate_cgroup_memory_verified'] is False)
    S = Path(run['science']['source_root'])
    for row in run['metadata_stage']['files']:
        match(S / row['relative_path'], row)
    check('43-source-before-after', q['source_before'] == q['source_after']
          and outer['source_before'] == outer['source_after'])
    check('10-transport-before-after', outer['transport_before'] == outer['transport_after'])
    for name, pin in run['transport_files'].items():
        match(T / name, pin)
    for row in run['prerequisite_files']:
        match(row['path'], row)
    for name, pin in receipt['original_metadata_after'].items():
        match(S / name, pin)
        match(A / 'results/metadata' / name, pin)
        check('metadata-before-after:' + name,
              receipt['metadata_freezer']['generated_originals_before_science'][name] == pin)
    freeze = value(T / 'SOURCE_FREEZE_V1.json')
    for row in freeze['files']:
        match(T / row['path'], row)
    author = value(A / 'results/metadata/AUTHOR_STATIC_REVIEW_V2.json')
    check('actual-freezer-43-25-1-zero-science', author['source_files'] == 43
          and author['ast_files'] == 25 and author['update_call_sites'] == 1
          and author['update_calls'] == 0 and author['candidate_imports'] == 0)
    before = dict(READS)
    for path, pin in before.items():
        match(path, pin)
    return {'schema': 'hepta.belief28.actual-original-readback.v1',
            'status': 'PASS_READONLY_ORIGINAL_IDENTITY_AND_RECORDED_GATES',
            'reader_imported_science': False, 'new_scientific_calls': 0,
            'scientific_independent_numerical_review_performed': False,
            'request_id': run['request_id'], 'authoritative_session': tool,
            'actual_root': str(A), 'output_originals': rows,
            'all_read_originals': READS, 'checks': CHECKS,
            'checks_passed': len(CHECKS),
            'capacity': {'artifact_files': len(rows), 'artifact_bytes': total,
                         'host_stdout_bytes': len(stdout), 'host_stderr_bytes': len(stderr),
                         'inclusive_output_bytes': total + len(stdout) + len(stderr),
                         'maximum_file_bytes': max(pin['bytes'] for pin in rows.values()),
                         'independent_readback_files_are_post_execution_audit': True},
            'observed_counts': expected, 'reported_work': q['work_at_end'],
            'timing': {'outer_report_seconds': host['elapsed_seconds'],
                       'combined_metadata_science_tree_seconds': receipt['combined_metadata_science_tree_seconds'],
                       'science_supervision_seconds': supervision['scientific_seconds']},
            'scope': 'Exact finite synthetic joint-model qualification only; no natural calibration or cost claim',
            'aggregate_memory_verified': False}


if __name__ == '__main__':
    try:
        report = execute_readback()
    except BaseException as error:
        report = {'schema': 'hepta.belief28.actual-original-readback-failed.v1',
                  'error_type': type(error).__name__, 'error': str(error),
                  'checks': CHECKS, 'all_read_originals': READS,
                  'scientific_execution_repeated': False}
        raw = (json.dumps(report, sort_keys=True, indent=2) + '\n').encode()
        with (OUT / 'READBACK_FAILED_V1.json').open('xb') as file:
            file.write(raw)
        raise
    raw = (json.dumps(report, sort_keys=True, indent=2) + '\n').encode()
    target = OUT / 'ACTUAL_ORIGINAL_READBACK_V1.json'
    with target.open('xb') as file:
        file.write(raw)
    print(json.dumps({'path': str(target), 'bytes': len(raw),
                      'sha256': hashlib.sha256(raw).hexdigest(),
                      'checks_passed': report['checks_passed'], 'capacity': report['capacity']}, sort_keys=True))
