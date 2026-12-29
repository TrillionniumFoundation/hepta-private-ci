"""Saved-word/control/source audit; never imports a candidate or launches a child."""
import ast
import hashlib
import json
from pathlib import Path
import zipfile

BASE = Path(__file__).resolve().parent
OUT = BASE / 'actual_v2r2'
ORIGINALS = OUT / 'originals'
REMOTE = '/home/qian-qi/work/ndu-numeric-dispatch-profile-29c21622-20261226-v2/'
CHECKS = []

def parse(raw):
    def pairs(xs):
        d = {}
        for k, v in xs:
            if k in d:
                raise ValueError('Duplicate JSON key: ' + k)
            d[k] = v
        return d
    return json.loads(raw, object_pairs_hook=pairs,
                      parse_constant=lambda x: (_ for _ in ()).throw(ValueError(x)))

def ref(raw):
    return {'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()}

def check(name, passed, evidence=None):
    row = {'name': name, 'passed': bool(passed)}
    if evidence is not None:
        row['evidence'] = evidence
    CHECKS.append(row)
    if not passed:
        raise ValueError(name)

def read(name):
    return parse((ORIGINALS / name).read_bytes())

def put(name, raw):
    p = OUT / name
    p.parent.mkdir(parents=True, exist_ok=True)
    if p.exists():
        if p.read_bytes() != raw:
            raise ValueError('Immutable audit output already differs: ' + name)
    else:
        with p.open('xb') as f:
            f.write(raw)
    check('local readback ' + name, p.read_bytes() == raw)
    return {'path': str(p), **ref(raw)}

def json_put(name, value):
    return put(name, (json.dumps(value, sort_keys=True, separators=(',', ':'), ensure_ascii=False) + '\n').encode())

def tool_value(name):
    value = parse((BASE / 'artifacts' / name).read_bytes())
    if value.get('status') == 'fulfilled':
        value = value['value']
    check('tool success ' + name, value.get('isError') is not True)
    texts = [c['text'] for c in value['content'] if c['type'] == 'text']
    check('one tool text ' + name, len(texts) == 1)
    return parse(texts[0])

index = parse((OUT / 'ORIGINALS_INDEX.json').read_bytes())
added = tool_value('R2_PURE_AND_CHILD_ORIGINALS_TOOL.original.json')
check('fourteen complete child/pure originals', len(added['files']) == 14 and not added['truncated'])
for item in added['files']:
    raw = item['text'].encode()
    check('whole returned child original ' + item['path'], item['eof'] is True and
          ref(raw) == {'bytes': item['size'], 'sha256': item['sha256']} and item['path'].startswith(REMOTE))
    rel = item['path'][len(REMOTE):]
    record = put('originals/' + rel, raw)
    index['files'][rel] = {'local_path': record['path'], 'remote_path': item['path'],
                           'bytes': record['bytes'], 'sha256': record['sha256'],
                           'version': item['version'],
                           'tool_original': str(BASE / 'artifacts/R2_PURE_AND_CHILD_ORIGINALS_TOOL.original.json')}
json_put('ORIGINALS_INDEX.complete.json', index)
for name, r in index['files'].items():
    check('local retained exact original ' + name,
          ref(Path(r['local_path']).read_bytes()) == {k: r[k] for k in ('bytes', 'sha256')})

for dirname, expected in [('qualification_first_failed', ('failed', 1)), ('qualification_v2r2', ('succeeded', 0))]:
    p = OUT / 'normal' / dirname
    s, l = (parse((p / name).read_bytes()) for name in ('STATUS.original.json', 'LOGS.original.json'))
    check('normal terminal ' + dirname, (s['state'], s['exit_code']) == expected and
          s['output_complete'] and s['output_durable'] and s['terminal_publication_confirmed'] and
          not s['automatic_retry'] and not s['cancelled'] and not s['timed_out'] and s['job_id'] == l['job_id'])
    for stream in ('stdout', 'stderr'):
        x = l[stream]
        raw = bytes.fromhex(x['bytes_hex'])
        check('normal full original ' + dirname + '/' + stream,
              x['offset'] == 0 and x['eof'] and x['next_offset'] == x['size'] == len(raw) and
              s['log_bytes'][stream] == {'seen': len(raw), 'stored': len(raw)} and
              s['log_synced'][stream] and not s['log_truncated'][stream] and s['log_errors'][stream] is None and
              (p / (stream + '.original')).read_bytes() == raw and raw.decode() == x['text'])

old = read('runtime_identity_qualification_v1/RESULT.json')
check('first preparation remains FAILED', old['passed'] is False and old['result'] is None and
      old['scientific_calls'] == 0 and not old['finalization_errors'] and
      old['error']['message'] == 'Retained command failed: ACTUAL_N2_VALIDATE_ONLY')
failed_validation = read('artifact_validation_v2/OUTER_RESULT.json')
check('old preexec failure preserved', failed_validation['passed'] is False and
      failed_validation['execute'] is False and failed_validation['error']['type'] == 'SubprocessError' and
      failed_validation['error']['message'] == 'Exception occurred in preexec_fn.')

q = 'runtime_identity_qualification_v1/'
cases = read(q + 'ENVIRONMENT_CASES_RESULT.json')
check('four actual pure cases', cases['attempted'] == 4 and cases['accepted'] == 1 and cases['rejected'] == 3 and
      cases['processes_started'] == 0 and cases['passed'] and all(r['passed'] for r in cases['cases']))
job = '1a2b5f2e2f9-d253-3a15d'
for name, value, accepted in [('actual_parent', job, True), ('missing', None, False), ('empty', '', False), ('malformed', 'not-a-normal-id', False)]:
    request = read(q + 'cases/' + name + '.request.json')
    response = read(q + 'cases/' + name + '.return.json')
    check('pure request ' + name, request == {'input': value, 'expected_accept': accepted, 'synthetic_rejection': not accepted})
    if accepted:
        expected = {'PATH': '/usr/bin:/bin', 'PYTHONNOUSERSITE': '1', 'PYTHONDONTWRITEBYTECODE': '1',
                    'HEPTA_RUNTIME_JOB_ID': job, 'OMP_NUM_THREADS': '1', 'OPENBLAS_NUM_THREADS': '1',
                    'MKL_NUM_THREADS': '1', 'NUMEXPR_NUM_THREADS': '1'}
        check('pure response ' + name, response == {'result': expected, 'error': None})
    else:
        check('pure response ' + name, response == {'result': None, 'error': {
            'type': 'ValueError', 'message': 'Original normal runtime job identity required'}})

chain = read(q + 'NORMAL_PARENT_CHAIN_RESULT.json')
child = chain['child_output'][len(REMOTE):] + '/science/'
observed = read(child + 'RUNTIME_PARENT.original.json')
check('actual normal Rust Python identity equality', chain['passed'] and chain['normal_parent'] == job and
      chain['rust_parent'] == job and chain['python_child'] == observed and observed['job_id'] == job and
      (ORIGINALS / (q + 'worker_test_runs/NORMAL_PARENT_ID_RUST.original.txt')).read_bytes() == job.encode() and
      read(q + 'worker_test_runs/NORMAL_PARENT_ID_CHILD.original.json') == observed)
check('identity provenance not authority', observed['authority'] == 'DENY_ALL' and observed['provenance_only'] is True)
body, process = read(child + 'BODY_RETURN.original.json'), read(child + 'PROCESS.json')
check('one actual inspect only', body['scope'] == 'transport/artifact integration only' and
      body['scientific_entry_imported'] is False and all(body[k] == 0 for k in
      ('model_calls', 'native_calls', 'codec_calls', 'fd_calls', 'target_reads')) and
      process['body_returned'] and process['mode'] == 'inspect' and process['failures'] == [] and
      chain['registered_worker_inspections'] == 1 and chain['old17_tests_replayed'] == 0)
cargo = read(q + 'CARGO_IDENTITY_TEST.PROCESS.json')
check('actual Cargo single exact test succeeded', cargo['exit_code'] == 0 and cargo['error'] is None and
      '--offline' in cargo['argv'] and '--locked' in cargo['argv'] and '--exact' in cargo['argv'] and
      'normal_runtime_identity_crosses_registered_worker_env_clear' in cargo['argv'])
for stream in ('stdout', 'stderr'):
    check('Cargo original ' + stream, ref((ORIGINALS / (q + 'CARGO_IDENTITY_TEST.' + stream + '.original')).read_bytes()) ==
          {k: cargo[stream][k] for k in ('bytes', 'sha256')})
check('one passed seventeen filtered not replayed',
      b'test result: ok. 1 passed; 0 failed; 0 ignored; 0 measured; 17 filtered out;' in
      (ORIGINALS / (q + 'CARGO_IDENTITY_TEST.stdout.original')).read_bytes())

r2 = read('runtime_identity_qualification_v2r2/RESULT.json')
result = r2['result']
check('v2r2 completed successfully', r2['passed'] is True and r2['error'] is None and not r2['finalization_errors'] and
      r2['no_automatic_retry'] and r2['original_preparation_failed_status_preserved'] and r2['scientific_calls'] == 0)
check('inherited exact four plus one separate from new', result['pure_cases'] == 4 and result['rust_tests_passed'] == 1 and
      result['new_pure_cases'] == 0 and result['new_rust_tests'] == 0 and
      result['registered_worker_inspections_new'] == 0 and result['old17_tests_replayed'] == 0 and
      result['propagation_test_normal_job_id'] == job and result['normal_parent_job_id'] == '1a2b5f87867-d253-3a27b')
check('zero scientific calls', result['model_native_codec_FD_VJP_target_calls'] == 0 and
      result['scientific_dispatches'] == 0 and result['scientific_authorization'] is False and
      result['real_main_types'] is True and result['stub_types'] is False)
limits = read('runtime_identity_qualification_v2r2/LIMIT_COMPATIBILITY.json')
check('parent child hard CPU compatible', limits['actual_parent_RLIMIT_CPU'] == [260, 260] and
      limits['validation_child_RLIMIT_CPU'] == [60, 60] and limits['production_budget_changed'] is False and
      limits['scientific_child_RLIMIT_CPU_unchanged_not_executed'] == [60, 450])
actual = read('artifact_validation_v2r2/ACTUAL_RETURN.json')
check('actual N2 artifact-only return', actual['passed'] and actual['native_intent_validated'] and
      actual['execution_authorized'] is False and actual['authority'] == 'DENY_ALL' and
      actual['new_python_child_calls'] == actual['new_scientific_calls'] == 0 and
      actual['actual_body_summary'] == {'bytes': 6780109, 'leaf_words': 84, 'tensor_words': 835449,
          'unique_artifacts': 36, 'retained_leaf_origin': '8249335e124deb54bf3567c8ee1d47ded8e83297c4ff1d9bb4fa03d1fe6faa29'})
check('original Rust JSON returned before projection', read('artifact_validation_v2r2/dispatch/VALIDATE_ONLY_RESULT.json') == actual)
check('validation process exit zero', read('artifact_validation_v2r2/DISPATCH_PROCESS.json')['exit_code'] == 0 and
      result['actual_N2_validate_only']['exit_code'] == 0 and result['actual_N2_validate_only']['error'] is None)
check('validate-only outer has actual job', read('artifact_validation_v2r2/RUNTIME_PARENT.original.json')['job_id'] == result['normal_parent_job_id'])

def verify_sources(root, files, tag):
    for name, wanted in files.items():
        check(tag + ' exact source ' + name, ref((root / name).read_bytes()) == {k: wanted[k] for k in ('bytes', 'sha256')})

wm = parse((BASE / 'worker_v5/SOURCE_MANIFEST.json').read_bytes())
workers = {r['path']: {k: r[k] for k in ('bytes', 'sha256')} for r in wm['members']}
hm = parse((BASE / 'r2/host_profile_v2r2/SOURCE_MANIFEST.json').read_bytes())['files']
prep = parse((BASE / 'r2/PREPARATION_MANIFEST.json').read_bytes())['files']
verify_sources(BASE / 'worker_v5', workers, 'V5')
verify_sources(BASE / 'r2/host_profile_v2r2', hm, 'host V2r2')
verify_sources(BASE / 'r2', prep, 'preparation V2r2')
check('exact worker sourceafter', read('artifact_validation_v2r2/WORKER_SOURCE_AFTER.json') == {'files': workers, 'unchanged': True})
check('exact host sourceafter', read('artifact_validation_v2r2/SOURCE_AFTER.json') == {'files': hm, 'unchanged': True})
check('exact R2 sources before after', read('runtime_identity_qualification_v2r2/SOURCE_BEFORE.json') == prep and
      read('runtime_identity_qualification_v2r2/SOURCE_AFTER.json') == {'files': prep, 'unchanged': True})
oldprep = parse((BASE / 'PREPARATION_MANIFEST.json').read_bytes())['files']
check('old 238 sourceafter unchanged', read(q + 'SOURCE_AFTER.json') == {'files': oldprep, 'unchanged': True} and len(oldprep) == 238)
oldwm = parse((BASE / 'provenance/WORKER_V4_SOURCE_MANIFEST.original.json').read_bytes())
oldworkers = {r['path']: {k: r[k] for k in ('bytes', 'sha256')} for r in oldwm['members']}
changed = sorted(k for k in workers if workers[k] != oldworkers.get(k))
check('only two worker member changes', set(workers) == set(oldworkers) and changed == ['python/worker_driver.py', 'rust/tests/worker_integration.rs'])
check('all 136 science and 57 real-main payloads unchanged',
      len([k for k in workers if k.startswith('vendor_science/')]) == 136 and
      len([k for k in workers if k.startswith('pinned_main/')]) == 57 and
      all(workers[k] == oldworkers[k] for k in workers if k.startswith(('vendor_science/', 'pinned_main/'))))

def fn_ast(path):
    return {n.name: ast.dump(n, include_attributes=False) for n in ast.parse(path.read_bytes()).body if isinstance(n, ast.FunctionDef)}
first = fn_ast(BASE / 'host_profile_v2/run_dispatch.py')
final = fn_ast(BASE / 'r2/host_profile_v2r2/run_dispatch.py')
check('tested production environment and CPU unchanged', all(first[n] == final[n] for n in ('dispatch_environment', 'child_limits')))
check('114 plus four AST only recorded', len(read(q + 'STATIC_RESULT.json')['ast_compile_only']) == 114 and
      read(q + 'STATIC_RESULT.json')['candidate_imports'] == 0 and
      len(read('runtime_identity_qualification_v2r2/STATIC_RESULT.json')['AST_only']) == 4 and
      read('runtime_identity_qualification_v2r2/STATIC_RESULT.json')['candidate_imports'] == 0)

archives = []
for tool_name, receipt, count in [
    ('ORIGINAL_PREPARATION_ZIP_FILE_INFO_TOOL.original.json',
     parse((OUT / 'normal/qualification_first_failed/stdout.original').read_bytes())['archive'], 441),
    ('R2_PREPARATION_ZIP_FILE_INFO_TOOL.original.json', read('R2_PREPARATION_ARCHIVE_RECEIPT.json'), 119),
    ('R2_VALIDATION_ZIP_FILE_INFO_TOOL.original.json', read('artifact_validation_v2r2/ARCHIVE_RECEIPT.json'), 73),
]:
    info = tool_value(tool_name)
    check('independent full ZIP identity ' + str(count),
          all(info[k] == receipt[k] for k in ('path', 'sha256')) and info['size'] == receipt['bytes'] and
          receipt['members'] == count and receipt['full_SHA_CRC_EOF'] and info['metadata']['link_count'] == 1)
    archives.append({'path': receipt['path'], 'bytes': receipt['bytes'], 'sha256': receipt['sha256'],
                     'members': count, 'operator_full_SHA_CRC_EOF': True,
                     'independent_whole_file_SHA': True, 'locally_downloaded': False,
                     'info_tool': str(BASE / 'artifacts' / tool_name)})

manifest = read('R2_PREPARATION_FILE_MANIFEST.json')['members']
check('R2 archive manifest 118 plus self', len(manifest) == 118 and len({x['name'] for x in manifest}) == 118 and all(x['nlink'] == 1 for x in manifest))
for row in manifest:
    name = row['name']
    actual_path = None
    if name.startswith('source/'):
        actual_path = BASE / 'r2' / name[len('source/'):]
    elif name.startswith('run/'):
        actual_path = ORIGINALS / 'runtime_identity_qualification_v2r2' / name[len('run/'):]
    elif name.startswith('artifact_validation_v2r2/'):
        actual_path = ORIGINALS / name
    if actual_path is not None and actual_path.exists():
        check('downloaded original matches archive index ' + name,
              ref(actual_path.read_bytes()) == {k: row[k] for k in ('bytes', 'sha256')})
for name in ('SOURCE_PREPARATION.zip', 'SOURCE_PREPARATION_v2r2.zip'):
    with zipfile.ZipFile(BASE / name) as z:
        check('local complete frozen source ZIP ' + name, z.testzip() is None and len(z.namelist()) == len(set(z.namelist())))
        for n in z.namelist():
            root = BASE if name == 'SOURCE_PREPARATION.zip' else BASE / 'r2'
            check('source ZIP exact ' + name + '/' + n, z.read(n) == (root / n).read_bytes())

summary = {'schema': 'ndu.normal-parent-repair.saved-review.v2r2', 'passed': True,
           'scope': 'Previously returned originals and AST only; no qualification/model/native/FD/VJP replay.',
           'new_science_executions': 0, 'new_candidate_imports': 0,
           'original_scientific_v1_failed_preserved': '1a2b5e7d892-d253-39ed2',
           'original_preparation_failed_preserved': job,
           'actual_qualification_job': result['normal_parent_job_id'],
           'inherited_actual_pure_cases': 4, 'inherited_actual_Rust_tests': 1,
           'new_pure_cases_in_v2r2': 0, 'new_Rust_tests_in_v2r2': 0, 'new_N2_artifact_only_validation': 1,
           'actual_N2_input_summary': actual['actual_body_summary'],
           'worker_manifest': ref((BASE / 'worker_v5/SOURCE_MANIFEST.json').read_bytes()),
           'host_manifest': ref((BASE / 'r2/host_profile_v2r2/SOURCE_MANIFEST.json').read_bytes()),
           'worker_changed_members': changed, 'archives': archives,
           'timing': {'first_compile_and_one_test': cargo,
                      'new_artifact_validation': result['actual_N2_validate_only'],
                      'new_qualification_wall_before_archive': r2['wall_seconds']},
           'claim_limit': 'Environment propagation and artifact admission passed; corrected scientific NDU dispatch is unexecuted.',
           'checks_count': len(CHECKS), 'all_checks_passed': all(x['passed'] for x in CHECKS)}
json_put('SAVED_ACTUAL_CHECKS.json', CHECKS)
record = json_put('SAVED_ACTUAL_REVIEW.json', summary)
print(json.dumps(record))
