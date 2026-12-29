"""Read only already-public source/normal metadata; never import the candidate.

This is an evidence snapshot, not G/R admission and not target authority.
It opens no model, array, media, target, or scientific journal payload.
"""
from pathlib import Path
from fractions import Fraction
import ast
import hashlib
import json
import os
import traceback
import zipfile

HERE = Path(__file__).resolve().parent
EXTERNAL = Path('/workspace/scratch/93254713cb3c')
PACKAGE = EXTERNAL / 'runtime_audit/public_new7_frozen_v1'
HELPER = EXTERNAL / 'new7_score_helper'
ARCHIVES = EXTERNAL / 'runtime_audit/public_full_runtime_sources_v1'
ROOT_NORMAL = Path('/workspace/scratch/29c21622cfa1/root_old7_normal_v1')
PRIOR = Path('/workspace/scratch/29c21622cfa1/repo_audit_n7_existing_gr_actual_v1')
SOURCE_SHA = '1c91743e3f48fd4961534c294fa283623c66abc8e0aa4207be7b9c050af0dcf0'
DEP_SHA = 'd9c3b7c7071398c870b1cf8c90916287e7274c9b516f395dd1562194d285956c'
SCORE_SHA = 'aafa94ee6aa07f2a31286500083c74d4714542e116455c4fb88e2979f9ab6cbd'
REG_SHA = '86642ae7f35d86757553a593f8dd15680520d959af77c787dee5b956c52f1655'
EPISODES = ['P17_01', 'P17_02', 'P17_03', 'P17_04', 'P37_101', 'P37_102', 'P37_103']
PARTICIPANTS = ['P17'] * 4 + ['P37'] * 3
CHECKS = []
COPIES = []


def identity(raw):
    return {'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()}


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(',', ':'),
                      ensure_ascii=True, allow_nan=False).encode('ascii')


def save(relative, raw):
    dest = HERE / relative
    dest.parent.mkdir(parents=True, exist_ok=True)
    with dest.open('xb') as f:
        f.write(raw)
        f.flush()
        os.fsync(f.fileno())
    if dest.read_bytes() != raw:
        raise ValueError('Snapshot readback mismatch: ' + relative)
    return identity(raw)


def save_json(relative, value):
    return save(relative, json.dumps(value, sort_keys=True, indent=2,
                                    ensure_ascii=True, allow_nan=False).encode() + b'\n')


def need(name, passed, detail=None):
    row = {'name': name, 'passed': bool(passed)}
    if detail is not None:
        row['detail'] = detail
    CHECKS.append(row)
    if not passed:
        raise ValueError(name)


def copy(source, dest, expected=None):
    raw = source.read_bytes()
    pin = identity(raw)
    if expected is not None:
        need('pin:' + dest, pin == expected)
    save(dest, raw)
    need('unchanged while copied:' + dest, source.read_bytes() == raw)
    COPIES.append({'source': str(source), 'snapshot': dest, **pin})
    return raw


def json_copy(source, dest, expected=None):
    return json.loads(copy(source, dest, expected))


def unwrap(value):
    if 'content' not in value:
        return value
    need('tool result is not error', value.get('isError') is False)
    text = [c['text'] for c in value['content'] if c['type'] == 'text']
    need('exact one original text result', len(text) == 1)
    return json.loads(text[0])


def read_snapshot(relative):
    return json.loads((HERE / relative).read_bytes())


