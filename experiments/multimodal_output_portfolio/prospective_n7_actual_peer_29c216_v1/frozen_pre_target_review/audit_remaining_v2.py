"""Continue the metadata audit after recording the SOURCE ZIP prefix correction.

The first local verifier assumed bare member names. The actual source package
has exactly source/<name>. No producer/source/threshold/scientific work changes.
Only the auditor's own I/O helpers are loaded; no candidate is imported.
"""
from pathlib import Path
import ast
import hashlib
import importlib.util
import json
import traceback
import zipfile

HERE = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location('own_saved_metadata_audit', HERE / 'audit_snapshot.py')
a = importlib.util.module_from_spec(spec)
spec.loader.exec_module(a)


def main():
    old = a.read_snapshot('AUDIT_FAILURE.json')
    a.need('first verifier failure is preserved and scoped', old['type'] == 'ValueError' and
           old['message'] == 'complete eight-member source archive' and
           all(x['passed'] is True for x in old['checks_returned'][:-1]) and
           old['checks_returned'][-1]['passed'] is False)
    manifest = a.read_snapshot('external/frozen_source/SOURCE_MANIFEST.json')
    install = a.read_snapshot('external/SOURCE_INSTALL_RESULT.json')
    zp = HERE / 'source_archive/NEW7_CANDIDATES_GR_SOURCE.original.zip'
    a.need('complete pinned source archive', a.identity(zp.read_bytes()) ==
           {k: install['source_archive'][k] for k in ('bytes', 'sha256')})
    rows = []
    with zipfile.ZipFile(zp) as z:
        infos = z.infolist()
        expected = {'source/' + n for n in set(manifest['files']) | {'SOURCE_MANIFEST.json'}}
        a.need('actual source-prefixed eight-member set', len(infos) == len(expected) == 8 and
               {x.filename for x in infos} == expected)
        for item in infos:
            a.need('ordinary source member:' + item.filename, not item.is_dir() and
                   not item.flag_bits & 1 and item.file_size <= 1 << 20)
            with z.open(item) as f:
                raw = f.read(item.file_size + 1)
                a.need('CRC/full EOF:' + item.filename, len(raw) == item.file_size and f.read(1) == b'')
            relative = item.filename[len('source/'):]
            a.need('exact original source bytes:' + item.filename,
                   raw == (HERE / 'external/frozen_source' / relative).read_bytes())
            rows.append({'name': item.filename, 'CRC32': item.CRC, **a.identity(raw)})
    a.save_json('SOURCE_ARCHIVE_REVIEW_V2.json', {'archive': a.identity(zp.read_bytes()),
        'all_8_complete_SHA_CRC_EOF_and_original_byte_equality': True, 'members': rows,
        'first_verifier_failure': 'AUDIT_FAILURE.json',
        'change': 'Only auditor mapping: source/<name>; frozen package unchanged.'})
    selected = ['source/n7_install.py', 'source/n7_targets.py', 'source/n7_admission.py',
                'source/n7_saved.py', 'source/bridge/pe_contract.py', 'source/n7_contract.py']
    depraw = (a.PRIOR / 'source_review/old_runtime_v3/frozen_source/SOURCE_MANIFEST.json').read_bytes()
    a.need('original complete dependency manifest', a.identity(depraw)['sha256'] == a.DEP_SHA)
    dep = json.loads(depraw)
    a.save('dependency_source/SOURCE_MANIFEST.json', depraw)
    with zipfile.ZipFile(a.ARCHIVES / 'N7_RUNTIME_V3_SOURCE.original.zip') as z:
        for name in selected:
            raw = z.read('frozen_source/' + name)
            a.need('selected dependency source exact:' + name, a.identity(raw) == dep['files'][name])
            a.save('dependency_source/' + name, raw)
    for name in ('NEW7_G_STATUS.host-corrected.original.json', 'NEW7_G_LOGS.host-corrected.original.json'):
        a.copy(a.ROOT_NORMAL / name, 'root_observation/' + name)
    reports = {}
    for prefix, code in [('build', 0), ('qualification_failed_v1', 1),
                         ('qualification_passed_v2', 0), ('G_controls', 0)]:
        reports[prefix] = a.normal(prefix, code)
    reports['G_ACTUAL'] = a.normal('G_ACTUAL', 0, True)
    a.need('same actual G job', reports['G_ACTUAL']['job_id'] == '1a2b8e286e9-49c7-b3d')
    value = reports['G_ACTUAL']['stdout_value']
    a.need('G complete successful stdout but T still forbidden', value['passed'] is True and
           value['error'] is None and value['finalization_errors'] == [] and
           value['T_access_permitted'] is False)
    a.need('actual science and control archive pins', value['science_archive'] ==
           {'bytes': 2093799819, 'sha256': '18c82ac63511c948bc21b5967528e4c616482ac2fdf12e098845132d71c0b5eb'} and
           value['control_archive'] == {'bytes': 210680,
           'sha256': '2eb849ea836cdb981af03292d86f6a32802fcbf09395427d7635e78bb0714e1d'})
    q = a.read_snapshot('external/qualification_v2/RESULT.json')
    a.need('actual qualification result byte pin', reports['qualification_passed_v2']['stdout_value']['result']['sha256'] ==
           a.identity((HERE / 'external/qualification_v2/RESULT.json').read_bytes())['sha256'])
    reg = a.read_snapshot('external/frozen_source/REGISTRATION.json')
    rid = hashlib.sha256(a.canonical(reg)).hexdigest()
    a.need('actual qualification no science', q['passed'] is True and q['registration_identity'] == rid and
           q['new_model_forward_encoder_codec_score_target_calls'] == 0 and q['T_access_permitted'] is False)
    failure = a.read_snapshot('external/qualification_v1/PROCESS.json')
    a.need('original zero-forward qualification failure remains failure', failure['passed'] is False and
           failure['error']['type'] == 'TypeError' and failure['new_forward_codec_target_calls'] == 0)
    a.save_json('NORMAL_REVIEW.json', reports)
    parsed = []
    for folder in ('external', 'score_helper', 'dependency_source'):
        for p in sorted((HERE / folder).rglob('*.py')):
            ast.parse(p.read_bytes(), filename=str(p))
            parsed.append({'path': str(p.relative_to(HERE)), **a.identity(p.read_bytes())})
    a.save_json('AST_ONLY.json', {'candidate_imports': 0, 'candidate_function_calls': 0,
                                'parsed': parsed, 'count': len(parsed)})
    scopes = [a.EXTERNAL / 'runtime_audit', a.EXTERNAL / 'new7_score_helper',
              a.EXTERNAL / 'hepta-private-ci/experiments/multimodal_output_portfolio/n7_joint_direct_frozen_20261227_9325',
              a.EXTERNAL / 'hepta-private-ci/experiments/multimodal_output_portfolio/n7_complete_runtime_sources_20261227_9325']
    names = sorted(str(p.relative_to(a.EXTERNAL)) for scope in scopes for p in scope.rglob('*')
                   if p.is_file() and ('new7' in str(p.relative_to(a.EXTERNAL)).lower() or
                                      'NEW7_CANDIDATES' in p.name))
    a.save_json('BOUNDED_FILENAME_SNAPSHOT.json', {'root': str(a.EXTERNAL), 'scope_roots': [str(x) for x in scopes],
        'paths': names, 'only_source_and_public_metadata_bodies_read': True,
        'global_absence_or_remote_T_status_not_proved': True})
    inventory = []
    for folder in ('external', 'score_helper', 'dependency_source', 'root_observation', 'source_archive'):
        for p in sorted((HERE / folder).rglob('*')):
            if p.is_file():
                inventory.append({'snapshot': str(p.relative_to(HERE)), **a.identity(p.read_bytes())})
    a.save_json('SNAPSHOT_INDEX.json', {'files': inventory, 'scope': 'public source/metadata and SOURCE ZIP only'})
    a.save_json('CHECKS_V2.json', {'completed_scope_passed': True, 'continuation_checks': a.CHECKS,
        'continuation_check_count': len(a.CHECKS),
        'first_attempt_passed_checks': len(old['checks_returned']) - 1,
        'first_attempt_failed_checks': 1, 'first_failure_not_deleted': 'AUDIT_FAILURE.json',
        'G_actual_normal_verified': True, 'G_scientific_archive_opened': False,
        'R_actual_verified': False, 'G_or_R_typed_graph_read_by_this_audit': False,
        'model_media_target_weight_array_bodies_opened': False,
        'new_scientific_calls': 0, 'candidate_imports': 0, 'H_calls': 0, 'Git_calls': 0,
        'T_access_authority': False})
    print(json.dumps({'completed_scope_passed': True, 'continuation_checks': len(a.CHECKS),
        'original_metadata_verifier_failure_preserved': True, 'normal_count': len(reports),
        'source_AST': len(parsed), 'new_scientific_calls': 0, 'T_access_authority': False}, sort_keys=True))


if __name__ == '__main__':
    try:
        main()
    except BaseException as exc:
        a.save_json('AUDIT_REMAINING_V2_FAILURE.json', {'type': type(exc).__name__, 'message': str(exc),
            'traceback': traceback.format_exc(), 'checks_returned': a.CHECKS,
            'new_scientific_calls': 0, 'automatic_retry': False})
        raise