def normal(prefix, expected_exit, root_terminal=False):
    req_name = 'external/normal/' + prefix + '.REQUEST.original.json'
    start_name = 'external/normal/' + prefix + '.START.original.json'
    if prefix == 'G_ACTUAL':
        req_name = 'external/normal/G_ACTUAL_REQUEST.original.json'
        start_name = 'external/normal/G_ACTUAL_START.original.json'
    request = unwrap(read_snapshot(req_name))
    start = unwrap(read_snapshot(start_name))
    if root_terminal:
        status_name = 'root_observation/NEW7_G_STATUS.host-corrected.original.json'
        logs_name = 'root_observation/NEW7_G_LOGS.host-corrected.original.json'
    else:
        status_name = 'external/normal/' + prefix + '.STATUS.original.json'
        logs_name = 'external/normal/' + prefix + '.LOGS.original.json'
    status = unwrap(read_snapshot(status_name))
    logs = unwrap(read_snapshot(logs_name))
    job = start['job']
    need(prefix + ' same actual job', job['id'] == status['job_id'] == logs['job_id'])
    for key in ('host', 'executable', 'args', 'cwd', 'idempotency_key'):
        need(prefix + ' start/request:' + key, job[key] == request[key])
    need(prefix + ' launched', job['launch_state'] == 'launched' and
         job['launch_error'] is None and start['launch']['ok'] is True)
    need(prefix + ' terminal', status['exit_code'] == expected_exit and
         status['state'] == ('succeeded' if expected_exit == 0 else 'failed'))
    for key in ('output_complete', 'output_durable', 'terminal_publication_confirmed'):
        need(prefix + ' ' + key, status[key] is True)
    for key in ('automatic_retry', 'cancelled', 'timed_out'):
        need(prefix + ' no ' + key, status[key] is False)
    streams = {}
    values = {}
    for name in ('stdout', 'stderr'):
        item = logs[name]
        raw = bytes.fromhex(item['bytes_hex'])
        need(prefix + ':' + name + ' complete offsets', item['offset'] == 0 and
             item['next_offset'] == item['size'] == len(raw) and item['eof'] is True)
        need(prefix + ':' + name + ' status/logs exact',
             status['log_bytes'][name] == {'seen': len(raw), 'stored': len(raw)} and
             status['log_errors'][name] is None and status['log_synced'][name] is True and
             status['log_truncated'][name] is False)
        decoded = raw.decode('utf-8')
        representation = ('literal UTF-8' if item['text'] == decoded else
                          'JSON-string-escaped display' if
                          item['text'] == json.dumps(decoded, ensure_ascii=True)[1:-1] else None)
        need(prefix + ':' + name + ' display/hex', representation is not None)
        pin = save('decoded_streams/' + prefix + '.' + name + '.raw', raw)
        streams[name] = dict(pin, display_representation=representation)
        if name == 'stdout' and raw:
            try:
                values[name] = json.loads(raw)
            except json.JSONDecodeError:
                values[name] = None
    return {'job_id': job['id'], 'key': request['idempotency_key'],
            'request': req_name, 'start': start_name, 'status': status_name, 'logs': logs_name,
            'exit_code': expected_exit, 'streams': streams, 'stdout_value': values.get('stdout'),
            'request_digest': job.get('request_digest'),
            'request_fingerprint_preserved_as_integer': job.get('request_fingerprint')}


def main():
    package_manifest = json_copy(PACKAGE / 'MANIFEST.json', 'external/MANIFEST.json',
        {'bytes': 5415, 'sha256': 'aa34d29715ec18fd839a36ab9df309ba2e68b7d02ac9291973785d5a300d9338'})
    need('public package scope', package_manifest['schema'] == 'ndu.new7.frozen-public-package.v1'
         and package_manifest['actual_G_R_success_not_claimed'] is True)
    for name, pin in package_manifest['files'].items():
        p = Path(name)
        need('safe public source member:' + name, not p.is_absolute() and '..' not in p.parts)
        copy(PACKAGE / name, 'external/' + name, pin)
    need('exact visible frozen package membership',
         {str(p.relative_to(PACKAGE)) for p in PACKAGE.rglob('*') if p.is_file()} ==
         set(package_manifest['files']) | {'MANIFEST.json'})
    source_manifest = read_snapshot('external/frozen_source/SOURCE_MANIFEST.json')
    need('new7 source identity', identity((HERE / 'external/frozen_source/SOURCE_MANIFEST.json').read_bytes())['sha256'] == SOURCE_SHA)
    for name, pin in source_manifest['files'].items():
        need('complete source member:' + name, identity((HERE / 'external/frozen_source' / name).read_bytes()) == pin)
    reg = read_snapshot('external/frozen_source/REGISTRATION.json')
    need('registration whole identity', identity((HERE / 'external/frozen_source/REGISTRATION.json').read_bytes()) ==
         {'bytes': 55936, 'sha256': REG_SHA})
    reg_id = hashlib.sha256(canonical(reg)).hexdigest()
    need('registration canonical identity', reg_id == '5cea6f87e854ef7d316e6b9ade28d12bf77646f5db7cf89246798b031efb592c')
    for name in ('T_requires_actual_complete_new7_G_and_independent_R',
                 'T_requires_scoring_source_frozen_and_independently_reviewed_before_target_transfer',
                 'G_R_frozen_separately_from_future_scoring_source',
                 'all16_static_masks_are_diagnostics_not_test_selection'):
        need('registered barrier:' + name, reg[name] is True)
    need('registration gives no T authority', reg['T_access_permitted'] is False)
    need('registered Direct fixed15', reg['Direct_primary_static_mask'] == 15)
    need('registered old source', reg['source_dependency_manifest_sha256'] == DEP_SHA)
    need('same original plan/freeze', reg['preparation_plan_identity'] ==
         'fd694da956c63607a8a129b0a88496b89c0d7338768ceb0b04fbeab894bceac8' and
         reg['original_input_model_freeze_identity'] ==
         'a43b7cbc0cdc41e49a356c55885228ee2292c1c3e07b73852726c0a6108f99b9')
    need('exact cohort rows and fees', len(reg['public_rows']) == len(reg['cohort_weights']) == len(reg['per_row_fees']) == 7)
    derived = []
    public_pins = []
    for i, (r, w) in enumerate(zip(reg['public_rows'], reg['cohort_weights'])):
        need('row ordering:' + str(i), r['episode_id'] == w['episode_id'] == EPISODES[i] and
             r['participant_id'] == w['participant_id'] == PARTICIPANTS[i])
        need('raw registered weight strings:' + str(i), type(w['numerator']) is str and
             type(w['denominator']) is str and w['numerator'] == '1' and
             w['denominator'] == ('8' if i < 4 else '6'))
        derived.append(dict(w, numerator=1, denominator=8 if i < 4 else 6))
        need('row has exact4+4 public metadata pins:' + str(i), len(r['observed']) == len(r['embeddings']) == 4)
        for m in range(4):
            need('public embedding source link:%d:%d' % (i, m), r['embeddings'][m]['mode'] == m and
                 r['embeddings'][m]['input_sha256'] == r['observed'][m]['sha256'])
            public_pins += [r['observed'][m], r['embeddings'][m]['file']]
    need('56 public pins without reading bodies', len(public_pins) == reg['exact_public_files'] == 56)
    need('one-half per participant', sum(Fraction(x['numerator'], x['denominator']) for x in derived[:4]) ==
         sum(Fraction(x['numerator'], x['denominator']) for x in derived[4:]) == Fraction(1, 2))
    save_json('DERIVED_COHORT_PROPOSAL.json', {'schema': 'repo-audit.new7.cohort-representation-proposal.v1',
        'registration_sha256': REG_SHA, 'registration_identity': reg_id,
        'original_registered_cohort': reg['cohort_weights'], 'scorer_cohort_binding': derived,
        'changes_only_explicit_decimal_string_to_integer_representation': True,
        'original_file_unchanged': True, 'executed_by_actual_T_or_S': False, 'target_access_authority': False})
    helper_manifest = json_copy(HELPER / 'SOURCE_MANIFEST.json', 'score_helper/SOURCE_MANIFEST.json',
        {'bytes': 398, 'sha256': SCORE_SHA})
    for name, pin in helper_manifest['files'].items():
        copy(HELPER / name, 'score_helper/' + name, pin)
    copy(HELPER / 'INSTALL.json', 'score_helper/INSTALL.json')
    install = read_snapshot('external/SOURCE_INSTALL_RESULT.json')
    archive = copy(ARCHIVES / 'NEW7_CANDIDATES_GR_SOURCE.original.zip', 'source_archive/NEW7_CANDIDATES_GR_SOURCE.original.zip',
        {k: install['source_archive'][k] for k in ('bytes', 'sha256')})
    archive_rows = []
    with zipfile.ZipFile(ARCHIVES / 'NEW7_CANDIDATES_GR_SOURCE.original.zip') as z:
        infos = z.infolist()
        need('complete eight-member source archive', len(infos) == 8 and
             {x.filename for x in infos} == set(source_manifest['files']) | {'SOURCE_MANIFEST.json'})
        for item in infos:
            need('source archive ordinary member:' + item.filename,
                 not item.is_dir() and not item.flag_bits & 1 and item.file_size <= 1 << 20)
            with z.open(item) as f:
                raw = f.read(item.file_size + 1)
                need('source archive EOF:' + item.filename, len(raw) == item.file_size and f.read(1) == b'')
            need('source archive exact member:' + item.filename,
                 raw == (HERE / 'external/frozen_source' / item.filename).read_bytes())
            archive_rows.append({'name': item.filename, 'CRC32': item.CRC, **identity(raw)})
    save_json('SOURCE_ARCHIVE_REVIEW.json', {'archive': identity(archive),
        'full_SHA_CRC_EOF_and_exact_source_bytes': True, 'members': archive_rows})
    # Only six public source members are read from this complete SOURCE archive.
    # No scientific archive, journal, arrays, checkpoint or target is opened.
    selected = ['source/n7_install.py', 'source/n7_targets.py', 'source/n7_admission.py',
                'source/n7_saved.py', 'source/bridge/pe_contract.py', 'source/n7_contract.py']
    dep_manifest_raw = (PRIOR / 'source_review/old_runtime_v3/frozen_source/SOURCE_MANIFEST.json').read_bytes()
    need('pinned full dependency manifest', identity(dep_manifest_raw)['sha256'] == DEP_SHA)
    dep_manifest = json.loads(dep_manifest_raw)
    save('dependency_source/SOURCE_MANIFEST.json', dep_manifest_raw)
    with zipfile.ZipFile(ARCHIVES / 'N7_RUNTIME_V3_SOURCE.original.zip') as z:
        for name in selected:
            raw = z.read('frozen_source/' + name)
            need('exact dependency source:' + name, identity(raw) == dep_manifest['files'][name])
            save('dependency_source/' + name, raw)
    for name in ('NEW7_G_STATUS.host-corrected.original.json', 'NEW7_G_LOGS.host-corrected.original.json'):
        copy(ROOT_NORMAL / name, 'root_observation/' + name)
    reports = {}
    for prefix, exit_code in [('build', 0), ('qualification_failed_v1', 1),
                              ('qualification_passed_v2', 0), ('G_controls', 0)]:
        reports[prefix] = normal(prefix, exit_code)
    reports['G_ACTUAL'] = normal('G_ACTUAL', 0, True)
    need('fixed actual G job', reports['G_ACTUAL']['job_id'] == '1a2b8e286e9-49c7-b3d')
    gv = reports['G_ACTUAL']['stdout_value']
    need('G terminal is successful but not T authority', gv['passed'] is True and
         gv['error'] is None and gv['finalization_errors'] == [] and gv['T_access_permitted'] is False)
    need('actual whole G archive pins from raw stdout', gv['science_archive'] ==
         {'bytes': 2093799819, 'sha256': '18c82ac63511c948bc21b5967528e4c616482ac2fdf12e098845132d71c0b5eb'} and
         gv['control_archive'] == {'bytes': 210680, 'sha256': '2eb849ea836cdb981af03292d86f6a32802fcbf09395427d7635e78bb0714e1d'})
    q = read_snapshot('external/qualification_v2/RESULT.json')
    need('actual metadata qualification pin', reports['qualification_passed_v2']['stdout_value']['result']['sha256'] ==
         identity((HERE / 'external/qualification_v2/RESULT.json').read_bytes())['sha256'])
    need('qualification has no scientific call', q['passed'] is True and
         q['registration_identity'] == reg_id and q['new_model_forward_encoder_codec_score_target_calls'] == 0)
    old_failure = read_snapshot('external/qualification_v1/PROCESS.json')
    need('original metadata failure retained', old_failure['passed'] is False and
         old_failure['error']['type'] == 'TypeError' and old_failure['new_forward_codec_target_calls'] == 0)
    save_json('NORMAL_REVIEW.json', reports)
    py = []
    for folder in ('external', 'score_helper', 'dependency_source'):
        for p in sorted((HERE / folder).rglob('*.py')):
            ast.parse(p.read_bytes(), filename=str(p))
            py.append({'path': str(p.relative_to(HERE)), **identity(p.read_bytes())})
    save_json('AST_ONLY.json', {'candidate_imports': 0, 'candidate_function_calls': 0,
                              'parsed': py, 'count': len(py)})
    scopes = [EXTERNAL / 'runtime_audit', EXTERNAL / 'new7_score_helper',
              EXTERNAL / 'hepta-private-ci/experiments/multimodal_output_portfolio/n7_joint_direct_frozen_20261227_9325',
              EXTERNAL / 'hepta-private-ci/experiments/multimodal_output_portfolio/n7_complete_runtime_sources_20261227_9325']
    names = sorted(str(p.relative_to(EXTERNAL)) for scope in scopes for p in scope.rglob('*')
                   if p.is_file() and ('new7' in str(p.relative_to(EXTERNAL)).lower() or
                                      'NEW7_CANDIDATES' in p.name))
    save_json('BOUNDED_FILENAME_SNAPSHOT.json', {'root': str(EXTERNAL), 'paths': names,
        'scope': 'names only for new7; no unrelated file body read',
        'does_not_prove_global_absence_or_remote_T_status': True})
    save_json('COPY_INDEX.json', {'files': COPIES, 'unchanged_during_each_copy': True})
    save_json('CHECKS.json', {'passed': True, 'checks': CHECKS, 'count': len(CHECKS),
        'scope': 'saved source, metadata, normal streams and SOURCE-only ZIP',
        'G_scientific_archive_opened': False, 'G_typed_or_1120_payloads_read_by_this_audit': False,
        'R_actual_admission_by_this_audit': False, 'target_access_authority': False,
        'new_scientific_calls': 0, 'H_calls': 0, 'Git_calls': 0})
    print(json.dumps({'passed': True, 'checks': len(CHECKS), 'normal_count': len(reports),
                      'source_AST': len(py), 'new_scientific_calls': 0, 'T_access_permitted': False}, sort_keys=True))


if __name__ == '__main__':
    try:
        main()
    except BaseException as exc:
        save_json('AUDIT_FAILURE.json', {'type': type(exc).__name__, 'message': str(exc),
            'traceback': traceback.format_exc(), 'checks_returned': CHECKS,
            'new_scientific_calls': 0, 'automatic_retry': False})
        raise
